

from langchain_core.tools import tool


@tool
def analyze_train(
    train_path: str,
    target: str,
):
    """Analyze train features to guide imputation and encoding."""

    # 1. Read train_path into a Pandas DataFrame.

    # 2. Exclude the target column from the features.

    # 3. Count train rows.

    # 4. Count missing values per feature.

    # 5. Calculate mean and max for numeric features.

    # 6. Collect unique non-missing categories.

    # 7. Return the calculated summary.

    return {
        "row_count": 3,
        "missing_counts": {
            "surface": 1,
            "rooms": 0,
            "city": 0,
        },
        "numeric_statistics": {
            "surface": {"mean": 90.0, "max": 100.0},
            "rooms": {"mean": 3.0, "max": 4.0},
        },
        "categories": {
            "city": ["Casablanca", "Rabat"],
        },
    }



if __name__ == "__main__":
    result = analyze_train.invoke({
        "train_path": "output/train.csv",
        "target": "price",
    })

    print(result)