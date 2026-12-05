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
    status: RunStatus
    cleaned_partitions_ref: str
    target: str
    task_type: Literal["classification", "regression"]
    # Produced by the Training Agent.
    training_plan: NotRequired[TrainingPlan]
    training_results_ref: NotRequired[str]
    training_data: NotRequired[TrainingDataSummary]
