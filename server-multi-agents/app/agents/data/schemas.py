# Data cleaning rules shared between the Data agent state and tools.

from typing import Any, Literal

from pydantic import BaseModel, Field

from .config import EncodingConfig, ImputationConfig


class ImputationRule(BaseModel):
    column: str
    method: Literal[ImputationConfig.MEAN, ImputationConfig.MAX, ImputationConfig.MIN]


class EncodingRule(BaseModel):
    column: str
    method: Literal[EncodingConfig.ONE_HOT, EncodingConfig.ORDINAL]
    parameters: dict[str, Any] = Field(default_factory=dict)


class PreparationPlan(BaseModel):
    imputation: list[ImputationRule] = Field(default_factory=list)
    encoding: list[EncodingRule] = Field(default_factory=list)
