from typing import Literal, NotRequired, TypedDict

from langchain.agents import AgentState

from app.agents.training.schemas import TrainingPlan
from app.pipeline.state import RunStatus


class TrainingDataSummary(TypedDict):
    train_ref: str
    validation_ref: str
    feature_columns: list[str]
    row_counts: dict[Literal["train", "validation"], int]


class TrainingAgentState(AgentState):
    # Received from the pipeline after Data finishes.
    run_id: str
    objective: NotRequired[str]
    status: RunStatus
    cleaned_partitions_ref: str
    evaluation_results_ref: NotRequired[str]
    final_model_ref: NotRequired[str]
    final_model_metadata_ref: NotRequired[str]
    selected_model_id: NotRequired[str]
    selection_explanation: NotRequired[str]
    test_partition_ref: NotRequired[str]
    validation_ref: NotRequired[str]
    preprocessing_refs: NotRequired[dict[str, str]]
    feature_columns: NotRequired[list[str]]
    target: str
    task_type: Literal["classification", "regression"]
    # Produced by the Training Agent.
    training_plan: NotRequired[TrainingPlan]
    training_results_ref: NotRequired[str]
    training_data: NotRequired[TrainingDataSummary]
