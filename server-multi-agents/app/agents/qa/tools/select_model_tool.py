# Compare candidate models on validation and pick the best one.

import json
import math

from app.agents.agents_config import (
    evaluation_config_for,
    expected_metric_configuration,
    expected_selection_rules,
)
from app.agents.qa.state import QAAgentState
from app.agents.training.artifacts import load_run_manifest, require_run_file
from app.config import run_output_dir
from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.types import Command


def _load_and_verify_manifests(state: QAAgentState) -> tuple[dict, dict, dict]:
    # Load the run manifests and make sure they all belong to the same run and task.
    run_id = state["run_id"]
    task_type = state["task_type"]
    target = state["target"]

    training = load_run_manifest(state["training_results_ref"], run_id)
    evaluation = load_run_manifest(state["evaluation_results_ref"], run_id)
    cleaned = load_run_manifest(state["cleaned_partitions_ref"], run_id)

    for name, manifest in (
        ("training", training),
        ("evaluation", evaluation),
        ("cleaned", cleaned),
    ):
        if not isinstance(manifest, dict) or manifest.get("run_id") != run_id:
            raise ValueError(f"{name} manifest run_id does not match run {run_id}")

    if evaluation["training_results_ref"] != state["training_results_ref"]:
        raise ValueError("Evaluation references a different training run")
    if evaluation["cleaned_partitions_ref"] != state["cleaned_partitions_ref"]:
        raise ValueError("Evaluation references different prepared partitions")
    if any(
        manifest.get("task_type") != task_type or manifest.get("target") != target
        for manifest in (training, evaluation)
    ):
        raise ValueError("Task or target differs across run artifacts")
    if evaluation.get("validation_ref") != cleaned["paths"]["validation"]:
        raise ValueError("Evaluation validation partition differs from prepared data")

    return training, evaluation, cleaned


def _index_training_models(training: dict) -> dict[str, dict]:
    # Put all trained models into a dictionary using model_id as the key.
    models_by_id: dict[str, dict] = {}
    for model in training["models"]:
        model_id = model["model_id"]
        if model_id in models_by_id:
            raise ValueError(f"Duplicate model_id in training manifest: {model_id}")
        models_by_id[model_id] = model
    return models_by_id


def _collect_eligible_candidates(
    evaluation: dict,
    models_by_id: dict[str, dict],
    primary: str,
) -> list[dict]:
    # Keep only successful models that have a valid score and match training results.
    seen_ids: set[str] = set()
    eligible: list[dict] = []

    for candidate in evaluation["candidates"]:
        model_id = candidate["model_id"]
        if model_id in seen_ids:
            raise ValueError(f"Duplicate model_id in evaluation manifest: {model_id}")
        seen_ids.add(model_id)

        if candidate.get("status") != "success":
            continue

        score = candidate.get("metrics", {}).get(primary)
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score):
            continue

        trained = models_by_id.get(model_id)
        if trained is None or trained.get("model_path") != candidate.get("model_path"):
            raise ValueError(
                f"Candidate {model_id} does not match this run's training results"
            )

        eligible.append(candidate)

    return eligible


def _write_no_eligible_qa_failure(
    state: QAAgentState,
    evaluation: dict,
    primary: str,
    direction: str,
    tool_call_id: str,
) -> Command:
    # Save a failed QA manifest when no candidate has a valid validation score.
    run_id = state["run_id"]
    qa_results_path = run_output_dir(run_id) / "qa_results.json"
    error_message = "No eligible candidate has a defined primary validation score"

    manifest = {
        "run_id": run_id,
        "evaluation_status": "FAILED",
        "task_type": state["task_type"],
        "target": state["target"],
        "selection_metric": primary,
        "selection_direction": direction,
        "training_results_ref": state["training_results_ref"],
        "evaluation_results_ref": state["evaluation_results_ref"],
        "cleaned_partitions_ref": state["cleaned_partitions_ref"],
        "validation_ref": evaluation["validation_ref"],
        "error": error_message,
    }
    with qa_results_path.open("x", encoding="utf-8") as output:
        json.dump(manifest, output, indent=2)

    summary = {
        "status": "FAILED",
        "qa_results_ref": str(qa_results_path),
        "error": error_message,
    }
    return Command(
        update={
            "status": "FAILED",
            "qa_results_ref": str(qa_results_path),
            "messages": [
                ToolMessage(
                    content=json.dumps(summary),
                    tool_call_id=tool_call_id,
                )
            ],
        }
    )


@tool(description="Compare validation metrics and pick the best model before testing.")
def select_best_model(runtime: ToolRuntime[None, QAAgentState]) -> Command:
    # Compare validation scores and pick the best model before running the test check.
    state = runtime.state
    run_id = state["run_id"]
    task_type = state["task_type"]
    config = evaluation_config_for(task_type)
    primary = config.primary_metric.value
    direction = config.metrics[config.primary_metric].direction

    training, evaluation, cleaned = _load_and_verify_manifests(state)

    if evaluation.get("selection_rules") != expected_selection_rules(config):
        raise ValueError("Evaluation selection rules differ from current configuration")
    if evaluation.get("metric_configuration") != expected_metric_configuration(config):
        raise ValueError("Evaluation metric configuration differs from current policy")

    models_by_id = _index_training_models(training)
    eligible = _collect_eligible_candidates(evaluation, models_by_id, primary)

    if not eligible:
        return _write_no_eligible_qa_failure(
            state, evaluation, primary, direction, runtime.tool_call_id
        )

    score_factor = -1 if direction == "maximize" else 1
    eligible.sort(
        key=lambda candidate: (
            score_factor * candidate["metrics"][primary],
            candidate["model_id"],
        )
    )
    winner = eligible[0]

    require_run_file(winner["model_path"], run_id)
    preprocessing = cleaned["preprocessing"]
    preprocessing_refs = {"preprocessor_ref": preprocessing["preprocessor_ref"]}
    test_ref = cleaned["paths"]["test"]
    for reference in (*preprocessing_refs.values(), test_ref):
        require_run_file(reference, run_id)

    validation_ranking = [
        {
            "model_id": candidate["model_id"],
            "algorithm": candidate.get("algorithm"),
            "score": float(candidate["metrics"][primary]),
            "metrics": candidate["metrics"],
        }
        for candidate in eligible
    ]

    summary = {
        "status": "QA_MODEL_SELECTED",
        "selected_model_id": winner["model_id"],
        "selection_metric": primary,
        "selection_score": float(winner["metrics"][primary]),
        "selection_direction": direction,
        "validation_ranking": validation_ranking,
    }
    return Command(
        update={
            "status": "QA_MODEL_SELECTED",
            "selected_model_id": winner["model_id"],
            "selected_model_ref": winner["model_path"],
            "selection_metric": primary,
            "selection_score": float(winner["metrics"][primary]),
            "selection_direction": direction,
            "validation_ranking": validation_ranking,
            "validation_ref": evaluation["validation_ref"],
            "test_partition_ref": test_ref,
            "preprocessing_refs": preprocessing_refs,
            "feature_columns": training["feature_columns"],
            "messages": [
                ToolMessage(
                    content=json.dumps(summary),
                    tool_call_id=runtime.tool_call_id,
                )
            ],
        }
    )
