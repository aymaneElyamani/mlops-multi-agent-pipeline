import json

import pandas as pd
from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.types import Command
from sklearn.model_selection import train_test_split

from app.agents.data.state import DataAgentState
from app.agents.helpers.save_manifest_helpers import toJsonManifest
from app.config import run_output_dir

from ..config import split_config


@tool(description="Split a dataset into train, validation, and test partitions.")
def split_dataset(
    runtime: ToolRuntime[None, DataAgentState],
) -> Command:
    # Split the dataset into train, validation, and test files and save the manifest.
    dataset_ref = runtime.state["dataset_ref"]
    run_id = runtime.state["run_id"]
    run_dir = run_output_dir(run_id)

    train_ratio = split_config["train_ratio"]
    validation_ratio = split_config["validation_ratio"]
    test_ratio = split_config["test_ratio"]
    random_seed = split_config["random_state"]

    df = pd.read_csv(dataset_ref)

    # Split first so later steps learn only from train.
    train, remaining = train_test_split(
        df,
        train_size=train_ratio,
        random_state=random_seed,
    )

    validation, test = train_test_split(
        remaining,
        test_size=test_ratio / (validation_ratio + test_ratio),
        random_state=random_seed,
    )

    # A reused ID must fail before it can replace files from another run.
    run_dir.parent.mkdir(parents=True, exist_ok=True)
    run_dir.mkdir(exist_ok=False)

    partitions = {"train": train, "validation": validation, "test": test}
    paths: dict[str, str] = {}

    for name, partition in partitions.items():
        path = run_dir / f"{name}.csv"
        partition.to_csv(path, index=False)
        paths[name] = str(path)

    manifest = {
        "run_id": run_id,
        "paths": paths,
        "column_types": df.dtypes.astype(str).to_dict(),
        "split_metadata": {
            "train_ratio": train_ratio,
            "validation_ratio": validation_ratio,
            "test_ratio": test_ratio,
            "random_seed": random_seed,
        },
    }

    manifest_path = run_dir / "partitions.json"
    toJsonManifest(manifest_path, manifest)

    summary = {
        "partitions_ref": str(manifest_path),
        "row_counts": {name: len(partition) for name, partition in partitions.items()},
    }

    return Command(
        update={
            "partitions_ref": str(manifest_path),
            "messages": [
                ToolMessage(
                    content=json.dumps(summary),
                    name="split_dataset",
                    tool_call_id=runtime.tool_call_id,
                )
            ],
        }
    )
