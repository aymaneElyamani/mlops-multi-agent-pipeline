# Offline tests for MinIO storage and PostgreSQL checkpoint setup.

from unittest.mock import MagicMock

from botocore.exceptions import ClientError
from langgraph.checkpoint.memory import InMemorySaver

from app.db.session import normalize_sqlalchemy_url
from app.pipeline import checkpoints
from app.services.storage_service import StorageService


def test_normalize_sqlalchemy_url_uses_psycopg_dialect():
    assert (
        normalize_sqlalchemy_url("postgresql://user:pass@localhost:5432/mlops")
        == "postgresql+psycopg://user:pass@localhost:5432/mlops"
    )
    assert (
        normalize_sqlalchemy_url("postgres://user:pass@localhost:5432/mlops")
        == "postgresql+psycopg://user:pass@localhost:5432/mlops"
    )
    assert normalize_sqlalchemy_url("sqlite:///./mlops.db") == "sqlite:///./mlops.db"


def test_storage_service_is_noop_when_local(monkeypatch, tmp_path):
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    service = StorageService()

    assert service.enabled is False
    assert service.sync_run_directory("run-1", tmp_path) == []


def test_storage_service_creates_bucket_and_syncs_run_artifacts(monkeypatch, tmp_path):
    monkeypatch.setenv("STORAGE_BACKEND", "minio")
    monkeypatch.setenv("MINIO_BUCKET", "test-bucket")

    fake_client = MagicMock()
    fake_client.head_bucket.side_effect = ClientError(
        {"Error": {"Code": "404", "Message": "Not Found"}}, "HeadBucket"
    )
    monkeypatch.setattr("app.services.storage_service.boto3.client", lambda *a, **kw: fake_client)

    service = StorageService()
    uri = service.upload_bytes("inputs/sample.csv", b"a,b\n1,2\n", content_type="text/csv")
    assert uri == "s3://test-bucket/inputs/sample.csv"
    fake_client.create_bucket.assert_called_once_with(Bucket="test-bucket")
    fake_client.put_object.assert_called_once()

    run_dir = tmp_path / "run-42"
    (run_dir / "release" / "v1.0.0").mkdir(parents=True)
    (run_dir / "qa_results.json").write_text("{}", encoding="utf-8")
    (run_dir / "release" / "v1.0.0" / "metadata.json").write_text("{}", encoding="utf-8")

    synced = service.sync_run_directory("run-42", run_dir)
    assert synced == [
        "s3://test-bucket/runs/run-42/qa_results.json",
        "s3://test-bucket/runs/run-42/release/v1.0.0/metadata.json",
    ]
    assert fake_client.upload_file.call_count == 2


def test_checkpointer_falls_back_to_in_memory_without_postgres(monkeypatch):
    checkpoints.close_checkpointer()
    monkeypatch.delenv("DATABASE_URL", raising=False)

    saver = checkpoints.get_checkpointer()
    assert isinstance(saver, InMemorySaver)
    checkpoints.close_checkpointer()


def test_checkpointer_uses_postgres_saver_when_database_url_is_postgres(monkeypatch):
    import langgraph.checkpoint.postgres  # noqa: F401
    import psycopg_pool  # noqa: F401

    checkpoints.close_checkpointer()
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://mlops:mlops_password@localhost:5432/mlops"
    )

    fake_pool = MagicMock()
    fake_saver = MagicMock()
    monkeypatch.setattr(psycopg_pool, "ConnectionPool", lambda **kwargs: fake_pool)
    monkeypatch.setattr(
        langgraph.checkpoint.postgres, "PostgresSaver", lambda pool: fake_saver
    )

    saver = checkpoints.get_checkpointer()
    assert saver is fake_saver
    fake_saver.setup.assert_called_once()

    checkpoints.close_checkpointer()
    fake_pool.close.assert_called_once()


def test_dataset_service_uploads_to_minio_and_resolves_s3_url(monkeypatch, tmp_path):
    from app.db.models import User
    from app.db.session import SessionLocal, configure_database, init_db
    from app.services import dataset_service

    configure_database(f"sqlite:///{tmp_path / 's3_ds.db'}")
    init_db()
    monkeypatch.setenv("STORAGE_BACKEND", "minio")
    monkeypatch.setenv("MINIO_BUCKET", "mlops-artifacts")
    monkeypatch.setattr(dataset_service, "CACHE_DIR", tmp_path / "cache")

    stored_objects = {}
    fake_client = MagicMock()
    fake_client.put_object.side_effect = lambda Bucket, Key, Body, **kw: stored_objects.__setitem__(
        (Bucket, Key), Body
    )

    def fake_download(bucket, key, dest):
        from pathlib import Path

        Path(dest).write_bytes(stored_objects[(bucket, key)])

    fake_client.download_file.side_effect = fake_download
    monkeypatch.setattr("app.services.storage_service.boto3.client", lambda *a, **kw: fake_client)

    storage = StorageService()
    with SessionLocal() as db:
        user = User(username="minio_user", password_hash="x:y")
        db.add(user)
        db.commit()
        db.refresh(user)

        svc = dataset_service.DatasetService(db, storage=storage)
        ds = svc.upload_csv(user, "houses.csv", b"surface,price\n80,900000\n")
        assert ds.dataset_ref.startswith("s3://mlops-artifacts/inputs/u")

        local_path, logical_ref, ds_id = svc.resolve_for_run(user, dataset_ref=ds.dataset_ref)
        assert logical_ref == ds.dataset_ref
        assert ds_id is None
        assert local_path.is_file()
        assert "900000" in local_path.read_text(encoding="utf-8")
