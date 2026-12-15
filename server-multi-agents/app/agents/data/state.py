from typing import Literal, NotRequired

from langchain.agents import AgentState

from app.pipeline.state import RunStatus

from .schemas import PreparationPlan


class DataAgentState(AgentState):
    # Supplied when Data starts.
    run_id: str
    dataset_ref: str
    dataset_name: NotRequired[str]
    objective: str
    status: RunStatus

    # Produced during preparation.
    partitions_ref: NotRequired[str]
    target: NotRequired[str]
    task_type: NotRequired[Literal["classification", "regression"]]
    preparation_plan: NotRequired[PreparationPlan]
    cleaned_partitions_ref: NotRequired[str]
