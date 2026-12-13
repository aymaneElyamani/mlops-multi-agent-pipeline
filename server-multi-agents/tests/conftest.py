import pytest

from app.services import storage_service


# Isolate offline tests from any MinIO settings configured in server-multi-agents/.env.
@pytest.fixture(autouse=True)
def _default_local_storage(monkeypatch):
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setattr(storage_service, "_storage", storage_service.StorageService())
