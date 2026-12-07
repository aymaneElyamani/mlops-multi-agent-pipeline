import json

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.tree import DecisionTreeRegressor

from app.agents.agents_config import ALGORITHMS_BY_TASK, Algorithm, MLTypeProblem
from app.agents.helpers.load_json_helpers import get_partition_path
from app.agents.helpers.save_manifest_helpers import toJsonManifest
from app.agents.training.schemas import ModelConfig, TrainingPlan
from app.agents.training.state import TrainingAgentState
from app.config import output_dir
from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.types import Command


@tool(description="Train models according to the validated training plan.")
def train_models(
    training_plan: TrainingPlan,
    runtime: ToolRuntime[None, TrainingAgentState],
) -> Command:

    cleaned_partitions_ref = runtime.state["cleaned_partitions_ref"]

    target = runtime.state["target"]
    task_type = runtime.state["task_type"]
    run_id = runtime.state["run_id"]

    run_output_dir = output_dir / run_id

    results_path = run_output_dir / "training_results.json"

    # 1. Load the cleaned partitions manifest and resolve its training CSV path.
    train_path = get_partition_path(cleaned_partitions_ref, mode="train")

    # 2. Read the prepared training CSV.
    train_data = pd.read_csv(train_path)

    # 3. Separate the feature columns (X_train) from the target (y_train).
    if target not in train_data.columns:
        raise ValueError(f"Target column '{target}' is missing from the training data.")

#TODO: v1 --> a modifier
    feature_columns = [column for column in train_data.columns if column != target]
    if not feature_columns:
        raise ValueError("The training data must contain at least one feature column.")
    if train_data.empty:
        raise ValueError("The training data contains no rows.")

    # 4. Check that the requested algorithms support the task type.
    task = MLTypeProblem(task_type)
    supported_algorithms = ALGORITHMS_BY_TASK[task]
    # TODO: v1 --> to be moved in config
    model_factories = {
        Algorithm.LINEAR_REGRESSION: LinearRegression,
        Algorithm.DECISION_TREE_REGRESSOR: DecisionTreeRegressor,
        Algorithm.RANDOM_FOREST_REGRESSOR: RandomForestRegressor,
        Algorithm.LOGISTIC_REGRESSION: LogisticRegression,
        Algorithm.RANDOM_FOREST_CLASSIFIER: RandomForestClassifier,
    }

    if not training_plan.selectedModels:
        raise ValueError("The training plan must select at least one model.")

    run_output_dir.mkdir(parents=True, exist_ok=True)
    trained_models = []
    X_train = train_data[feature_columns]
    y_train = train_data[target]

    # 5. Create, fit, save, and record each requested algorithm.
    for index, model_config in enumerate(training_plan.selectedModels, start=1):
        
        algorithm = Algorithm(model_config.algorithm)
       
        estimator = model_factories[algorithm](**model_config.hyperparameters)
        estimator.fit(X_train, y_train)

        model_path = run_output_dir / f"model_{index}_{algorithm.value}.joblib"
        joblib.dump(estimator, model_path)
        trained_models.append(
            {
                "model_id": model_config.model_id,
                "algorithm": algorithm.value,
                "model_path": str(model_path),
                "parameters": model_config.hyperparameters,
            }
        )

    # 6. Record the task, cleaned data reference, feature order, and trained models.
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

    return Command(
        update={
            "status": "MODELS_TRAINED",
            "training_results_ref": str(results_path),
            "messages": [
                ToolMessage(
                    content=json.dumps(
                        {
                            "training_results_ref": str(results_path),
                            "models": [
                                model["model_id"]
                                for model in manifest_training_results["models"]
                            ],
                        }
                    ),
                    name="train_models",
                    tool_call_id=runtime.tool_call_id,
                )
            ],
        }
    )


if __name__ == "__main__":
    # Local file-saving test only. These inputs do not prove a valid plan.
    example_state: TrainingAgentState = {
        "run_id": "training_example",
        "status": "DATA_READY",
        "cleaned_partitions_ref": "output/cleaned_partitions.json",
        "target": "price",
        "task_type": "regression",
        "messages": [],
    }

    taining_plan = TrainingPlan(
        selectedModels=[
            ModelConfig(
                model_id=ALGORITHMS_BY_TASK[MLTypeProblem.REGRESSION][
                    Algorithm.LINEAR_REGRESSION
                ],
                algorithm=Algorithm.LINEAR_REGRESSION,
                hyperparameters={},
            ),
            ModelConfig(
                model_id=ALGORITHMS_BY_TASK[MLTypeProblem.REGRESSION][
                    Algorithm.DECISION_TREE_REGRESSOR
                ],
                algorithm=Algorithm.DECISION_TREE_REGRESSOR,
                hyperparameters={"max_depth": 5, "random_state": 42},
            ),
        ]
    )
    # Agents inject runtime. A direct .invoke() test must supply it explicitly.
    example_runtime = ToolRuntime(
        state=example_state,
        context=None,
        config={},
        stream_writer=lambda _: None,
        tool_call_id="test-train-models",
        store=None,
    )
    result = train_models.invoke(
        {"runtime": example_runtime, "training_plan": taining_plan}
    )
    print(result.update["messages"][0].content)


# server-multi-agents/app/agents/training/tools/train_models_tool.py
