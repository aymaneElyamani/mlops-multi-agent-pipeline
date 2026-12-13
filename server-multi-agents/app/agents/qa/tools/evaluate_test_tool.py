# Test the selected model once on the test split and save the QA results.

import json

import joblib
import pandas as pd
from app.agents.agents_config import (
    compute_task_metrics,
    evaluation_config_for,
    expected_metric_configuration,
)
from app.agents.qa.state import QAAgentState
from app.agents.training.artifacts import load_run_manifest, require_run_file
from app.config import run_output_dir
from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.types import Command


@tool(description="Evaluate the selected model once on the test split and save qa_results.json.")
def evaluate_selected_model_on_test(runtime: ToolRuntime[None, QAAgentState]) -> Command:
    # Score the selected model once on the test split and save the QA manifest.
    state = runtime.state
    run_id = state["run_id"]
    task_type = state["task_type"]
    target = state["target"]
    config = evaluation_config_for(task_type)
    primary = config.primary_metric.value

    if not state.get("selected_model_id") or not state.get("selected_model_ref"):
        raise ValueError("No validation-selected model is fixed; run select_best_model first")

    qa_results_path = run_output_dir(run_id) / "qa_results.json"
    if qa_results_path.exists():
        raise FileExistsError(f"QA final test evaluation already recorded: {qa_results_path}")

    cleaned = load_run_manifest(state["cleaned_partitions_ref"], run_id)
    training = load_run_manifest(state["training_results_ref"], run_id)
    evaluation = load_run_manifest(state["evaluation_results_ref"], run_id)

    for name, manifest in (
        ("cleaned", cleaned),
        ("training", training),
        ("evaluation", evaluation),
    ):
        if not isinstance(manifest, dict) or manifest.get("run_id") != run_id:
            raise ValueError(f"{name} manifest run_id does not match run {run_id}")

    test_ref = cleaned["paths"]["test"]
    feature_columns = training["feature_columns"]
    test_metrics: dict[str, float | None] = {}
    undefined_test_metrics: list[str] = []
    error_message: str | None = None

    try:
        test_path = require_run_file(test_ref, run_id)
        test_df = pd.read_csv(test_path)
        if test_df.empty:
            raise ValueError("Test data contains no rows")

        features = test_df[feature_columns]
        expected = test_df[target]

        model_path = require_run_file(state["selected_model_ref"], run_id)
        predictions = joblib.load(model_path).predict(features)

        test_metrics, undefined_test_metrics = compute_task_metrics(
            expected, predictions, config
        )
        if test_metrics.get(primary) is None:
            evaluation_status = "FAILED"
            error_message = "Primary test metric is undefined"
        else:
            evaluation_status = "QA_PASSED"
    except Exception as error:
        evaluation_status = "FAILED"
        test_metrics = {}
        undefined_test_metrics = []
        error_message = f"{type(error).__name__}: {error}"

    # Keep validation selection and final test metrics explicitly distinct (DC-003).
    manifest = {
        "run_id": run_id,
        "evaluation_status": evaluation_status,
        "task_type": task_type,
        "target": target,
        "selected_model_id": state["selected_model_id"],
        "selected_model_ref": state["selected_model_ref"],
        "selection_metric": state["selection_metric"],
        "selection_score": state["selection_score"],
        "selection_direction": state["selection_direction"],
        "validation_ranking": state["validation_ranking"],
        "test_partition_ref": test_ref,
        "test_metrics": test_metrics,
        "undefined_test_metrics": undefined_test_metrics,
        "metric_configuration": expected_metric_configuration(config),
        "training_results_ref": state["training_results_ref"],
        "evaluation_results_ref": state["evaluation_results_ref"],
        "cleaned_partitions_ref": state["cleaned_partitions_ref"],
        "validation_ref": evaluation["validation_ref"],
        "feature_columns": feature_columns,
        "preprocessing_refs": state["preprocessing_refs"],
    }
    if error_message is not None:
        manifest["error"] = error_message

    with qa_results_path.open("x", encoding="utf-8") as output:
        json.dump(manifest, output, indent=2)

    summary = {
        "status": evaluation_status,
        "qa_results_ref": str(qa_results_path),
        "selected_model_id": state["selected_model_id"],
        "selection_metric": state["selection_metric"],
        "selection_score": state["selection_score"],
        "test_metrics": test_metrics,
        "undefined_test_metrics": undefined_test_metrics,
    }
    if error_message is not None:
        summary["error"] = error_message

    return Command(
        update={
            "status": evaluation_status,
            "qa_results_ref": str(qa_results_path),
            "test_metrics": test_metrics,
            "messages": [
                ToolMessage(
                    content=json.dumps(summary),
                    tool_call_id=runtime.tool_call_id,
                )
            ],
        }
    )
