import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.types import Command
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder

from app.agents.data.schemas import EncodingRule, ImputationRule, PreparationPlan
from app.agents.data.state import DataAgentState
from app.agents.helpers.save_manifest_helpers import toJsonManifest
from app.config import run_output_dir

from ..config import EncodingConfig, ImputationConfig


def imputation__apply(
    df: pd.DataFrame,
    rules: list[ImputationRule],
    fitted_values: dict[str, float] | None = None,
) -> dict[str, float]:
    """Fit numeric replacements on train, or apply values fitted on train."""
    values = {} if fitted_values is None else fitted_values

    for rule in rules:
        column = rule.column

        if fitted_values is None:
            if rule.method == ImputationConfig.MEAN:
                value = df[column].mean()
            elif rule.method == ImputationConfig.MAX:
                value = df[column].max()
            elif rule.method == ImputationConfig.MIN:
                value = df[column].min()
            else:
                raise ValueError(f"Unsupported method: {rule.method}")
            if pd.isna(value):
                raise ValueError(
                    f"Cannot fit imputation for column '{column}' without train values"
                )

            values[column] = float(value)
        elif column not in values:
            raise ValueError(f"Missing fitted imputation value for column '{column}'")

        df[column] = df[column].fillna(values[column])

    return values


def encoding__apply(
    df: pd.DataFrame,
    rules: list[EncodingRule],
    encoders: dict[str, Any] | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:

    result = df.copy()
    fit_on_train = encoders is None

    if encoders is None:
        encoders = {}

    for rule in rules:
        column = rule.column

        # Fit on train so validation and test use the same categories.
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

        encoder = encoders[column]
        values = encoder.transform(df[[column]])

        encoded_columns = pd.DataFrame(
            values,
            columns=encoder.get_feature_names_out([column]),
            index=df.index,
        )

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
            col for col in df.select_dtypes(exclude="number").columns if col != target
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

    partitions_ref = runtime.state["partitions_ref"]
    run_id = runtime.state["run_id"]
    run_dir = run_output_dir(run_id)

    # Read only files owned by this run.
    partitions_path = Path(partitions_ref)

    partitions_manifest = json.loads(partitions_path.read_text(encoding="utf-8"))

    partition_paths = partitions_manifest["paths"]

    df_train = pd.read_csv(partition_paths["train"])
    df_validation = pd.read_csv(partition_paths["validation"])
    df_test = pd.read_csv(partition_paths["test"])

    # Remove rows that cannot be used with the selected target or features.
    df_train = drop_missing_categorical_features(df_train, target)
    df_validation = drop_missing_categorical_features(df_validation, target)
    df_test = drop_missing_categorical_features(df_test, target)

    df_train = drop_missing_targets(df_train, target)
    df_validation = drop_missing_targets(df_validation, target)
    df_test = drop_missing_targets(df_test, target)

    # Learn missing values from train, then reuse them for both other partitions.
    imputation_values = imputation__apply(df_train, plan.imputation)
    imputation__apply(df_validation, plan.imputation, imputation_values)
    imputation__apply(df_test, plan.imputation, imputation_values)

    # Fit encoders on train and keep the feature columns consistent.
    df_train, encoders = encoding__apply(
        df=df_train,
        rules=plan.encoding,
    )

    df_validation, _ = encoding__apply(df_validation, plan.encoding, encoders)

    df_test, _ = encoding__apply(df_test, plan.encoding, encoders)

    # Save prepared data and fitted values beside this run's raw partitions.
    df_train.to_csv(run_dir / "cleaned_train.csv", index=False)
    df_validation.to_csv(run_dir / "cleaned_validation.csv", index=False)
    df_test.to_csv(run_dir / "cleaned_test.csv", index=False)

    encoders_path = run_dir / "encoders.joblib"
    imputation_values_path = run_dir / "imputation_values.json"

    joblib.dump(encoders, encoders_path)
    toJsonManifest(imputation_values_path, imputation_values)

    manifest = {
        "run_id": run_id,
        "paths": {
            "train": str(run_dir / "cleaned_train.csv"),
            "validation": str(run_dir / "cleaned_validation.csv"),
            "test": str(run_dir / "cleaned_test.csv"),
        },
        "preprocessing": {
            "encoders_ref": str(encoders_path),
            "imputation_values_ref": str(imputation_values_path),
            "target": target,
        },
        "plan_applied": plan.model_dump(mode="json"),
    }

    manifest_path = run_dir / "cleaned_partitions.json"

    toJsonManifest(manifest_path, manifest)

    summary = {
        "cleaned_partitions_ref": str(manifest_path),
        "target": target,
        "task_type": task_type,
    }

    # Keep the original manifest for later analysis or another preparation plan.
    return Command(
        update={
            "cleaned_partitions_ref": str(manifest_path),
            "status": "DATA_READY",
            "target": target,
            "partitions_ref": partitions_ref,
            "task_type": task_type,
            "messages": [
                ToolMessage(
                    content=json.dumps(summary),
                    name="cleaning_partitions",
                    tool_call_id=runtime.tool_call_id,
                )
            ],
        }
    )
