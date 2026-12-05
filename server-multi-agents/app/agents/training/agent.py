from langchain.agents import create_agent

from app.agents.training.state import TrainingAgentState
from app.pipeline.state import PipelineState
from app.services.llm import llm

from . import train_models

training_agent = create_agent(
    model=llm,
    tools=[train_models],
    state_schema=TrainingAgentState,
    system_prompt=(
        "You are the Training Agent of a supervised ML pipeline. "
        "For now, your only task is to load prepared training data.\n\n"
        "1. Read the partition manifest reference, target, and task type "
        "provided by the user. If any is missing, ask for it.\n"
        "2. Call load_training_data with those exact values.\n"
        "3. Report the returned file references, task type, target, "
        "feature columns, and row counts.\n\n"
        "The Data Agent has already prepared the data. "
        "Do not repeat preprocessing or start training. "
        "Do not invent results. If the tool fails, report the failure."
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
        ]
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