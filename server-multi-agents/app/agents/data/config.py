

from enum import StrEnum
from pathlib import Path

split_config = {
    "train_ratio": 0.6,
    "test_ratio": 0.2,
    "validation_ratio": 0.2,
    "stratify": True,
    "random_state": 42,
}



output_dir = Path("output")


class ImputationConfig(StrEnum):
    MEAN = "mean"
    # MEDIAN = "median"
    MAX = "max"
    MIN = "min"

    @classmethod
    def allValues(cls):
        return [c.value for c in cls]


class EncodingConfig(StrEnum):
    ONE_HOT = "one_hot"
    ORDINAL = "ordinal"

    @classmethod
    def allValues(cls):
        return [c.value for c in cls]


class MLTypeProblem(StrEnum):
    REGRESSION = "regression"
    CLASSIFICATION = "classification"

    @staticmethod
    def allValues():
        return [c.value for c in MLTypeProblem]
    