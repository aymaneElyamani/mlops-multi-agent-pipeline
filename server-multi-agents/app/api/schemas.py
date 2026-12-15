# Request and response models for the Auth, Dataset, and Pipeline APIs.

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# --- Auth ---

class AuthCredentials(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=128)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Username must not be blank")
        return value


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- Datasets ---

class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    size_bytes: int
    created_at: datetime


# --- Pipelines & HITL ---

class PipelineRunRequest(BaseModel):
    dataset_ref: str | None = None
    dataset_id: str | None = None
    objective: str = Field(min_length=1)
    title: str | None = Field(default=None, max_length=160)

    @field_validator("objective")
    @classmethod
    def reject_blank_objective(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Objective must not be blank")
        return value

    @model_validator(mode="after")
    def require_dataset_source(self) -> "PipelineRunRequest":
        if not self.dataset_ref and not self.dataset_id:
            raise ValueError("Either dataset_ref or dataset_id must be provided")
        if self.dataset_ref is not None:
            self.dataset_ref = self.dataset_ref.strip()
            if not self.dataset_ref:
                raise ValueError("dataset_ref must not be blank")
        return self


class PendingApproval(BaseModel):
    stage: str
    target: str | None = None
    task_type: str | None = None
    proposed_plan: dict[str, Any] = Field(default_factory=dict)
    analysis_summary: dict[str, Any] | None = None
    allowed_decisions: list[str] = Field(default_factory=list)


class ApprovalRequest(BaseModel):
    decision: Literal["approve", "edit", "reject"]
    plan: dict[str, Any] | None = None
    feedback: str | None = None

    @model_validator(mode="after")
    def validate_decision_payload(self) -> "ApprovalRequest":
        if self.decision == "edit" and self.plan is None:
            raise ValueError("plan is required when decision is 'edit'")
        return self


class PipelineMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    dataset_id: str | None = None

    @field_validator("message")
    @classmethod
    def reject_blank_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message must not be blank")
        return value


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ApprovalHistoryItem(BaseModel):
    stage: str
    decision: str
    created_at: datetime


class ArtifactDownload(BaseModel):
    name: str
    label: str
    download_url: str


class PipelineRunSummary(BaseModel):
    run_id: str
    title: str
    dataset_name: str
    objective: str
    status: str
    target: str | None = None
    task_type: str | None = None
    created_at: datetime
    updated_at: datetime


class PipelineRunResponse(BaseModel):
    run_id: str
    title: str | None = None
    dataset_name: str | None = None
    objective: str | None = None
    status: str
    assistant_message: str | None = None
    messages: list[ChatMessage] = Field(default_factory=list)
    target: str | None = None
    task_type: str | None = None
    pending_approval: PendingApproval | None = None
    approvals: list[ApprovalHistoryItem] = Field(default_factory=list)
    artifacts: list[ArtifactDownload] = Field(default_factory=list)
    has_qa_report: bool = False
    release_status: str | None = None
    error: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


# --- Public Model Serving ---

class InputFeatureSchema(BaseModel):
    name: str
    type: Literal["numeric", "categorical"]
    options: list[str] = Field(default_factory=list)
    example: Any = None
    min: float | None = None
    max: float | None = None


class ServedModelInfo(BaseModel):
    run_id: str
    title: str
    version: str
    task_type: str | None = None
    target: str | None = None
    algorithm: str | None = None
    test_metrics: dict[str, float | None] = Field(default_factory=dict)
    input_schema: list[InputFeatureSchema] = Field(default_factory=list)
    predict_url: str
    released_at: datetime | None = None


class PredictionRequest(BaseModel):
    inputs: dict[str, Any] | None = None
    records: list[dict[str, Any]] | None = None

    @model_validator(mode="after")
    def require_inputs_or_records(self) -> "PredictionRequest":
        if self.inputs is None and not self.records:
            raise ValueError("Provide either 'inputs' (single record) or non-empty 'records'")
        return self


class PredictionResponse(BaseModel):
    target: str | None = None
    task_type: str | None = None
    prediction: Any
    predictions: list[Any]
    probabilities: list[dict[str, float]] | None = None
