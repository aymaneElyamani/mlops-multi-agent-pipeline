"""Tool logic to package and verify the QA-selected model."""

import json
import platform
import shutil
from importlib.metadata import version
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from app.agents.training.artifacts import load_run_manifest, require_run_file
from app.config import run_output_dir
from app.pipeline.state import PipelineState

RELEASE_VERSION = "1.0.0"


def _copy_artifact(reference: str, run_id: str, destination: Path) -> Path:
    source = require_run_file(reference, run_id)
    target = destination / source.name
    shutil.copy2(source, target)
    return target


def create_release_package(state: PipelineState) -> dict[str, object]:
    """Save and verify a release package without changing the selected model."""
    run_id = state["run_id"]
    qa_ref = state.get("qa_results_ref")
    if not qa_ref:
        raise ValueError("QA result reference is required for release")

    qa = load_run_manifest(qa_ref, run_id)
    if qa.get("evaluation_status") != "QA_PASSED":
        raise ValueError("Release requires a successful QA result")
    if qa.get("run_id") != run_id:
        raise ValueError("QA manifest run_id does not match the current run")
    if (
        qa.get("task_type") != state.get("task_type")
        or qa.get("target") != state.get("target")
    ):
        raise ValueError("QA task or target differs from the pipeline handoff")

    selected_model_id = qa.get("selected_model_id")
    selected_model_ref = qa.get("selected_model_ref")
    if (
        selected_model_id != state.get("selected_model_id")
        or selected_model_ref != state.get("selected_model_ref")
    ):
        raise ValueError("QA selection differs from the pipeline handoff")

    cleaned_ref = qa.get("cleaned_partitions_ref")
    if not cleaned_ref or cleaned_ref != state.get("cleaned_partitions_ref"):
        raise ValueError("QA prepared-data reference differs from the pipeline handoff")
    cleaned = load_run_manifest(cleaned_ref, run_id)
    if cleaned.get("run_id") != run_id:
        raise ValueError("Prepared-data manifest run_id does not match the current run")

    preprocessing_refs = qa.get("preprocessing_refs")
    if not isinstance(preprocessing_refs, dict):
        raise ValueError("QA preprocessing references are missing")
    for key in ("encoders_ref", "imputation_values_ref"):
        if preprocessing_refs.get(key) != cleaned["preprocessing"].get(key):
            raise ValueError(f"QA {key} does not match prepared-data manifest")

    feature_columns = qa.get("feature_columns")
    validation_ref = qa.get("validation_ref")
    if (
        not isinstance(feature_columns, list)
        or not feature_columns
        or any(not isinstance(column, str) for column in feature_columns)
        or len(set(feature_columns)) != len(feature_columns)
    ):
        raise ValueError("QA feature schema is missing or invalid")
    if validation_ref != cleaned.get("paths", {}).get("validation"):
        raise ValueError("QA validation partition differs from prepared-data manifest")
    test_ref = qa.get("test_partition_ref")
    if test_ref != cleaned.get("paths", {}).get("test"):
        raise ValueError("QA test partition differs from prepared-data manifest")

    run_dir = run_output_dir(run_id)
    package_dir = run_dir / "release" / f"v{RELEASE_VERSION}"
    package_dir.parent.mkdir(parents=True, exist_ok=True)
    package_dir.mkdir(exist_ok=False)

    try:
        model_source = require_run_file(selected_model_ref, run_id)
        validation_path = require_run_file(validation_ref, run_id)
        require_run_file(test_ref, run_id)
        validation = pd.read_csv(validation_path)
        if validation.empty or any(
            column not in validation.columns for column in feature_columns
        ):
            raise ValueError("Prepared validation data does not match the QA feature schema")

        model_path = _copy_artifact(str(model_source), run_id, package_dir)
        encoders_path = _copy_artifact(
            preprocessing_refs["encoders_ref"], run_id, package_dir
        )
        imputation_path = _copy_artifact(
            preprocessing_refs["imputation_values_ref"], run_id, package_dir
        )

        sample = validation.loc[:, feature_columns].iloc[:1]
        source_prediction = np.asarray(joblib.load(model_source).predict(sample))

        packaged_model = joblib.load(model_path)
        packaged_encoders = joblib.load(encoders_path)
        packaged_imputation = json.loads(imputation_path.read_text(encoding="utf-8"))
        if not isinstance(packaged_encoders, dict) or not isinstance(
            packaged_imputation, dict
        ):
            raise ValueError("Packaged preprocessing artifacts have an invalid format")

        packaged_prediction = np.asarray(packaged_model.predict(sample))
        if (
            source_prediction.shape != packaged_prediction.shape
            or not np.array_equal(source_prediction, packaged_prediction)
        ):
            raise ValueError("Packaged model prediction differs from its source artifact")

        candidate = next(
            (
                item
                for item in qa.get("validation_ranking", [])
                if item.get("model_id") == selected_model_id
            ),
            None,
        )
        metadata = {
            "release_version": RELEASE_VERSION,
            "run_id": run_id,
            "package_ref": str(package_dir),
            "qa_results_ref": str(qa_ref),
            "cleaned_partitions_ref": str(cleaned_ref),
            "task_type": qa.get("task_type"),
            "target": qa.get("target"),
            "selected_model_id": selected_model_id,
            "algorithm": candidate.get("algorithm") if candidate else None,
            "feature_columns": feature_columns,
            "artifacts": {
                "model": model_path.name,
                "encoders": encoders_path.name,
                "imputation_values": imputation_path.name,
            },
            "validation": {
                "partition_ref": validation_ref,
                "selection_metric": qa.get("selection_metric"),
                "selection_score": qa.get("selection_score"),
                "selection_direction": qa.get("selection_direction"),
                "ranking": qa.get("validation_ranking"),
            },
            "test": {
                "partition_ref": test_ref,
                "metrics": qa.get("test_metrics"),
            },
            "verification": {
                "status": "PASSED",
                "prediction_shape": list(packaged_prediction.shape),
                "prediction_matches_source": True,
            },
            "dependencies": {
                "python": platform.python_version(),
                "numpy": version("numpy"),
                "pandas": version("pandas"),
                "scikit-learn": version("scikit-learn"),
            },
        }
        metadata_path = package_dir / "metadata.json"
        with metadata_path.open("x", encoding="utf-8") as output:
            json.dump(metadata, output, indent=2)

    except Exception:
        shutil.rmtree(package_dir)
        raise

    package_ref = str(package_dir)
    return {
        "status": "RELEASE_READY",
        "release_status": "RELEASE_READY",
        "release_package_ref": package_ref,
        "release_metadata_ref": str(metadata_path),
    }
