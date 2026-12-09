
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    root_mean_squared_error,
)


class MLTypeProblem(StrEnum):
    REGRESSION = "regression"
    CLASSIFICATION = "classification"

    @staticmethod
    def allValues():
        return [task.value for task in MLTypeProblem]


class Algorithm(StrEnum):
    LINEAR_REGRESSION = "linear_regression"
    DECISION_TREE_REGRESSOR = "decision_tree_regressor"
    RANDOM_FOREST_REGRESSOR = "random_forest_regressor"
    LOGISTIC_REGRESSION = "logistic_regression"
    RANDOM_FOREST_CLASSIFIER = "random_forest_classifier"


ALGORITHMS_BY_TASK = {
    MLTypeProblem.CLASSIFICATION: {
        Algorithm.LOGISTIC_REGRESSION: "Logistic Regression",
        Algorithm.RANDOM_FOREST_CLASSIFIER: "Random Forest",
    },
    MLTypeProblem.REGRESSION: {
        Algorithm.LINEAR_REGRESSION: "Linear Regression",
        Algorithm.DECISION_TREE_REGRESSOR: "Decision Tree",
        Algorithm.RANDOM_FOREST_REGRESSOR: "Random Forest",
    },
}


class Metrics(StrEnum):
    ACCURACY = "accuracy"
    PRECISION = "precision"
    RECALL = "recall"
    F1 = "f1"
    MEAN_ABSOLUTE_ERROR = "mean_absolute_error"
    ROOT_MEAN_SQUARED_ERROR = "root_mean_squared_error"
    R2_SCORE = "r2_score"

    @staticmethod
    def allValues():
        return [metric.value for metric in Metrics]


def _macro_precision(actual, predicted) -> float:
    return precision_score(actual, predicted, average="macro", zero_division="warn")


def _macro_recall(actual, predicted) -> float:
    return recall_score(actual, predicted, average="macro", zero_division="warn")


def _macro_f1(actual, predicted) -> float:
    return f1_score(actual, predicted, average="macro", zero_division="warn")


@dataclass(frozen=True)
class MetricConfig:
    function: Callable
    direction: str


@dataclass(frozen=True)
class TaskMetricConfig:
    metrics: dict[Metrics, MetricConfig]
    primary_metric: Metrics
    conventions: dict[str, str]


METRICS_BY_TASK = {
    MLTypeProblem.CLASSIFICATION: TaskMetricConfig(
        metrics={
            Metrics.ACCURACY: MetricConfig(accuracy_score, "maximize"),
            Metrics.PRECISION: MetricConfig(_macro_precision, "maximize"),
            Metrics.RECALL: MetricConfig(_macro_recall, "maximize"),
            Metrics.F1: MetricConfig(_macro_f1, "maximize"),
        },
        primary_metric=Metrics.F1,
        conventions={"averaging": "macro", "undefined": "null"},
    ),
    MLTypeProblem.REGRESSION: TaskMetricConfig(
        metrics={
            Metrics.MEAN_ABSOLUTE_ERROR: MetricConfig(mean_absolute_error, "minimize"),
            Metrics.ROOT_MEAN_SQUARED_ERROR: MetricConfig(
                root_mean_squared_error, "minimize"
            ),
            Metrics.R2_SCORE: MetricConfig(r2_score, "maximize"),
        },
        primary_metric=Metrics.MEAN_ABSOLUTE_ERROR,
        conventions={"undefined": "null"},
    ),
}


def evaluation_config_for(task_type: str) -> TaskMetricConfig:
    """Return the metric policy for a supported task type."""
    try:
        task = MLTypeProblem(task_type)
    except ValueError as error:
        raise ValueError(f"Unsupported task type: {task_type}") from error

    return METRICS_BY_TASK[task]
