
import pandas as pd
from langchain.tools import ToolRuntime, tool

from app.agents.data.state import DataAgentState
from app.agents.helpers.load_json_helpers import get_partition_path

# TODO : In v2, Does Surface < 0 or equal 0 logic make sense? Should we consider Surface = 0 as a missing value?
# TODO : In v2, Does is  it logic to count category like RABAT diff to rabat ?

@tool(description="Summarize the dataset partitions to help plan data cleaning.")
def analyze_dataset(
    runtime: ToolRuntime[None, DataAgentState],
) -> dict[str, object]:
    # Summarize the dataset partitions so the agent can build a cleaning plan.
    partitions_ref = runtime.state["partitions_ref"]

    train_path = get_partition_path(partitions_ref, mode="train")
    validation_path = get_partition_path(partitions_ref, mode="validation")
    test_path = get_partition_path(partitions_ref, mode="test")
    
    # Preserve the existing analysis scope: all three original partitions.
    df =  pd.concat([
        pd.read_csv(train_path),
        pd.read_csv(validation_path),
        pd.read_csv(test_path)
    ])
    # 3. Count rows across the partitions.
    row_count = len(df)
    # 4. Count missing values per feature.
    missing_counts = df.isnull().sum().to_dict()
    # 5. Calculate mean and max and min for numeric features.
    numeric_statistics = {}

    numeric_features = df.select_dtypes(include="number")

    for column in numeric_features.columns:
        # Convert NumPy scalars without rounding integer extrema to floats.
        numeric_statistics[column] = pd.Series({
            "mean": numeric_features[column].mean(),
            "max": numeric_features[column].max(),
            "min": numeric_features[column].min(),
        }, dtype=object).to_dict()
    # 6. Collect unique non-missing categories.
    # TODO decision v1 : dropna for categorical features to avoid including NaN as a category
    categories = {}

    categorical_features = df.select_dtypes(
        exclude="number"
    )

    for column in categorical_features.columns:
        categories[column] = (
            categorical_features[column]
            .dropna()
            .unique()
            .tolist()
        )
    # 7. Return the calculated summary.
    return {
        "row_count": row_count,
        "missing_counts": missing_counts,
        "numeric_statistics": numeric_statistics,
        "categories": categories,
    }
