# Object storage service for MinIO or S3, with a local disk fallback.

import os
from pathlib import Path

import boto3
from botocore.exceptions import ClientError


class StorageService:
    # Save datasets and run files to MinIO or S3 when STORAGE_BACKEND is set to minio or s3.

    def __init__(self) -> None:
        self._client = None
        self._bucket_ready = False

    @property
    def backend(self) -> str:
        return os.getenv("STORAGE_BACKEND", "local").strip().lower()

    @property
    def enabled(self) -> bool:
        return self.backend in {"minio", "s3"}

    @property
    def bucket(self) -> str:
        return os.getenv("MINIO_BUCKET", "mlops-artifacts").strip()

    def _get_client(self):
        if self._client is None:
            self._client = boto3.client(
                "s3",
                endpoint_url=os.getenv("MINIO_ENDPOINT", "http://localhost:9000"),
                aws_access_key_id=os.getenv("MINIO_ACCESS_KEY", "minioadmin"),
                aws_secret_access_key=os.getenv("MINIO_SECRET_KEY", "minioadmin"),
                region_name=os.getenv("MINIO_REGION", "us-east-1"),
            )
        return self._client

    def ensure_bucket(self) -> None:
        if not self.enabled or self._bucket_ready:
            return
        client = self._get_client()
        try:
            client.head_bucket(Bucket=self.bucket)
        except ClientError:
            client.create_bucket(Bucket=self.bucket)
        self._bucket_ready = True

    def upload_bytes(
        self,
        object_key: str,
        data: bytes,
        content_type: str = "application/octet-stream",
    ) -> str:
        self.ensure_bucket()
        self._get_client().put_object(
            Bucket=self.bucket,
            Key=object_key,
            Body=data,
            ContentType=content_type,
        )
        return f"s3://{self.bucket}/{object_key}"

    def upload_file(self, local_path: Path, object_key: str) -> str:
        self.ensure_bucket()
        self._get_client().upload_file(str(local_path), self.bucket, object_key)
        return f"s3://{self.bucket}/{object_key}"

    def download_file(self, object_key: str, destination: Path) -> Path:
        self.ensure_bucket()
        destination.parent.mkdir(parents=True, exist_ok=True)
        self._get_client().download_file(self.bucket, object_key, str(destination))
        return destination

    def delete_object(self, object_key: str) -> None:
        if not self.enabled:
            return
        self.ensure_bucket()
        try:
            self._get_client().delete_object(Bucket=self.bucket, Key=object_key)
        except ClientError:
            pass

    def sync_run_directory(self, run_id: str, run_dir: Path) -> list[str]:
        # Upload every file generated under output/<run_id>/ into runs/<run_id>/...
        if not self.enabled or not run_dir.is_dir():
            return []

        uploaded: list[str] = []
        for path in sorted(run_dir.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(run_dir).as_posix()
            uri = self.upload_file(path, f"runs/{run_id}/{rel}")
            uploaded.append(uri)
        return uploaded


_storage = StorageService()


def get_storage_service() -> StorageService:
    # Return the shared StorageService instance.
    return _storage
