import json

import joblib
import pandas as pd
import pytest
from sklearn.dummy import DummyRegressor

from app.agents.release.agent import run_release_agent
from app.agents.release.tools import create_release_package
from app import config


@pytest.fixture
def successful_qa_state(tmp_path, monkeypatch):
    monkeypatch.setattr("app.config.output_dir", tmp_path / "output")
    run_id = "run-123"
    run_dir = config.output_dir / run_id
    run_dir.mkdir(parents=True)

    model_path = run_dir / "candidate.joblib"
    model = DummyRegressor(strategy="constant", constant=12.5)
    model.fit([[1.0], [2.0]], [10.0, 15.0])
    joblib.dump(model, model_path)

    encoders_path = run_dir / "encoders.joblib"
    joblib.dump({}, encoders_path)
    imputation_path = run_dir / "imputation_values.json"
    imputation_path.write_text("{}", encoding="utf-8")

    validation_path = run_dir / "cleaned_validation.csv"
    pd.DataFrame({"feature": [1.5], "target": [12.0]}).to_csv(
        validation_path, index=False
    )
    test_path = run_dir / "cleaned_test.csv"
    pd.DataFrame({"feature": [1.0], "target": [10.0]}).to_csv(
        test_path, index=False
    )
    cleaned_path = run_dir / "cleaned_partitions.json"
    cleaned_path.write_text(
        json.dumps(
            {
                "run_id": run_id,
                "paths": {
                    "validation": str(validation_path),
                    "test": str(test_path),
                },
                "preprocessing": {
                    "encoders_ref": str(encoders_path),
                    "imputation_values_ref": str(imputation_path),
                },
            }
        ),
        encoding="utf-8",
    )

    qa_path = run_dir / "qa_results.json"
    qa_path.write_text(
        json.dumps(
            {
                "run_id": run_id,
                "evaluation_status": "QA_PASSED",
                "task_type": "regression",
                "target": "target",
                "selected_model_id": "candidate-1",
                "selected_model_ref": str(model_path),
                "cleaned_partitions_ref": str(cleaned_path),
                "preprocessing_refs": {
                    "encoders_ref": str(encoders_path),
                    "imputation_values_ref": str(imputation_path),
                },
                "feature_columns": ["feature"],
                "validation_ref": str(validation_path),
                "selection_metric": "mean_absolute_error",
                "selection_score": 1.0,
                "selection_direction": "minimize",
                "validation_ranking": [
                    {
                        "model_id": "candidate-1",
                        "algorithm": "linear_regression",
                        "score": 1.0,
                    }
                ],
                "test_partition_ref": str(test_path),
                "test_metrics": {"mean_absolute_error": 1.5},
            }
        ),
        encoding="utf-8",
    )

    return {
        "run_id": run_id,
        "status": "QA_PASSED",
        "qa_results_ref": str(qa_path),
        "cleaned_partitions_ref": str(cleaned_path),
        "task_type": "regression",
        "target": "target",
        "selected_model_id": "candidate-1",
        "selected_model_ref": str(model_path),
    }, qa_path


def test_release_package_copies_and_verifies_qa_selected_model(successful_qa_state):
    state, _ = successful_qa_state

    result = create_release_package(state)

    assert result["status"] == "RELEASE_READY"
    package_dir = config.output_dir / state["run_id"] / "release" / "v1.0.0"
    metadata = json.loads((package_dir / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["selected_model_id"] == "candidate-1"
    assert metadata["verification"]["prediction_matches_source"] is True
    assert (package_dir / "encoders.joblib").is_file()
    assert (package_dir / "imputation_values.json").is_file()


def test_release_rejects_a_different_pipeline_model(successful_qa_state):
    state, _ = successful_qa_state
    state["selected_model_id"] = "another-model"

    with pytest.raises(ValueError, match="QA selection differs"):
        create_release_package(state)

    assert not (config.output_dir / state["run_id"] / "release").exists()


def test_release_agent_does_not_package_before_qa_passes():
    result = run_release_agent({"run_id": "run-123", "status": "QA_MODEL_SELECTED"})

    assert result["status"] == "FAILED"
    assert result["release_status"] == "FAILED"
    assert "successful QA" in result["release_error"]
