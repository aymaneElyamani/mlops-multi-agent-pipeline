from typing import Literal, NotRequired

from langchain.agents import AgentState

from app.pipeline.state import RunStatus


class QAAgentState(AgentState):
    # Supplied when QA starts.
    run_id: str
    status: RunStatus
    task_type: Literal["classification", "regression"]
    target: str
    cleaned_partitions_ref: str
    training_results_ref: str
    evaluation_results_ref: str

    # Produced during QA selection and final test evaluation.
    selected_model_id: NotRequired[str]
    selected_model_ref: NotRequired[str]
    selection_metric: NotRequired[str]
    selection_score: NotRequired[float]
    selection_direction: NotRequired[str]
    validation_ranking: NotRequired[list[dict[str, object]]]
    validation_ref: NotRequired[str]
    test_partition_ref: NotRequired[str]
    preprocessing_refs: NotRequired[dict[str, str]]
    feature_columns: NotRequired[list[str]]
    test_metrics: NotRequired[dict[str, float | None]]
    qa_results_ref: NotRequired[str]
