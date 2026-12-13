# Calculate validation metrics for every trained model.

import json
import math
import warnings

import joblib
import pandas as pd
from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.types import Command
from sklearn.exceptions import UndefinedMetricWarning

from app.agents.agents_config import TaskMetricConfig, evaluation_config_for
from app.agents.helpers.save_manifest_helpers import toJsonManifest
from app.agents.training.artifacts import load_run_manifest, require_run_file
from app.agents.training.state import TrainingAgentState
from app.config import run_output_dir


def _score_candidate(
    model_ref: dict,
    run_id: str,
    config: TaskMetricConfig,
    features: pd.DataFrame,
    expected: pd.Series,
) -> dict:
    # Score one model on validation data, or save the error if it fails.
    candidate = {
        "model_id": model_ref["model_id"],
        "algorithm": model_ref["algorithm"],
        "model_path": model_ref["model_path"],
        "parameters": model_ref["parameters"],
        "metrics": {},
        "undefined_metrics": [],
    }

    # Isolate failures so the remaining models can still be evaluated.
    try:
        model_path = require_run_file(model_ref["model_path"], run_id)
        model = joblib.load(model_path)
        predictions = model.predict(features)

        # Undefined metrics are recorded as null instead of usable scores.
        for metric, setting in config.metrics.items():
            with warnings.catch_warnings(record=True) as recorded:
                warnings.simplefilter("always", UndefinedMetricWarning)
                score = float(setting.function(expected, predictions))

            has_warning = any(
                issubclass(warning.category, UndefinedMetricWarning)
                for warning in recorded
            )

            if has_warning or not math.isfinite(score):
                candidate["metrics"][metric.value] = None
                candidate["undefined_metrics"].append(metric.value)
            else:
                candidate["metrics"][metric.value] = score

        # Selection requires a defined primary metric.
        primary_score = candidate["metrics"][config.primary_metric.value]

        if primary_score is None:
            candidate["status"] = "ineligible"
            candidate["error"] = "Primary selection metric is undefined"
        else:
            candidate["status"] = "success"

    except Exception as error:
        candidate["status"] = "failed"
        candidate["metrics"] = {}
        candidate["error"] = f"{type(error).__name__}: {error}"

    return candidate


@tool(description="Evaluate all trained models on the validation split and save results.")
def evaluate_models(runtime: ToolRuntime[None, TrainingAgentState]) -> Command:
    # Score all trained models on validation data and save the results.
    state = runtime.state
    run_id = state["run_id"]
    task_type = state["task_type"]
    target = state["target"]
    config = evaluation_config_for(task_type)

    # Load the artifacts and confirm they describe the same task and dataset.
    training_ref = state["training_results_ref"]
    cleaned_ref = state["cleaned_partitions_ref"]

    training = load_run_manifest(training_ref, run_id)
    cleaned = load_run_manifest(cleaned_ref, run_id)

    if training["task_type"] != task_type or training["target"] != target:
        raise ValueError("Training manifest task or target differs from the current run")

    if training["cleaned_partitions_ref"] != cleaned_ref:
        raise ValueError("Training manifest references different prepared partitions")

    # Use validation data only; keep the test partition for QA.
    validation_ref = cleaned["paths"]["validation"]
    validation_path = require_run_file(validation_ref, run_id)
    validation = pd.read_csv(validation_path)

    feature_columns = training["feature_columns"]
    features = validation[feature_columns]
    expected = validation[target]

    if validation.empty:
        raise ValueError("Validation data contains no rows")

    # Evaluate each candidate while keeping model identifiers unambiguous.
    candidates = []
    seen_ids = set()

    for model_ref in training["models"]:
        model_id = model_ref["model_id"]

        if model_id in seen_ids:
            raise ValueError(f"Duplicate model_id in training manifest: {model_id}")

        seen_ids.add(model_id)

        candidate = _score_candidate(
            model_ref=model_ref,
            run_id=run_id,
            config=config,
            features=features,
            expected=expected,
        )
        candidates.append(candidate)

    # Record the metric policy alongside the scores.
    primary = config.primary_metric
    selection_rules = {
        "primary_metric": primary.value,
        "direction": config.metrics[primary].direction,
        "tie_breaker": "model_id_ascending",
    }

    result = {
        "run_id": run_id,
        "task_type": task_type,
        "target": target,
        "training_results_ref": training_ref,
        "cleaned_partitions_ref": cleaned_ref,
        "validation_ref": validation_ref,
        "feature_columns": feature_columns,
        "metric_configuration": {
            "metrics": {
                metric.value: {"direction": setting.direction}
                for metric, setting in config.metrics.items()
            },
            "conventions": config.conventions,
        },
        "selection_rules": selection_rules,
        "candidates": candidates,
    }

    result_path = run_output_dir(run_id) / "evaluation_results.json"
    toJsonManifest(result_path, result)

    # Return scores and references without sending dataset rows to the agent.
    candidate_summaries = []

    for candidate in candidates:
        candidate_summary = {
            "model_id": candidate["model_id"],
            "status": candidate["status"],
            "metrics": candidate["metrics"],
            "undefined_metrics": candidate["undefined_metrics"],
        }

        if "error" in candidate:
            candidate_summary["error"] = candidate["error"]

        candidate_summaries.append(candidate_summary)

    has_eligible_candidate = any(
        candidate["status"] == "success" for candidate in candidates
    )

    summary = {
        "evaluation_results_ref": str(result_path),
        "selection_rules": selection_rules,
        "status": "EVALUATING_DONE" if has_eligible_candidate else "FAILED",
        "candidates": candidate_summaries,
    }

    if not has_eligible_candidate:
        summary["error"] = "No candidate has a defined primary validation score"

    return Command(
        update={
            "status": summary["status"],
            "evaluation_results_ref": str(result_path),
            "messages": [
                ToolMessage(
                    content=json.dumps(summary),
                    tool_call_id=runtime.tool_call_id,
                )
            ],
        }
    )