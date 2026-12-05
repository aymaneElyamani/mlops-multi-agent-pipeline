from typing import Any, Literal

import pandas as pd
from langchain.tools import tool
from pydantic import BaseModel, Field
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder

from app.agents.helpers.load_json_helpers import get_partition_path
from app.agents.helpers.save_manifest_helpers import toJsonManifest

from ..config import EncodingConfig, ImputationConfig, output_dir


class ImputationRule(BaseModel):
    column: str
    method: Literal[ImputationConfig.MEAN, ImputationConfig.MAX, ImputationConfig.MIN]


class EncodingRule(BaseModel):
    column: str
    method: Literal[EncodingConfig.ONE_HOT, EncodingConfig.ORDINAL]
    parameters: dict[str, Any] = Field(default_factory=dict)


class PreparationPlan(BaseModel):
    imputation: list[ImputationRule] = Field(default_factory=list)
    encoding: list[EncodingRule] = Field(default_factory=list)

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

        df[column] = df[column].fillna(value, inplace=True)


def encoding__apply(
    df: pd.DataFrame,
    rules: list[EncodingRule],
    encoders: dict[str, Any] | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:

    result = df.copy()
    fit_on_train = encoders is None

    print(f"Encoding rules: {encoders}")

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
def cleaning_partitions(partitions_ref: str, plan: PreparationPlan, target: str):

    # 1. Load the partitions from the provided reference.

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

    # manifest = pd.DataFrame({
    #     "paths": {
    #         "train": str(output_dir / "cleaned_train.csv"),
    #         "validation": str(output_dir / "cleaned_validation.csv"),
    #         "test": str(output_dir / "cleaned_test.csv"),
    #     },
    #     "preprocessing": {
    #         "encoders": {col: encoders[col].get_params() for col in encoders},
    #         "target": target,
    #     },
    # })

    manifest = {
        "paths": {
            "train": str(output_dir / "cleaned_train.csv"),
            "validation": str(output_dir / "cleaned_validation.csv"),
            "test": str(output_dir / "cleaned_test.csv"),
        },
        "preprocessing": {
            "encoders_ref": "str(encoders_path)",
            "target": target,
        },
        "plan_applied": plan.model_dump(mode="json"),
    }

    manifest_path = output_dir / "cleaned_partitions.json"

    toJsonManifest(manifest_path, manifest)
    return {
        "cleaned_partitions_ref": str(manifest_path),
    }


if __name__ == "__main__":
    # Example usage
    plan = PreparationPlan(
        imputation=[
            ImputationRule(column="surface", method=ImputationConfig.MEAN),
            ImputationRule(column="rooms", method=ImputationConfig.MAX),
        ],
        encoding=[
            EncodingRule(column="city", method=EncodingConfig.ONE_HOT),
        ],
    )

    result = cleaning_partitions.invoke(
        {
            "partitions_ref": "output/partitions.json",
            "plan": plan,
            "target": "price",
        }
    )
    print(result)
