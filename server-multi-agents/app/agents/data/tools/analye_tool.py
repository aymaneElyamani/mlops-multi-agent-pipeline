
from turtle import pd
from app.agents.helpers.load_json_helpers import get_partition_path
import pandas as pd
from langchain_core.tools import tool


@tool
def analyze_train(
    partion_path: str,
):
    """Analyze train features to guide imputation and encoding."""

    train_path = get_partition_path(partion_path, mode="train")
    # 1. Read train_path into a Pandas DataFrame.
    df = pd.read_csv(train_path)
    # 3. Count train rows.
    row_count = len(df)
    # 4. Count missing values per feature.
    missing_counts = df.isnull().sum().to_dict()
    # 5. Calculate mean and max and min for numeric features.
    numeric_statistics = {}

    numeric_features = df.select_dtypes(include="number")

    for column in numeric_features.columns:
        numeric_statistics[column] = {
            "mean": numeric_features[column].mean(),
            "max": numeric_features[column].max(),
            "min": numeric_features[column].min(),
        }
    # 6. Collect unique non-missing categories.
    # decision v1 : dropna for categorical features to avoid including NaN as a category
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

if __name__ == "__main__":
    result = analyze_train.invoke({
        "train_path": "output/train.csv",
    })

    print(result)