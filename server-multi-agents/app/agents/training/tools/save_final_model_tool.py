"""Save the selected model and its QA handoff metadata."""

import json
import math
import shutil
from pathlib import Path

from app.agents.agents_config import evaluation_config_for
from app.agents.training.artifacts import load_run_manifest, require_run_file
from app.agents.training.state import TrainingAgentState
from app.config import run_output_dir
from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.types import Command
from pydantic import BaseModel, Field


class FinalModelSelection(BaseModel):
    selected_model_id: str = Field(min_length=1)
    selection_score: float
    selection_explanation: str = Field(min_length=10, max_length=500)


def _save_model_files(
    source_model: Path,
    model_path: Path,
    metadata_path: Path,
    metadata: dict,
) -> None:
    """Create both files without overwriting existing artifacts.

    Remove files created by this call if copying or writing fails.
    """
    model_created = False
    metadata_created = False

    try:
        # Exclusive creation protects an existing selection from replacement.
        with source_model.open("rb") as source, model_path.open("xb") as destination:
            model_created = True
            shutil.copyfileobj(source, destination)

        with metadata_path.open("x", encoding="utf-8") as output:
            metadata_created = True
            json.dump(metadata, output, indent=2)

    except Exception:
        # Only remove files created by this attempt.
        if metadata_created:
            metadata_path.unlink(missing_ok=True)

        if model_created:
            model_path.unlink(missing_ok=True)

        raise


@tool
def save_final_model(
    selection: FinalModelSelection,
    runtime: ToolRuntime[None, TrainingAgentState],
) -> Command:
    """Check the selected winner, save it, and return its QA references."""
    state = runtime.state
    run_id = state["run_id"]
    config = evaluation_config_for(state["task_type"])

    # Load the artifacts belonging to this run.
    training_ref = state["training_results_ref"]
    evaluation_ref = state["evaluation_results_ref"]
    cleaned_ref = state["cleaned_partitions_ref"]

    training = load_run_manifest(training_ref, run_id)
    evaluation = load_run_manifest(evaluation_ref, run_id)
    cleaned = load_run_manifest(cleaned_ref, run_id)

    # Run ownership alone does not guarantee matching tasks or datasets.
    if evaluation["training_results_ref"] != training_ref:
        raise ValueError("Evaluation references a different training run")

    if evaluation["cleaned_partitions_ref"] != cleaned_ref:
        raise ValueError("Evaluation references different prepared partitions")

    for manifest in (training, evaluation):
        if (
            manifest.get("task_type") != state["task_type"]
            or manifest.get("target") != state["target"]
        ):
            raise ValueError("Task or target differs across run artifacts")

    # Use the same selection policy as evaluation.
    primary = config.primary_metric.value
    direction = config.metrics[config.primary_metric].direction

    selection_rules = {
        "primary_metric": primary,
        "direction": direction,
        "tie_breaker": "model_id_ascending",
    }

    if evaluation.get("selection_rules") != selection_rules:
        raise ValueError("Evaluation selection rules differ from current configuration")

    if primary not in selection.selection_explanation:
        raise ValueError(f"Selection explanation must mention {primary}")

    # Rank valid scores, breaking ties by model identifier.
    eligible = []

    for candidate in evaluation["candidates"]:
        score = candidate["metrics"].get(primary)

        if (
            candidate["status"] == "success"
            and isinstance(score, (float, int))
            and math.isfinite(score)
        ):
            eligible.append(candidate)

    if not eligible:
        raise ValueError("No eligible model has a defined primary validation score")

    score_factor = -1 if direction == "maximize" else 1
    eligible.sort(
        key=lambda candidate: (
            score_factor * candidate["metrics"][primary],
            candidate["model_id"],
        )
    )

    winner = eligible[0]
    model_id = winner["model_id"]
    score = winner["metrics"][primary]

    if selection.selected_model_id != model_id:
        raise ValueError(
            f"Selected model does not follow {primary} {direction} and model_id tie rule"
        )

    if selection.selection_score != score:
        raise ValueError("Selected score does not match the recorded validation result")

    # Confirm that evaluation points to the actual trained model.
    matching_models = [
        model for model in training["models"]
        if model["model_id"] == model_id
    ]

    if (
        len(matching_models) != 1
        or matching_models[0]["model_path"] != winner["model_path"]
    ):
        raise ValueError("Selected model is absent from this run's training results")

    source_model = require_run_file(winner["model_path"], run_id)

    # Preserve preprocessing and test data references for QA.
    preprocessing = cleaned["preprocessing"]
    preprocessing_refs = {
        "encoders_ref": preprocessing["encoders_ref"],
        "imputation_values_ref": preprocessing["imputation_values_ref"],
    }

    for reference in preprocessing_refs.values():
        require_run_file(reference, run_id)

    test_ref = cleaned["paths"]["test"]
    require_run_file(test_ref, run_id)

    # Build shared handoff fields once.
    run_directory = run_output_dir(run_id)
    model_path = run_directory / "final_model.joblib"
    metadata_path = run_directory / "final_model.json"

    handoff = {
        "selected_model_id": model_id,
        "selection_explanation": selection.selection_explanation,
        "final_model_ref": str(model_path),
        "evaluation_results_ref": evaluation_ref,
        "test_partition_ref": test_ref,
        "validation_ref": evaluation["validation_ref"],
        "preprocessing_refs": preprocessing_refs,
        "feature_columns": training["feature_columns"],
    }

    metadata = {
        **handoff,
        "run_id": run_id,
        "task_type": state["task_type"],
        "target": state["target"],
        "training_results_ref": training_ref,
        "cleaned_partitions_ref": cleaned_ref,
        "selection_metric": primary,
        "selection_score": score,
        "selection_direction": direction,
        "validation_ranking": [
            {
                "model_id": candidate["model_id"],
                "score": candidate["metrics"][primary],
            }
            for candidate in eligible
        ],
    }

    # Save both artifacts with cleanup if either write fails.
    _save_model_files(
        source_model=source_model,
        model_path=model_path,
        metadata_path=metadata_path,
        metadata=metadata,
    )

    # Return the references needed by the agent and the next pipeline stage.
    tool_summary = {
        "selected_model_id": model_id,
        "selection_metric": primary,
        "selection_score": score,
        "final_model_ref": str(model_path),
        "final_model_metadata_ref": str(metadata_path),
    }

    return Command(
        update={
            **handoff,
            "status": "TRAINING_DATA_READY",
            "final_model_metadata_ref": str(metadata_path),
            "messages": [
                ToolMessage(
                    content=json.dumps(tool_summary),
                    tool_call_id=runtime.tool_call_id,
                )
            ],
        }
    )