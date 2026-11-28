from langchain.agents import create_agent

from app.agents.data.tools import load_dataset, split_dataset
from app.services.llm import llm

from .config import task_types

data_agent = create_agent(
    model=llm,
    tools=[load_dataset, split_dataset],
    system_prompt=(
    "You are the Data Agent of a supervised ML pipeline. "
    "Follow these steps in order: "

    "1. Call load_dataset with the CSV path provided by the user. "

    "2. Use the returned schema and the user's objective to identify "
    f"{task_types} and the target column. if the target column is not present, ask the user to provide it. and if the task type is not one of {task_types}, say that you can only handle those two types. "

    "3. Call split_dataset using the dataset_ref returned by load_dataset, "

    "4. After the split succeeds, report the task type, target column, "
    "row counts for each partition, and partitions_ref. "

    "Do not perform preprocessing yet. "
    "Do not invent tool results or file paths."
),
)


if __name__ == "__main__":
    result = data_agent.invoke({
        "messages": [
            {
                "role": "user",
                "content": (
                    "Dataset: inputs/houses.csv. "
                    "I want to predict the price of a house."
                ),
            }
        ]
    })

    print(result["messages"][-1].content)