import json
from pathlib import Path

import joblib
import pandas as pd
from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.types import Command
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder

from app.agents.data.schemas import PreparationPlan
from app.agents.data.state import DataAgentState
from app.agents.helpers.save_manifest_helpers import toJsonManifest
from app.config import run_output_dir

from ..config import EncodingConfig, ImputationConfig


def _drop_unusable_rows(df: pd.DataFrame, target: str) -> pd.DataFrame:
    # Drop rows with missing target or missing categorical features before fitting.
    cat_cols = [col for col in df.select_dtypes(exclude="number").columns if col != target]
    subset = [*cat_cols, target]
    return df.dropna(subset=subset).reset_index(drop=True)


def build_preprocessor(df_train: pd.DataFrame, plan: PreparationPlan) -> ColumnTransformer:
    # Build a pure scikit-learn ColumnTransformer fitted on train features only.
    transformers = []

    for index, rule in enumerate(plan.imputation):
        col = rule.column
        if col not in df_train.columns:
            raise ValueError(f"Column '{col}' is not a valid feature column (target cannot be transformed).")
        if rule.method == ImputationConfig.MEAN:
            if df_train[col].dropna().empty:
                raise ValueError(f"Cannot fit imputation for column '{col}' without train values")
            imputer = SimpleImputer(strategy="mean")
        elif rule.method in (ImputationConfig.MAX, ImputationConfig.MIN):
            value = df_train[col].max() if rule.method == ImputationConfig.MAX else df_train[col].min()
            if pd.isna(value):
                raise ValueError(f"Cannot fit imputation for column '{col}' without train values")
            imputer = SimpleImputer(strategy="constant", fill_value=float(value))
        else:
            raise ValueError(f"Unsupported imputation method: {rule.method}")
        transformers.append((f"impute_{index}_{col}", imputer, [col]))

    for index, rule in enumerate(plan.encoding):
        col = rule.column
        if col not in df_train.columns:
            raise ValueError(f"Column '{col}' is not a valid feature column (target cannot be transformed).")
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
        else:
            raise ValueError(f"Unsupported encoding method: {rule.method}")
        transformers.append((f"encode_{index}_{col}", encoder, [col]))

    preprocessor = ColumnTransformer(
        transformers=transformers,
        remainder="passthrough",
        verbose_feature_names_out=False,
    )
    preprocessor.set_output(transform="pandas")
    return preprocessor


def _transform_partition(
    df: pd.DataFrame,
    target: str,
    preprocessor: ColumnTransformer,
) -> pd.DataFrame:
    # Apply the train-fitted preprocessor to feature columns and re-attach the target.
    features = preprocessor.transform(df.drop(columns=[target]))
    features[target] = df[target].values
    return features


@tool(description="Prepare partitions of a dataset based on a given plan.")
def cleaning_partitions(
    target: str,
    task_type: str,
    plan: PreparationPlan,
    runtime: ToolRuntime[None, DataAgentState],
) -> Command:
    # Clean the dataset splits and save the preprocessor and manifest.
    partitions_ref = runtime.state["partitions_ref"]
    run_id = runtime.state["run_id"]
    run_dir = run_output_dir(run_id)

    partitions_manifest = json.loads(Path(partitions_ref).read_text(encoding="utf-8"))
    partition_paths = partitions_manifest["paths"]

    df_train = _drop_unusable_rows(pd.read_csv(partition_paths["train"]), target)
    df_validation = _drop_unusable_rows(pd.read_csv(partition_paths["validation"]), target)
    df_test = _drop_unusable_rows(pd.read_csv(partition_paths["test"]), target)

    raw_features = df_train.drop(columns=[target])
    preprocessor = build_preprocessor(raw_features, plan)
    preprocessor.fit(raw_features)

    cleaned_train = _transform_partition(df_train, target, preprocessor)
    cleaned_validation = _transform_partition(df_validation, target, preprocessor)
    cleaned_test = _transform_partition(df_test, target, preprocessor)

    cleaned_train.to_csv(run_dir / "cleaned_train.csv", index=False)
    cleaned_validation.to_csv(run_dir / "cleaned_validation.csv", index=False)
    cleaned_test.to_csv(run_dir / "cleaned_test.csv", index=False)

    preprocessor_path = run_dir / "preprocessor.joblib"
    joblib.dump(preprocessor, preprocessor_path)

    manifest = {
        "run_id": run_id,
        "paths": {
            "train": str(run_dir / "cleaned_train.csv"),
            "validation": str(run_dir / "cleaned_validation.csv"),
            "test": str(run_dir / "cleaned_test.csv"),
        },
        "preprocessing": {
            "preprocessor_ref": str(preprocessor_path),
            "raw_feature_columns": list(raw_features.columns),
            "target": target,
        },
        "plan_applied": plan.model_dump(mode="json"),
    }

    manifest_path = run_dir / "cleaned_partitions.json"
    toJsonManifest(manifest_path, manifest)

    summary = {
        "status": "DATA_READY",
        "target": target,
        "task_type": task_type,
        "row_counts": {
            "train": len(cleaned_train),
            "validation": len(cleaned_validation),
            "test": len(cleaned_test),
        },
    }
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
