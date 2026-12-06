import json
from pathlib import Path

from app.agents.agents_config import ALGORITHMS_BY_TASK, Algorithm, MLTypeProblem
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

    # 1. Load the cleaned partitions manifest. use get_partition_path see file app/agents/helpers/data_helpers.py to get the train CSV path.

    # 2. Read the prepared train CSV.

    # 3. Separate the feature columns (X_train) from the target (y_train).

    # 4. Check that the requested algorithms support the task type. see file /app/agents/agents_config.py

    # 5. For each requested algorithm:
    #    - Create the model with the provided parameters.
    #    - Fit the model using X_train and y_train.
    #    - Save the fitted model as a .joblib file.
    #    - Record its ID, algorithm, parameters, and file path.

    # 6. update manifest_training_results with the training results:
    #    - Task type and target column.
    #    - Cleaned partitions reference.
    #    - Feature columns in training order.
    #    - Saved models and their parameters.

    manifest_training_results = {
        "run_id": run_id,
        "task_type": task_type,
        "target": target,
        "cleaned_partitions_ref": cleaned_partitions_ref,
        "feature_columns": ["surface", "rooms", "city_Casablanca", "city_Rabat"],
        "models": [
            {
                "model_id": "linear_regression",
                "algorithm": "LinearRegression",
                "model_path": "output/training/linear_regression.joblib",
                "parameters": {},
            },
            {
                "model_id": "decision_tree",
                "algorithm": "DecisionTreeRegressor",
                "model_path": "output/training/decision_tree.joblib",
                "parameters": {"max_depth": 5, "random_state": 42},
            },
            {
                "model_id": "random_forest",
                "algorithm": "RandomForestRegressor",
                "model_path": "output/training/random_forest.joblib",
                "parameters": {"n_estimators": 100, "random_state": 42},
            },
        ],
        "training_plan": training_plan.model_dump(mode="json"),
    }

    run_output_dir.mkdir(parents=True, exist_ok=True)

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
