from pathlib import Path
from typing import Any

import pandas as pd
from langchain.tools import ToolRuntime, tool

from app.agents.data.state import DataAgentState


@tool(description="Load a CSV dataset and return its reference and schema.")


# bucket_name: str,
# object_name: str,
# with minio load_dataset( bucket_name: str, object_name: str) -> dict[str, Any]:)

def load_dataset(runtime: ToolRuntime[None, DataAgentState]) -> dict[str, Any]:
    # Read the dataset file and return only its path and schema, not its rows.
    dataset_path = runtime.state["dataset_ref"]

    # TODO: this just to test the tool In V1
    df = pd.read_csv(dataset_path)

    # TODO:load files from minio and save them locally, then return the local path and schema V2
    # 1. Download the CSV from MinIO.
    # 2. Save it locally, for example: inputs/houses.csv.
    # 3. Read the local CSV with Pandas.

    dataset_name = runtime.state.get("dataset_name") or Path(dataset_path).name
    return {
        "dataset_name": dataset_name,
        "schema": {
            "row_count": len(df),
            "column_types": df.dtypes.astype(str).to_dict(),
        },
    }
