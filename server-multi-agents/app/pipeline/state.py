"""Contrat initial du state partagé : références plutôt que DataFrames."""

from typing import Literal, NotRequired, Optional, TypedDict



RunStatus = Literal[
    "STARTING",
    "PENDING",
    "DATA_READY",
    "TRAINING_DATA_READY",
    "FAILED",
]

class PipelineState(TypedDict):
    run_id: str
    dataset_ref: str
    objective: str
    status: RunStatus
    messages: NotRequired[list]

    partitions_ref: NotRequired[str | None]
    cleaned_partitions_ref: NotRequired[str | None]
    target: NotRequired[str | None]
    task_type: NotRequired[str | None]