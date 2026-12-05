from langchain.agents import create_agent

from app.agents.data.tools import (
    analyze_dataset,
    cleaning_partitions,
    load_dataset,
    split_dataset,
)
from app.services.llm import llm

from .config import EncodingConfig, ImputationConfig, MLTypeProblem

data_agent = create_agent(
    model=llm,
    tools=[load_dataset, split_dataset, analyze_dataset, cleaning_partitions],
    system_prompt=(
        "You are the Data Agent of a supervised ML pipeline. "
        "Follow these steps in order.\n\n"
        "1. LOAD THE DATASET\n"
        "Call load_dataset with dataset_path using the dataset location provided by the user. "
        "Keep the returned dataset_ref and schema.\n\n"
        "2. IDENTIFY THE TASK AND TARGET\n"
        "Use the user's objective and the schema to identify the task "
        f"type and target column. Supported task types: {MLTypeProblem.allValues()}. "
        "Do not determine the task solely from the target's storage type. "
        "If the target is missing or ambiguous, ask the user to clarify and stop. "
        "If the task is unsupported, explain the supported types and stop.\n\n"
        "3. SPLIT THE DATASET\n"
        "Call split_dataset with dataset_ref (split settings are configured internally by the tool). "
        "Keep the returned partitions_ref and row_counts.\n\n"
        "4. ANALYZE PARTITIONS\n"
        "Call analyze_dataset with the partitions_ref returned by split_dataset. "
        "Use the returned row_count, missing_counts, numeric_statistics, and categories "
        "to choose preparation operations.\n\n"
        "5. BUILD THE PREPARATION PLAN\n"
        "Build a plan matching PreparationPlan for cleaning_partitions. "
        "imputation must be a list of rules with column and method "
        f"({ImputationConfig.allValues()}). "
        "encoding must be a list of rules with column, method "
        f"({EncodingConfig.allValues()}), and parameters (dict, default {{}}). "
        "Only impute numeric columns and only encode non-numeric categorical columns. "
        "Do not transform the target column. "
        "Use empty lists when no operation is needed.\n\n"
        "6. CLEAN THE PARTITIONS\n"
        "Call cleaning_partitions with partitions_ref, plan, and target. "
        "Keep the returned cleaned_partitions_ref.\n\n"
        "7. REPORT THE RESULT\n"
        "After cleaning succeeds, report the task type, target, partition row_counts "
        "from split_dataset, the preparation plan applied, and the returned cleaned_partitions_ref. "
        "Do not invent results, statistics, or paths. "
        "Only report references returned by the tools."
    ),
)

if __name__ == "__main__":
    result = data_agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "Dataset: inputs/houses.csv. "
                        "I want to predict the price of a house."
                    ),
                }
            ]
        }
    )

    print(result["messages"][-1].content)
