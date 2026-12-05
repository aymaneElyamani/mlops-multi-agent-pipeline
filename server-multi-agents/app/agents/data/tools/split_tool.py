
import json

import pandas as pd
from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.types import Command
from sklearn.model_selection import train_test_split

from app.agents.data.state import DataAgentState
from app.agents.helpers.save_manifest_helpers import toJsonManifest

from ..config import output_dir, split_config


@tool(description="Split a dataset into train, validation, and test partitions.")
def split_dataset(
    runtime: ToolRuntime[None, DataAgentState],
) -> Command:
    """Split the state's dataset and record the original partition manifest."""
    dataset_ref = runtime.state["dataset_ref"]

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

    # train : 60%, remaining : 40% (validation + test)

    # 4. Divide the remaining rows into validation and test.
    validation, test = train_test_split(
        remaining,
        test_size=test_ratio / (validation_ratio + test_ratio), # 0.2 / (0.2 + 0.2) = 0.5
        random_state=random_seed,
    )

    # 5. Create a separate temporary folder for this split.
    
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
        },
    }

    manifest_path = output_dir / "partitions.json"
    
    toJsonManifest(  manifest_path, manifest)
    summary = {
        "partitions_ref": str(manifest_path),
        "row_counts": {
            name: len(partition)
            for name, partition in partitions.items()
        },
    }
    return Command(update={
        "partitions_ref": str(manifest_path),
        "messages": [ToolMessage(
            content=json.dumps(summary),
            name="split_dataset",
            tool_call_id=runtime.tool_call_id,
        )],
    })
