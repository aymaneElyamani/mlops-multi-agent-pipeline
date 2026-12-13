from fastapi.testclient import TestClient

from app.api import main


def test_health_check_returns_ok():
    response = TestClient(main.app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_post_pipeline_run_returns_release_handoff(tmp_path, monkeypatch):
    input_dir = tmp_path / "inputs"
    input_dir.mkdir()
    (input_dir / "houses.csv").write_text("size,price\n1,10\n", encoding="utf-8")
    monkeypatch.setattr(main, "BACKEND_DIR", tmp_path)
    monkeypatch.setattr(main, "INPUTS_DIR", input_dir)
    monkeypatch.setattr(
        main,
        "_execute_pipeline",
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

    response = TestClient(main.app).post(
        "/pipeline/runs",
        json={
            "dataset_ref": "inputs/houses.csv",
            "objective": "Predict the house price",
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "RELEASE_READY"
    assert payload["release_status"] == "RELEASE_READY"
    assert payload["target"] == "price"


def test_post_pipeline_run_rejects_paths_outside_inputs(tmp_path, monkeypatch):
    input_dir = tmp_path / "inputs"
    input_dir.mkdir()
    outside = tmp_path / "secret.csv"
    outside.write_text("value\nprivate\n", encoding="utf-8")
    monkeypatch.setattr(main, "BACKEND_DIR", tmp_path)
    monkeypatch.setattr(main, "INPUTS_DIR", input_dir)

    response = TestClient(main.app).post(
        "/pipeline/runs",
        json={"dataset_ref": "../secret.csv", "objective": "Predict value"},
    )

    assert response.status_code == 422
