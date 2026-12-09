import json

import joblib
import pandas as pd
from app.agents.agents_config import ALGORITHMS_BY_TASK, Algorithm, MLTypeProblem
from app.agents.helpers.save_manifest_helpers import toJsonManifest
from app.agents.training.artifacts import load_run_manifest, require_run_file
from app.agents.training.schemas import TrainingPlan
from app.agents.training.state import TrainingAgentState
from app.config import run_output_dir
from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.types import Command
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.tree import DecisionTreeRegressor


@tool(description="Train models according to the validated training plan.")
def train_models(
    training_plan: TrainingPlan,
    runtime: ToolRuntime[None, TrainingAgentState],
) -> Command:
    cleaned_partitions_ref = runtime.state["cleaned_partitions_ref"]
    target = runtime.state["target"]
    task_type = runtime.state["task_type"]
    run_id = runtime.state["run_id"]
    run_directory = run_output_dir(run_id)
    results_path = run_directory / "training_results.json"

    # Read only the prepared train file from this run.
    cleaned_manifest = load_run_manifest(cleaned_partitions_ref, run_id)
    if cleaned_manifest.get("preprocessing", {}).get("target") != target:
        raise ValueError("Prepared data target differs from the current run")
    train_path = require_run_file(cleaned_manifest["paths"]["train"], run_id)

    train_data = pd.read_csv(train_path)

    if target not in train_data.columns:
        raise ValueError(f"Target column '{target}' is missing from the training data.")

    feature_columns = [column for column in train_data.columns if column != target]
    if not feature_columns:
        raise ValueError("The training data must contain at least one feature column.")
    if train_data.empty:
        raise ValueError("The training data contains no rows.")

    # Keep the plan within the algorithms allowed for the task.
    task = MLTypeProblem(task_type)
    supported_algorithms = ALGORITHMS_BY_TASK[task]

    model_factories = {
        Algorithm.LINEAR_REGRESSION: LinearRegression,
        Algorithm.DECISION_TREE_REGRESSOR: DecisionTreeRegressor,
        Algorithm.RANDOM_FOREST_REGRESSOR: RandomForestRegressor,
        Algorithm.LOGISTIC_REGRESSION: LogisticRegression,
        Algorithm.RANDOM_FOREST_CLASSIFIER: RandomForestClassifier,
    }

    if not training_plan.selectedModels:
        raise ValueError("The training plan must select at least one model.")
    model_ids = [model.model_id for model in training_plan.selectedModels]
    if len(model_ids) != len(set(model_ids)):
        raise ValueError("Training model IDs must be unique")

    for model_config in training_plan.selectedModels:
        if Algorithm(model_config.algorithm) not in supported_algorithms:
            raise ValueError(
                f"Algorithm does not support {task.value}: {model_config.algorithm}"
            )

    trained_models = []
    X_train = train_data[feature_columns]
    y_train = train_data[target]

    # Each candidate gets its own file so QA can trace the chosen model.
    for index, model_config in enumerate(training_plan.selectedModels, start=1):
        algorithm = Algorithm(model_config.algorithm)
        estimator = model_factories[algorithm](**model_config.hyperparameters)
        estimator.fit(X_train, y_train)

        model_path = run_directory / f"model_{index}_{algorithm.value}.joblib"
        joblib.dump(estimator, model_path)
        trained_models.append(
            {
                "model_id": model_config.model_id,
                "algorithm": algorithm.value,
                "model_path": str(model_path),
                "parameters": model_config.hyperparameters,
            }
        )

    # Save enough information to link every model to this run and its features.
    manifest_training_results = {
        "run_id": run_id,
        "task_type": task_type,
        "target": target,
        "cleaned_partitions_ref": cleaned_partitions_ref,
        "feature_columns": feature_columns,
        "models": trained_models,
        "training_plan": training_plan.model_dump(mode="json"),
    }

    toJsonManifest(results_path, manifest_training_results)

    # Return model IDs without sending training rows to the agent.
    return Command(
        update={
            "status": "MODELS_TRAINED",
            "training_results_ref": str(results_path),
            "messages": [
                ToolMessage(
                    content=json.dumps(
                        {
                            "training_results_ref": str(results_path),
                            "models": model_ids,
                        }
                    ),
                    name="train_models",
                    tool_call_id=runtime.tool_call_id,
                )
            ],
        }
    )
