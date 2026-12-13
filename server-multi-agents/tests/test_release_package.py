import json

import joblib
import pandas as pd
import pytest
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

from app.agents.release.agent import run_release_agent
from app.agents.release.tools import create_release_package
from app import config


@pytest.fixture
def successful_qa_state(tmp_path, monkeypatch):
    monkeypatch.setattr("app.config.output_dir", tmp_path / "output")
    run_id = "run-123"
    run_dir = config.output_dir / run_id
    run_dir.mkdir(parents=True)

    raw_train = pd.DataFrame({"feature": [1.0, 2.0]})
    preprocessor = ColumnTransformer(
        transformers=[("imp_feature", SimpleImputer(strategy="mean"), ["feature"])],
        remainder="passthrough",
        verbose_feature_names_out=False,
    ).set_output(transform="pandas")
    transformed_train = preprocessor.fit_transform(raw_train)

    preprocessor_path = run_dir / "preprocessor.joblib"
    joblib.dump(preprocessor, preprocessor_path)

    model_path = run_dir / "candidate.joblib"
    model = DummyRegressor(strategy="constant", constant=12.5)
    model.fit(transformed_train, [10.0, 15.0])
    joblib.dump(model, model_path)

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
                    "preprocessor_ref": str(preprocessor_path),
                    "raw_feature_columns": ["feature"],
                    "target": "target",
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
                    "preprocessor_ref": str(preprocessor_path),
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
    pipeline_path = package_dir / "pipeline.joblib"
    metadata = json.loads((package_dir / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["selected_model_id"] == "candidate-1"
    assert metadata["artifacts"] == {"pipeline": "pipeline.joblib"}
    assert metadata["verification"]["prediction_matches_source"] is True
    assert pipeline_path.is_file()

    # Verify the single saved Pipeline handles raw input with missing values directly.
    loaded_pipeline = joblib.load(pipeline_path)
    assert isinstance(loaded_pipeline, Pipeline)
    pred = loaded_pipeline.predict(pd.DataFrame({"feature": [None]}))
    assert pred.tolist() == [12.5]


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
