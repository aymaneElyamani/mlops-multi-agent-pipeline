import json
from pathlib import Path

import pandas as pd
from langchain_core.tools import tool
from sklearn.model_selection import train_test_split

from ..config import split_config


@tool(description="Split a dataset into train, validation, and test partitions.")
def split_dataset(
    dataset_ref: str,
):

    train_ratio = split_config["train_ratio"]
    validation_ratio = split_config["validation_ratio"]
    test_ratio = split_config["test_ratio"]
    random_seed= split_config["random_state"]


    # 2. Load the raw dataset.
    df = pd.read_csv(dataset_ref)

    # 3. Separate train from the remaining rows.
    train, remaining = train_test_split(
        df,
        train_size=train_ratio,
        random_state=random_seed,
    )

    # 4. Divide the remaining rows into validation and test.
    validation, test = train_test_split(
        remaining,
        test_size=test_ratio / (validation_ratio + test_ratio),
        random_state=random_seed,
    )

    # 5. Create a separate temporary folder for this split.
    output_dir = Path("output")
    output_dir.mkdir(parents=True, exist_ok=True)

    partitions = {
        "train": train,
        "validation": validation,
        "test": test,
    }

    paths = {}

    for name, partition in partitions.items():
        path = output_dir / f"{name}.csv"
        partition.to_csv(path, index=False)
        paths[name] = str(path)

    # 6. Record paths and original row membership.
    manifest = {
        "paths": paths,
        "column_types": df.dtypes.astype(str).to_dict(),
        "split_metadata": {
            "train_ratio": train_ratio,
            "validation_ratio": validation_ratio,
            "test_ratio": test_ratio,
            "random_seed": random_seed,
            "partition_row_ids": {
                name: partition.index.tolist()
                for name, partition in partitions.items()
            },
        },
    }

    manifest_path = output_dir / "partitions.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )

    return {
        "partitions_ref": str(manifest_path),
        "row_counts": {
            name: len(partition)
            for name, partition in partitions.items()
        },
    }