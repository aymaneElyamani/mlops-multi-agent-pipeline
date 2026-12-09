from langchain.agents import create_agent

from app.agents.agents_config import MLTypeProblem
from app.agents.data.state import DataAgentState
from app.agents.data.tools import (
    analyze_dataset,
    cleaning_partitions,
    load_dataset,
    split_dataset,
)
from app.pipeline.state import PipelineState
from app.services.llm import llm

from .config import EncodingConfig, ImputationConfig

_data_agent = create_agent(
    state_schema=DataAgentState,
    model=llm,
    tools=[load_dataset, split_dataset, analyze_dataset, cleaning_partitions],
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
        "After cleaning succeeds, briefly report the returned target, "
        "task_type, and cleaned_partitions_ref. "
        "Never invent results or paths."
    ),
)



def run_data_agent(state: PipelineState) :
    agent_input = {
        **state,
        "messages": [
            {
                "role": "user",
                "content": (
                    f"Objective: {state['objective']}\n"
                    f"Dataset reference: {state['dataset_ref']}"
                ),
            }
        ],
    }
    result = _data_agent.invoke(agent_input)
    return {
        "run_id": state["run_id"],
        "partitions_ref": result["partitions_ref"],
        "target": result["target"],
        "task_type": result["task_type"],
        "cleaned_partitions_ref": result["cleaned_partitions_ref"],
        "status": result["status"]
    }

if __name__ == "__main__":
    result = run_data_agent(
        state={
            "cleaned_partitions_ref": None,
            "messages": [],
            "objective": "Predict the price of a house based on its features.",
            "dataset_ref": "inputs/houses.csv",
            "run_id": "12345",
            "status": "PENDING",
            "partitions_ref": None,
            "task_type": None,
            "target": None
        }
    )

    print(result)
