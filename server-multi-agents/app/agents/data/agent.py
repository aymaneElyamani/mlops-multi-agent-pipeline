from pathlib import Path

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langgraph.graph import END, START, StateGraph

from app.agents.agents_config import MLTypeProblem
from app.agents.data.state import DataAgentState
from app.agents.data.tools import (
    analyze_dataset,
    cleaning_partitions,
    load_dataset,
    split_dataset,
)
from app.services.llm import llm

from .config import EncodingConfig, ImputationConfig

data_agent = create_agent(
    state_schema=DataAgentState,
    model=llm,
    tools=[load_dataset, split_dataset, analyze_dataset, cleaning_partitions],
    middleware=[
        HumanInTheLoopMiddleware(
            interrupt_on={
                "cleaning_partitions": {
                    "allowed_decisions": ["approve", "edit", "reject"],
                }
            }
        )
    ],
    system_prompt=(
        "You are the Data Agent of a supervised ML pipeline. "
        "Call load_dataset, then identify the target and task type from "
        "the user's objective and schema. "
        f"Supported tasks: {MLTypeProblem.allValues()}. "
        "Ask for clarification and stop if the target or task is ambiguous; "
        "stop and explain if the task is unsupported. "
        "Call split_dataset, then analyze_dataset. "
        "Build a PreparationPlan using numeric imputation methods "
        f"{ImputationConfig.allValues()} and categorical encoding methods "
        f"{EncodingConfig.allValues()}. "
        "Use lists of rules; encoding parameters default to {}. "
        "Never transform the target; use empty lists when no operation is needed. "
        "Call cleaning_partitions to apply the plan. "
        "Follow each tool's input schema and use references from state "
        "or previous tool results. "
        "After cleaning succeeds, briefly confirm the target and task type in plain language. "
        "Never include internal file paths, folder paths, S3/MinIO URIs, or internal reference "
        "names (such as cleaned_partitions_ref or dataset_ref) in any user-facing response. "
        "Never invent results or statistics."
    ),
)


def _prepare_messages(state: DataAgentState) -> dict[str, object]:
    # Only add the opening prompt on the first turn; keep existing chat history on replies.
    if state.get("messages"):
        return {}
    dataset_name = state.get("dataset_name") or Path(state["dataset_ref"]).name
    return {
        "messages": [
            {
                "role": "user",
                "content": (
                    f"Objective: {state['objective']}\n"
                    f"Dataset file: {dataset_name}"
                ),
            }
        ]
    }


_data_workflow = StateGraph(DataAgentState)
_data_workflow.add_node("prepare", _prepare_messages)
_data_workflow.add_node("agent", data_agent)
_data_workflow.add_edge(START, "prepare")
_data_workflow.add_edge("prepare", "agent")
_data_workflow.add_edge("agent", END)

run_data_agent = _data_workflow.compile()


if __name__ == "__main__":
    result = run_data_agent.invoke(
        {
            "cleaned_partitions_ref": None,
            "messages": [],
            "objective": "Predict the price of a house based on its features.",
            "dataset_ref": "inputs/houses.csv",
            "run_id": "12345",
            "status": "PENDING",
            "partitions_ref": None,
            "task_type": None,
            "target": None,
        }
    )

    print(result)
