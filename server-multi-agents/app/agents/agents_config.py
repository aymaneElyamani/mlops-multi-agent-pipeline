
from enum import StrEnum



class MLTypeProblem( StrEnum):
    REGRESSION = "regression"
    CLASSIFICATION = "classification"

    @staticmethod
    def allValues():
        return [c.value for c in MLTypeProblem]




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

METRICS_BY_TASK = {
    MLTypeProblem.CLASSIFICATION: {
        "accuracy": "Accuracy",
        "precision": "Precision",
        "recall": "Recall",
    },
    MLTypeProblem.REGRESSION: {
        "mean_squared_error": "Mean Squared Error",
        "mean_absolute_error": "Mean Absolute Error",
        "r2_score": "R-squared",
    },
}
