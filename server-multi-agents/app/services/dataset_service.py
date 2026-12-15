# Service to upload, check, list, and load CSV datasets from MinIO or local disk.

import re
import tempfile
from pathlib import Path
from uuid import uuid4

from botocore.exceptions import ClientError
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.db.models import Dataset, User
from app.repositories.dataset_repository import DatasetRepository
from app.services.storage_service import StorageService, get_storage_service

BACKEND_DIR = Path(__file__).resolve().parents[2]
INPUTS_DIR = BACKEND_DIR / "inputs"
CACHE_DIR = Path(tempfile.gettempdir()) / "mlops_inputs"
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB


def _parse_s3_uri(uri: str) -> tuple[str, str]:
    # Parse and validate an s3://<bucket>/<key>.csv URI.
    without_scheme = uri.removeprefix("s3://")
    if "/" not in without_scheme:
        raise HTTPException(status_code=422, detail="Invalid s3:// dataset_ref")
    bucket, key = without_scheme.split("/", 1)
    if not bucket or not key or ".." in Path(key).parts:
        raise HTTPException(status_code=422, detail="Invalid s3:// dataset_ref")
    if not key.lower().endswith(".csv"):
        raise HTTPException(status_code=422, detail="Only CSV datasets are supported")
    return bucket, key


def resolve_local_dataset_path(dataset_ref: str) -> Path:
    # Resolve a local CSV reference while restricting reads to the inputs directory.
    requested = Path(dataset_ref)
    if requested.is_absolute():
        raise HTTPException(status_code=422, detail="dataset_ref must be relative to inputs/")

    candidate = (BACKEND_DIR / requested).resolve()
    inputs_root = INPUTS_DIR.resolve()
    try:
        candidate.relative_to(inputs_root)
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail="dataset_ref must point to a CSV inside inputs/",
        ) from error

    if candidate.suffix.lower() != ".csv":
        raise HTTPException(status_code=422, detail="Only CSV datasets are supported")
    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="Dataset was not found inside inputs/")
    return candidate


def _sanitize_filename(raw_name: str) -> str:
    base = Path(raw_name).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return cleaned or "dataset.csv"


class DatasetService:
    def __init__(self, db: Session, storage: StorageService | None = None) -> None:
        self._datasets = DatasetRepository(db)
        self._storage = storage or get_storage_service()

    def upload_csv(self, user: User, filename: str, content: bytes) -> Dataset:
        if not filename or not filename.lower().endswith(".csv"):
            raise HTTPException(status_code=422, detail="Only CSV files are supported")
        if not content:
            raise HTTPException(status_code=422, detail="Uploaded CSV file is empty")
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Uploaded CSV exceeds 50 MB limit")

        dataset_id = str(uuid4())
        safe_name = _sanitize_filename(filename)
        stored_name = f"u{user.id}_{dataset_id[:8]}_{safe_name}"
        object_key = f"inputs/{stored_name}"

        if self._storage.enabled:
            dataset_ref = self._storage.upload_bytes(
                object_key, content, content_type="text/csv"
            )
        else:
            INPUTS_DIR.mkdir(parents=True, exist_ok=True)
            target_path = (INPUTS_DIR / stored_name).resolve()
            target_path.relative_to(INPUTS_DIR.resolve())
            target_path.write_bytes(content)
            dataset_ref = object_key

        return self._datasets.create(
            dataset_id=dataset_id,
            user_id=user.id,
            filename=Path(filename).name,
            dataset_ref=dataset_ref,
            size_bytes=len(content),
        )

    def list_for_user(self, user: User) -> list[Dataset]:
        return self._datasets.list_by_user(user.id)

    def get_dataset_name(
        self,
        user: User,
        *,
        dataset_id: str | None = None,
        dataset_ref: str | None = None,
    ) -> str:
        # Return the clean user-facing CSV filename without any server or S3 path.
        if dataset_id:
            dataset = self._datasets.get_by_id_for_user(dataset_id, user.id)
            if dataset is not None:
                return dataset.filename
        if dataset_ref:
            dataset = self._datasets.get_by_ref_for_user(dataset_ref, user.id)
            if dataset is not None:
                return dataset.filename
            return Path(dataset_ref).name
        return "dataset.csv"

    def resolve_for_run(
        self,
        user: User,
        *,
        dataset_id: str | None = None,
        dataset_ref: str | None = None,
    ) -> tuple[Path, str, str | None]:
        # Return (local_readable_path, logical_dataset_ref, dataset_id) for a run.
        if dataset_id:
            dataset = self._datasets.get_by_id_for_user(dataset_id, user.id)
            if dataset is None:
                raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")
            resolved = self._resolve_or_download(dataset.dataset_ref)
            return resolved, dataset.dataset_ref, dataset.id

        if not dataset_ref:
            raise HTTPException(
                status_code=422,
                detail="Either dataset_ref or dataset_id must be provided",
            )
        resolved = self._resolve_or_download(dataset_ref)
        return resolved, dataset_ref, None

    def _resolve_or_download(self, dataset_ref: str) -> Path:
        if dataset_ref.startswith("s3://"):
            if not self._storage.enabled:
                raise HTTPException(
                    status_code=422, detail="MinIO/S3 storage is not enabled"
                )
            bucket, object_key = _parse_s3_uri(dataset_ref)
            if bucket != self._storage.bucket:
                raise HTTPException(
                    status_code=422,
                    detail=f"Unsupported bucket '{bucket}'; expected '{self._storage.bucket}'",
                )
            local_copy = CACHE_DIR / Path(object_key).name
            try:
                return self._storage.download_file(object_key, local_copy)
            except ClientError as error:
                raise HTTPException(
                    status_code=404, detail=f"Dataset not found in MinIO: {dataset_ref}"
                ) from error

        return resolve_local_dataset_path(dataset_ref)

    def delete_for_user(self, user: User, dataset_id: str) -> None:
        dataset = self._datasets.get_by_id_for_user(dataset_id, user.id)
        if dataset is None:
            raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")

        if dataset.dataset_ref.startswith("s3://"):
            if self._storage.enabled:
                _, object_key = _parse_s3_uri(dataset.dataset_ref)
                self._storage.delete_object(object_key)
        else:
            try:
                resolve_local_dataset_path(dataset.dataset_ref).unlink(missing_ok=True)
            except HTTPException:
                pass

        self._datasets.delete(dataset)
