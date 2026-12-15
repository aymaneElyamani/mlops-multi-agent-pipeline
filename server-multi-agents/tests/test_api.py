# API tests for health check, auth, datasets, and user pipeline runs.

import pytest
from fastapi.testclient import TestClient

from app.api import main
from app.db.session import configure_database, init_db
from app.services import dataset_service, pipeline_service


@pytest.fixture
def api_env(tmp_path, monkeypatch):
    configure_database(f"sqlite:///{tmp_path / 'test.db'}")
    init_db()
    input_dir = tmp_path / "inputs"
    input_dir.mkdir()
    (input_dir / "houses.csv").write_text("size,price\n1,10\n", encoding="utf-8")
    monkeypatch.setattr(dataset_service, "BACKEND_DIR", tmp_path)
    monkeypatch.setattr(dataset_service, "INPUTS_DIR", input_dir)
    monkeypatch.setattr(pipeline_service, "_pipeline_graph", None)
    return TestClient(main.app), tmp_path, input_dir


def _auth_headers(client: TestClient, username: str = "alice", password: str = "secret123") -> dict[str, str]:
    resp = client.post("/auth/register", json={"username": username, "password": password})
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_check_returns_ok(api_env):
    client, _, _ = api_env
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_auth_register_login_me_and_rejections(api_env):
    client, _, _ = api_env

    # Unauthenticated access is rejected
    assert client.get("/auth/me").status_code == 401
    assert client.get("/pipeline/runs").status_code == 401

    reg = client.post("/auth/register", json={"username": "alice", "password": "secret123"})
    assert reg.status_code == 201
    assert reg.json()["user"]["username"] == "alice"
    assert "id" not in reg.json()["user"]

    # Duplicate username -> 409
    dup = client.post("/auth/register", json={"username": "alice", "password": "secret123"})
    assert dup.status_code == 409

    # Wrong password -> 401
    bad_login = client.post("/auth/login", json={"username": "alice", "password": "wrongpass"})
    assert bad_login.status_code == 401

    # Valid login + /auth/me
    login = client.post("/auth/login", json={"username": "alice", "password": "secret123"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "alice"


def test_dataset_upload_list_delete_and_user_isolation(api_env):
    client, _, _ = api_env
    alice_headers = _auth_headers(client, "alice")
    bob_headers = _auth_headers(client, "bob")

    # Non-CSV rejected
    bad_upload = client.post(
        "/datasets/upload",
        headers=alice_headers,
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_upload.status_code == 422

    # Valid CSV uploaded by Alice
    up = client.post(
        "/datasets/upload",
        headers=alice_headers,
        files={"file": ("sales.csv", b"x,y\n1,2\n", "text/csv")},
    )
    assert up.status_code == 201
    up_body = up.json()
    dataset_id = up_body["id"]
    assert up_body["filename"] == "sales.csv"
    assert "dataset_ref" not in up_body

    # Alice sees it; Bob does not
    assert len(client.get("/datasets", headers=alice_headers).json()) == 1
    assert client.get("/datasets", headers=bob_headers).json() == []
    assert client.delete(f"/datasets/{dataset_id}", headers=bob_headers).status_code == 404

    # Alice deletes it
    assert client.delete(f"/datasets/{dataset_id}", headers=alice_headers).status_code == 204
    assert client.get("/datasets", headers=alice_headers).json() == []


def test_post_pipeline_run_and_user_conversation_isolation(api_env, monkeypatch):
    client, _, _ = api_env
    alice_headers = _auth_headers(client, "alice")
    bob_headers = _auth_headers(client, "bob")

    monkeypatch.setattr(
        pipeline_service,
        "execute_pipeline",
        lambda state: {
            **state,
            "status": "RELEASE_READY",
            "target": "price",
            "task_type": "regression",
            "qa_results_ref": "output/run/qa_results.json",
            "release_status": "RELEASE_READY",
            "release_package_ref": "output/run/release/v1.0.0",
            "release_metadata_ref": "output/run/release/v1.0.0/metadata.json",
        },
    )

    response = client.post(
        "/pipeline/runs",
        headers=alice_headers,
        json={"dataset_ref": "inputs/houses.csv", "objective": "Predict the house price"},
    )
    assert response.status_code == 201
    payload = response.json()
    run_id = payload["run_id"]
    assert payload["status"] == "RELEASE_READY"
    assert payload["target"] == "price"

    # Alice sees her conversation; Bob cannot see or delete it
    alice_runs = client.get("/pipeline/runs", headers=alice_headers).json()
    assert len(alice_runs) == 1
    assert alice_runs[0]["run_id"] == run_id
    assert alice_runs[0]["dataset_name"] == "houses.csv"
    assert "dataset_ref" not in alice_runs[0]
    assert client.get("/pipeline/runs", headers=bob_headers).json() == []
    assert client.get(f"/pipeline/runs/{run_id}", headers=bob_headers).status_code == 404
    assert client.delete(f"/pipeline/runs/{run_id}", headers=bob_headers).status_code == 404

    assert client.delete(f"/pipeline/runs/{run_id}", headers=alice_headers).status_code == 204
    assert client.get("/pipeline/runs", headers=alice_headers).json() == []


def test_post_pipeline_run_rejects_paths_outside_inputs(api_env):
    client, tmp_path, _ = api_env
    headers = _auth_headers(client, "alice")
    (tmp_path / "secret.csv").write_text("value\nprivate\n", encoding="utf-8")

    response = client.post(
        "/pipeline/runs",
        headers=headers,
        json={"dataset_ref": "../secret.csv", "objective": "Predict value"},
    )
    assert response.status_code == 422
