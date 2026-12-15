# Classic (non-agentic) deterministic scikit-learn pipeline used as a scientific baseline.
# It uses the exact same split ratios, random seed, and metrics as the multi-agent pipeline
# so both approaches are compared fairly on identical train/validation/test partitions.

from dataclasses import asdict, dataclass, field
from pathlib import Path
import time
from typing import Any

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeRegressor

from app.agents.agents_config import (
    MLTypeProblem,
    compute_task_metrics,
    evaluation_config_for,
)
from app.agents.data.config import split_config


@dataclass
class ClassicRunMetrics:
    # Structured result returned by one execution of the classic non-agentic pipeline.
    scenario_id: str
    dataset_name: str
    approach: str = "non_agentic"
    status: str = "COMPLETED"
    task_type: str | None = None
    target: str | None = None
    selected_algorithm: str | None = None
    primary_metric: str | None = None
    validation_score: float | None = None
    test_metrics: dict[str, float | None] = field(default_factory=dict)
    total_duration_sec: float = 0.0
    llm_calls: int = 0
    total_tokens: int = 0
    human_gates: int = 0
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def split_dataset_classic(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    # Split the raw dataset into train, validation, and test before any fitting (zero data leakage).
    train_ratio = split_config["train_ratio"]
    validation_ratio = split_config["validation_ratio"]
    test_ratio = split_config["test_ratio"]
    seed = split_config["random_state"]

    train_df, remaining_df = train_test_split(
        df,
        train_size=train_ratio,
        random_state=seed,
    )
    validation_df, test_df = train_test_split(
        remaining_df,
        test_size=test_ratio / (validation_ratio + test_ratio),
        random_state=seed,
    )
    return train_df, validation_df, test_df


def drop_unusable_rows_classic(df: pd.DataFrame, target: str) -> pd.DataFrame:
    # Remove rows with a missing target or missing categorical features (same rule as Data Agent).
    cat_cols = [col for col in df.select_dtypes(exclude="number").columns if col != target]
    return df.dropna(subset=[*cat_cols, target]).reset_index(drop=True)


def build_classic_preprocessor(train_features: pd.DataFrame) -> ColumnTransformer:
    # Build a fixed rule-based preprocessor: mean imputation for numerics, one-hot for categoricals.
    numeric_cols = list(train_features.select_dtypes(include="number").columns)
    categorical_cols = list(train_features.select_dtypes(exclude="number").columns)

    transformers = []
    if numeric_cols:
        transformers.append(("num_impute", SimpleImputer(strategy="mean"), numeric_cols))
    if categorical_cols:
        transformers.append(
            (
                "cat_onehot",
                OneHotEncoder(sparse_output=False, handle_unknown="ignore"),
                categorical_cols,
            )
        )

    preprocessor = ColumnTransformer(
        transformers=transformers,
        remainder="passthrough",
        verbose_feature_names_out=False,
    )
    preprocessor.set_output(transform="pandas")
    return preprocessor


def candidate_estimators_for(task_type: str) -> list[tuple[str, Any]]:
    # Return the fixed list of candidate models for regression or classification.
    task = MLTypeProblem(task_type)
    if task == MLTypeProblem.REGRESSION:
        return [
            ("linear_regression", LinearRegression()),
            ("decision_tree_regressor", DecisionTreeRegressor(max_depth=6, random_state=42)),
            (
                "random_forest_regressor",
                RandomForestRegressor(n_estimators=50, random_state=42),
            ),
        ]
    return [
        ("logistic_regression", LogisticRegression(max_iter=1000, random_state=42)),
        (
            "random_forest_classifier",
            RandomForestClassifier(n_estimators=50, random_state=42),
        ),
    ]


def run_classic_pipeline(
    *,
    scenario_id: str,
    csv_path: Path,
    target: str | None,
    task_type: str | None,
    output_dir: Path,
) -> ClassicRunMetrics:
    # Execute the full non-agentic workflow end-to-end and record timing + held-out test metrics.
    started_at = time.perf_counter()

    # A classic script requires explicit target and task_type configuration; it cannot infer them.
    if not target or not task_type:
        return ClassicRunMetrics(
            scenario_id=scenario_id,
            dataset_name=csv_path.name,
            status="FAILED",
            total_duration_sec=round(time.perf_counter() - started_at, 4),
            error="Classic pipeline requires explicit target and task_type configuration.",
        )

    try:
        df = pd.read_csv(csv_path)
        if target not in df.columns:
            raise ValueError(f"Target column '{target}' does not exist in {csv_path.name}.")

        # Step 1: Split first, then drop unusable rows per partition.
        raw_train, raw_val, raw_test = split_dataset_classic(df)
        train_df = drop_unusable_rows_classic(raw_train, target)
        val_df = drop_unusable_rows_classic(raw_val, target)
        test_df = drop_unusable_rows_classic(raw_test, target)

        X_train_raw, y_train = train_df.drop(columns=[target]), train_df[target]
        X_val_raw, y_val = val_df.drop(columns=[target]), val_df[target]
        X_test_raw, y_test = test_df.drop(columns=[target]), test_df[target]

        # Step 2: Fit preprocessing on train only and transform all splits identically.
        preprocessor = build_classic_preprocessor(X_train_raw)
        X_train = preprocessor.fit_transform(X_train_raw)
        X_val = preprocessor.transform(X_val_raw)
        X_test = preprocessor.transform(X_test_raw)

        # Step 3: Train every fixed candidate and pick the best one on validation only.
        metric_config = evaluation_config_for(task_type)
        primary_metric = metric_config.primary_metric.value
        direction = metric_config.metrics[metric_config.primary_metric].direction
        score_sign = -1 if direction == "maximize" else 1

        best_choice: tuple[float, str, Any] | None = None
        for algo_name, estimator in candidate_estimators_for(task_type):
            estimator.fit(X_train, y_train)
            val_preds = estimator.predict(X_val)
            val_metrics, _ = compute_task_metrics(y_val, val_preds, metric_config)
            primary_score = val_metrics.get(primary_metric)
            if primary_score is None:
                continue
            rank_key = (score_sign * primary_score, algo_name)
            if best_choice is None or rank_key < (score_sign * best_choice[0], best_choice[1]):
                best_choice = (primary_score, algo_name, estimator)

        if best_choice is None:
            raise ValueError("No classic candidate produced a valid validation score.")

        best_val_score, best_algo, best_estimator = best_choice

        # Step 4: Evaluate the winning model once on the held-out test split.
        test_preds = best_estimator.predict(X_test)
        test_metrics, _ = compute_task_metrics(y_test, test_preds, metric_config)

        # Step 5: Bundle preprocessing + winner into a single sklearn Pipeline artifact.
        output_dir.mkdir(parents=True, exist_ok=True)
        bundle = Pipeline(steps=[("preprocess", preprocessor), ("model", best_estimator)])
        joblib.dump(bundle, output_dir / "classic_pipeline.joblib")

        return ClassicRunMetrics(
            scenario_id=scenario_id,
            dataset_name=csv_path.name,
            status="RELEASE_READY",
            task_type=task_type,
            target=target,
            selected_algorithm=best_algo,
            primary_metric=primary_metric,
            validation_score=round(float(best_val_score), 4),
            test_metrics={
                k: round(float(v), 4) if isinstance(v, (int, float)) else None
                for k, v in test_metrics.items()
            },
            total_duration_sec=round(time.perf_counter() - started_at, 4),
        )
    except Exception as exc:
        return ClassicRunMetrics(
            scenario_id=scenario_id,
            dataset_name=csv_path.name,
            status="FAILED",
            task_type=task_type,
            target=target,
            total_duration_sec=round(time.perf_counter() - started_at, 4),
            error=f"{type(exc).__name__}: {exc}",
        )

