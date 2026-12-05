import json
from typing import Any

import joblib
import pandas as pd
from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.types import Command
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder

from app.agents.data.schemas import EncodingRule, ImputationRule, PreparationPlan
from app.agents.data.state import DataAgentState
from app.agents.helpers.load_json_helpers import get_partition_path
from app.agents.helpers.save_manifest_helpers import toJsonManifest

from ..config import EncodingConfig, ImputationConfig, output_dir


def imputation__apply(
    df: pd.DataFrame,
    rules: list[ImputationRule],
):

    for rule in rules:
        column = rule.column

        if rule.method == ImputationConfig.MEAN:
            value = df[column].mean()
        elif rule.method == ImputationConfig.MAX:
            value = df[column].max()
        elif rule.method == ImputationConfig.MIN:
            value = df[column].min()
        else:
            raise ValueError(f"Unsupported method: {rule.method}")

        df[column] = df[column].fillna(value)


def encoding__apply(
    df: pd.DataFrame,
    rules: list[EncodingRule],
    encoders: dict[str, Any] | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:

    result = df.copy()
    fit_on_train = encoders is None

    # print(f"Encoding rules: {encoders}")

    if encoders is None:
        encoders = {}

    for rule in rules:
        column = rule.column

        # Create and fit encoders only during the train call.
        if fit_on_train:
            if rule.method == EncodingConfig.ONE_HOT:
                encoder = OneHotEncoder(
                    sparse_output=False,
                    handle_unknown="ignore",
                    **rule.parameters,
                )
            elif rule.method == EncodingConfig.ORDINAL:
                encoder = OrdinalEncoder(
                    handle_unknown="use_encoded_value",
                    unknown_value=-1,
                    **rule.parameters,
                )

            encoder.fit(df[[column]])
            encoders[column] = encoder

        # Reuse the fitted encoder.
        encoder = encoders[column]
        values = encoder.transform(df[[column]])

        encoded_columns = pd.DataFrame(
            values,
            columns=encoder.get_feature_names_out([column]),
            index=df.index,
        )

        # Replace the original column with its encoded columns.
        result = pd.concat(
            [result.drop(columns=[column]), encoded_columns],
            axis=1,
        )

    return result, encoders

def drop_missing_targets(
    df: pd.DataFrame,
    target_column: str,
) -> pd.DataFrame:
     return df.dropna(subset=[target_column])

def drop_missing_categorical_features(
    df: pd.DataFrame,
    target: str,
    categorical_columns: list[str] | None = None,
) -> pd.DataFrame:
    """Drop rows where any categorical feature (excluding target) is NaN."""
    if categorical_columns is None:
        categorical_columns = [
            col
            for col in df.select_dtypes(exclude="number").columns
            if col != target
        ]
    return df.dropna(subset=categorical_columns).reset_index(drop=True)



@tool(description="Prepare partitions of a dataset based on a given plan.")
def cleaning_partitions(
    target: str,
    task_type: str,
    plan: PreparationPlan,
    runtime: ToolRuntime[None, DataAgentState],
) -> Command:
    """Prepare the state's partitions and publish the successful Data handoff."""

    # 1. Load the partitions from the provided reference.
    partitions_ref = runtime.state["partitions_ref"]

    train_partition_path = get_partition_path(partitions_ref, "train")
    validation_partition_path = get_partition_path(partitions_ref, "validation")
    test_partition_path = get_partition_path(partitions_ref, "test")

    df_train = pd.read_csv(train_partition_path)
    df_validation = pd.read_csv(validation_partition_path)
    df_test = pd.read_csv(test_partition_path)

    
    # drop the target column from the features for imputation and encoding
    df_train = drop_missing_categorical_features(df_train, target)
    df_validation = drop_missing_categorical_features(df_validation, target)
    df_test = drop_missing_categorical_features(df_test, target)

    df_train = drop_missing_targets(df_train, target)
    df_validation = drop_missing_targets(df_validation, target)
    df_test = drop_missing_targets(df_test, target)

    # 2. Apply the imputation rules to the specified columns.
    imputation__apply(df_train, plan.imputation)
    imputation__apply(df_validation, plan.imputation)
    imputation__apply(df_test, plan.imputation)
    # 3. Apply the encoding rules to the specified columns.


    df_train, encoders = encoding__apply(
        df=df_train,
        rules=plan.encoding,
    )

    

    df_validation, _ = encoding__apply(df_validation, plan.encoding, encoders)

    df_test, _ = encoding__apply(df_test, plan.encoding, encoders)

    df_train.to_csv(output_dir / "cleaned_train.csv", index=False)
    df_validation.to_csv(output_dir / "cleaned_validation.csv", index=False)
    df_test.to_csv(output_dir / "cleaned_test.csv", index=False)

    encoders_path = output_dir / "encoders.joblib"

    joblib.dump(encoders, encoders_path)

    manifest = {
        "paths": {
            "train": str(output_dir / "cleaned_train.csv"),
            "validation": str(output_dir / "cleaned_validation.csv"),
            "test": str(output_dir / "cleaned_test.csv"),
        },
        "preprocessing": {
            "encoders_ref": str(encoders_path),
            "target": target,
        },
        "plan_applied": plan.model_dump(mode="json"),
    }

    manifest_path = output_dir / "cleaned_partitions.json"

    toJsonManifest(manifest_path, manifest)

    summary = {
        "cleaned_partitions_ref": str(manifest_path),
        "target": target,
        "task_type": task_type,
    }
    # Keep the original manifest available for analysis or another preparation plan.
    return Command(update={
        "cleaned_partitions_ref": str(manifest_path),
        "status": "DATA_READY",
        "target": target,
        "partitions_ref": partitions_ref,
        "task_type": task_type,
        "messages": [ToolMessage(
            content=json.dumps(summary),
            name="cleaning_partitions",
            tool_call_id=runtime.tool_call_id,
        )],
    })
