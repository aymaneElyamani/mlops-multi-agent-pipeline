from langchain.agents import create_agent

from app.agents.training.state import TrainingAgentState
from app.pipeline.state import PipelineState
from app.services.llm import llm

from ..agents_config import ALGORITHMS_BY_TASK, Algorithm
from . import train_models

training_agent = create_agent(
    model=llm,
    tools=[train_models],
    state_schema=TrainingAgentState,
    system_prompt=(
        "You are the Training Agent of a supervised ML pipeline. "
        "Use the provided cleaned partitions reference, target, and task type. "
        "If required information is missing, ask for it and stop. "
        "Build a training_plan matching the train_models input schema. "
        f"Choose algorithms only from this mapping: {ALGORITHMS_BY_TASK}.ids to use{Algorithm} "
        "Use the algorithms corresponding to the identified task type. "
        "Use default parameters unless supported custom values are requested. "
        "Pass training_plan explicitly when calling train_models. "
        "The Data Agent has already prepared the data; "
        "do not repeat preprocessing. "
        "Fit models on train only. "
        "After success, report the trained models and training_results_ref. "
        "Do not invent results, metrics, or paths. "
        "If the tool fails, report the failure."
    ),
)


def run_training_agent(state: PipelineState):
    """Run the training agent with the given state."""

    input_agent = {
        **state,
        "messages": [
            {
                "role": "user",
                "content": (
                    f"Load the prepared training data. "
                    f"partitions_ref: {state.get('cleaned_partitions_ref')}; "
                    f"target: {state.get('target')}; "
                    f"task_type: {state.get('task_type')}."
                ),
            }
        ],
    }
    return training_agent.invoke(input_agent)


if __name__ == "__main__":
    result = training_agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "Load the prepared training data. "
                        "partitions_ref: output/cleaned_partitions.json;"
                        "target: price; "
                        "task_type: regression."
                    ),
                }
            ]
        }
    )

    # Show the tool call, its response, and the agent's final summary.
    for message in result["messages"]:
        message.pretty_print()
