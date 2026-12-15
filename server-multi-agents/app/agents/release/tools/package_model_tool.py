# Package the QA-selected model and fitted preprocessor into one sklearn Pipeline artifact.

import json
import platform
import shutil
from importlib.metadata import version
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

from app.agents.training.artifacts import load_run_manifest, require_run_file
from app.config import run_output_dir
from app.pipeline.state import PipelineState
from app.services.serving_service import extract_input_schema

RELEASE_VERSION = "1.0.0"


def _validate_handoff(state: PipelineState) -> tuple[dict, dict, str]:
    # Confirm QA and prepared-data manifests belong to this run and agree on the selection.
    run_id = state["run_id"]
    qa_ref = state.get("qa_results_ref")
    if not qa_ref:
        raise ValueError("QA result reference is required for release")

    qa = load_run_manifest(qa_ref, run_id)
    if qa.get("evaluation_status") != "QA_PASSED":
        raise ValueError("Release requires a successful QA result")
    if qa.get("run_id") != run_id:
        raise ValueError("QA manifest run_id does not match the current run")
    if qa.get("task_type") != state.get("task_type") or qa.get("target") != state.get("target"):
        raise ValueError("QA task or target differs from the pipeline handoff")
    if (
        qa.get("selected_model_id") != state.get("selected_model_id")
        or qa.get("selected_model_ref") != state.get("selected_model_ref")
    ):
        raise ValueError("QA selection differs from the pipeline handoff")

    cleaned_ref = qa.get("cleaned_partitions_ref")
    if not cleaned_ref or cleaned_ref != state.get("cleaned_partitions_ref"):
        raise ValueError("QA prepared-data reference differs from the pipeline handoff")
    cleaned = load_run_manifest(cleaned_ref, run_id)
    if cleaned.get("run_id") != run_id:
        raise ValueError("Prepared-data manifest run_id does not match the current run")

    preprocessing_refs = qa.get("preprocessing_refs")
    preprocessor_ref = (
        preprocessing_refs.get("preprocessor_ref")
        if isinstance(preprocessing_refs, dict)
        else None
    )
    if not preprocessor_ref or preprocessor_ref != cleaned.get("preprocessing", {}).get("preprocessor_ref"):
        raise ValueError("QA preprocessor_ref does not match prepared-data manifest")

    feature_columns = qa.get("feature_columns")
    if (
        not isinstance(feature_columns, list)
        or not feature_columns
        or any(not isinstance(col, str) for col in feature_columns)
        or len(set(feature_columns)) != len(feature_columns)
    ):
        raise ValueError("QA feature schema is missing or invalid")
    if qa.get("validation_ref") != cleaned.get("paths", {}).get("validation"):
        raise ValueError("QA validation partition differs from prepared-data manifest")
    if qa.get("test_partition_ref") != cleaned.get("paths", {}).get("test"):
        raise ValueError("QA test partition differs from prepared-data manifest")

    return qa, cleaned, preprocessor_ref


def _verify_pipeline_artifact(
    pipeline_path: Path,
    model_source: Path,
    validation_path: Path,
    feature_columns: list[str],
) -> list[int]:
    # Reload pipeline.joblib and verify its model predictions match the source model.
    validation = pd.read_csv(validation_path)
    if validation.empty or any(col not in validation.columns for col in feature_columns):
        raise ValueError("Prepared validation data does not match the QA feature schema")

    sample = validation.loc[:, feature_columns].iloc[:1]
    source_pred = np.asarray(joblib.load(model_source).predict(sample))

    loaded = joblib.load(pipeline_path)
    if not isinstance(loaded, Pipeline) or "preprocess" not in loaded.named_steps or "model" not in loaded.named_steps:
        raise ValueError("Packaged pipeline artifact has an invalid structure")

    packaged_pred = np.asarray(loaded.named_steps["model"].predict(sample))
    if source_pred.shape != packaged_pred.shape or not np.array_equal(source_pred, packaged_pred):
        raise ValueError("Packaged pipeline prediction differs from its source artifact")

    return list(packaged_pred.shape)


def create_release_package(state: PipelineState) -> dict[str, object]:
    # Bundle the fitted preprocessor and QA-selected model into a single verified pipeline.joblib.
    run_id = state["run_id"]
    qa, cleaned, preprocessor_ref = _validate_handoff(state)
    feature_columns = qa["feature_columns"]

    package_dir = run_output_dir(run_id) / "release" / f"v{RELEASE_VERSION}"
    package_dir.parent.mkdir(parents=True, exist_ok=True)
    package_dir.mkdir(exist_ok=False)

    try:
        model_source = require_run_file(qa["selected_model_ref"], run_id)
        preprocessor_source = require_run_file(preprocessor_ref, run_id)
        validation_path = require_run_file(qa["validation_ref"], run_id)
        require_run_file(qa["test_partition_ref"], run_id)

        preprocessor_obj = joblib.load(preprocessor_source)
        pipeline = Pipeline(
            steps=[
                ("preprocess", preprocessor_obj),
                ("model", joblib.load(model_source)),
            ]
        )
        pipeline_path = package_dir / "pipeline.joblib"
        joblib.dump(pipeline, pipeline_path)

        prediction_shape = _verify_pipeline_artifact(
            pipeline_path, model_source, validation_path, feature_columns
        )

        # Read raw train split if present to populate realistic examples and ranges for the model template UI.
        raw_train_df = None
        partitions_manifest_path = run_output_dir(run_id) / "partitions.json"
        if partitions_manifest_path.is_file():
            try:
                partitions_manifest = json.loads(partitions_manifest_path.read_text(encoding="utf-8"))
                raw_train_path = require_run_file(partitions_manifest["paths"]["train"], run_id)
                raw_train_df = pd.read_csv(raw_train_path)
            except Exception:
                raw_train_df = None

        raw_feature_columns = cleaned.get("preprocessing", {}).get("raw_feature_columns")
        input_schema = extract_input_schema(
            preprocessor_obj,
            raw_columns=raw_feature_columns,
            sample_df=raw_train_df,
        )

        selected_id = qa["selected_model_id"]
        candidate = next(
            (item for item in qa.get("validation_ranking", []) if item.get("model_id") == selected_id),
            None,
        )
        metadata = {
            "release_version": RELEASE_VERSION,
            "run_id": run_id,
            "package_ref": str(package_dir),
            "qa_results_ref": str(state["qa_results_ref"]),
            "cleaned_partitions_ref": str(qa["cleaned_partitions_ref"]),
            "task_type": qa.get("task_type"),
            "target": qa.get("target"),
            "selected_model_id": selected_id,
            "algorithm": candidate.get("algorithm") if candidate else None,
            "raw_feature_columns": raw_feature_columns,
            "input_schema": input_schema,
            "feature_columns": feature_columns,
            "artifacts": {"pipeline": pipeline_path.name},
            "validation": {
                "partition_ref": qa["validation_ref"],
                "selection_metric": qa.get("selection_metric"),
                "selection_score": qa.get("selection_score"),
                "selection_direction": qa.get("selection_direction"),
                "ranking": qa.get("validation_ranking"),
            },
            "test": {
                "partition_ref": qa["test_partition_ref"],
                "metrics": qa.get("test_metrics"),
            },
            "verification": {
                "status": "PASSED",
                "prediction_shape": prediction_shape,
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

    return {
        "status": "RELEASE_READY",
        "release_status": "RELEASE_READY",
        "release_package_ref": str(package_dir),
        "release_metadata_ref": str(metadata_path),
    }
