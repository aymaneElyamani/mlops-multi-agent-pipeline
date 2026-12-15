# Shared pipeline state using file paths instead of full tables.

from typing import Literal, NotRequired, Optional, TypedDict

from app.agents.agents_config import MLTypeProblem



RunStatus = Literal[
    "STARTING",
    "NEEDS_INPUT",
    "PENDING",
    "WAITING_APPROVAL",
    "DATA_READY",
    "TRAINING_DATA_READY",
    "MODELS_TRAINED",
    "EVALUATING_DONE",
    "QA_MODEL_SELECTED",
    "QA_PASSED",
    "RELEASE_READY",
    "FAILED",
]

class PipelineState(TypedDict):
    run_id: str
    dataset_ref: str
    dataset_name: NotRequired[str]
    objective: str
    status: RunStatus
    messages: NotRequired[list]

    partitions_ref: NotRequired[str | None]
    cleaned_partitions_ref: NotRequired[str | None]
    target: NotRequired[str | None]
    task_type: NotRequired[MLTypeProblem | None]
    training_results_ref: NotRequired[str]
    evaluation_results_ref: NotRequired[str]
    final_model_ref: NotRequired[str]
    final_model_metadata_ref: NotRequired[str]
    selected_model_id: NotRequired[str]
    selected_model_ref: NotRequired[str]
    selection_metric: NotRequired[str]
    selection_score: NotRequired[float]
    selection_direction: NotRequired[str]
    selection_explanation: NotRequired[str]
    validation_ranking: NotRequired[list[dict[str, object]]]
    test_partition_ref: NotRequired[str]
    test_metrics: NotRequired[dict[str, float | None]]
    qa_results_ref: NotRequired[str]
    validation_ref: NotRequired[str]
    preprocessing_refs: NotRequired[dict[str, str]]
    feature_columns: NotRequired[list[str]]
    release_package_ref: NotRequired[str]
    release_metadata_ref: NotRequired[str]
    release_status: NotRequired[str]
    release_error: NotRequired[str]
