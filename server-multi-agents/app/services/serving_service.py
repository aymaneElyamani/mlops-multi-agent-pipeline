# Service to load released sklearn pipelines and serve public predictions.

from functools import lru_cache
import json
import math
from pathlib import Path
from typing import Any

from fastapi import HTTPException
import joblib
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sqlalchemy.orm import Session

from app.api.schemas import (
    InputFeatureSchema,
    PredictionRequest,
    PredictionResponse,
    ServedModelInfo,
)
from app.config import run_output_dir
from app.repositories.pipeline_repository import PipelineRepository
from app.services.storage_service import StorageService, get_storage_service


def _to_json_scalar(value: Any) -> Any:
    # Convert NumPy scalars and non-finite floats into JSON-safe Python values.
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def extract_input_schema(
    preprocessor: Any,
    raw_columns: list[str] | None = None,
    sample_df: pd.DataFrame | None = None,
) -> list[dict[str, Any]]:
    # Build input form metadata (type, categories, example, min/max) from the preprocessor and train data.
    inferred_cols = list(raw_columns or [])
    if not inferred_cols and hasattr(preprocessor, "feature_names_in_"):
        inferred_cols = [str(c) for c in preprocessor.feature_names_in_]
    if not inferred_cols and sample_df is not None:
        inferred_cols = [str(c) for c in sample_df.columns]

    # Inspect fitted ColumnTransformer steps for categorical options and imputation defaults.
    categories_by_col: dict[str, list[str]] = {}
    imputer_defaults: dict[str, Any] = {}
    for _, transformer, cols in getattr(preprocessor, "transformers_", []):
        if transformer in ("drop", "passthrough") or not isinstance(cols, (list, tuple)):
            continue
        col_list = [str(c) for c in cols]
        if hasattr(transformer, "categories_"):
            for col_name, cats in zip(col_list, transformer.categories_):
                categories_by_col[col_name] = [str(c) for c in cats if pd.notna(c)]
        if hasattr(transformer, "statistics_"):
            for col_name, stat in zip(col_list, transformer.statistics_):
                imputer_defaults[col_name] = _to_json_scalar(stat)

    schema: list[dict[str, Any]] = []
    for col in inferred_cols:
        series = sample_df[col].dropna() if (sample_df is not None and col in sample_df.columns) else None
        is_categorical = col in categories_by_col or (
            series is not None and not pd.api.types.is_numeric_dtype(series)
        )

        if is_categorical:
            options = categories_by_col.get(col)
            if not options and series is not None and not series.empty:
                options = [str(v) for v in series.astype(str).unique().tolist()[:50]]
            options = options or []
            example = options[0] if options else ""
            schema.append(
                {
                    "name": col,
                    "type": "categorical",
                    "options": options,
                    "example": example,
                    "min": None,
                    "max": None,
                }
            )
            continue

        min_val: float | None = None
        max_val: float | None = None
        example: Any = imputer_defaults.get(col)

        if series is not None and not series.empty:
            numeric = pd.to_numeric(series, errors="coerce").dropna()
            if not numeric.empty:
                min_val = _to_json_scalar(round(float(numeric.min()), 4))
                max_val = _to_json_scalar(round(float(numeric.max()), 4))
                if example is None:
                    example = _to_json_scalar(round(float(numeric.median()), 4))
        if isinstance(example, float):
            example = round(example, 4)

        schema.append(
            {
                "name": col,
                "type": "numeric",
                "options": [],
                "example": example if example is not None else 0,
                "min": min_val,
                "max": max_val,
            }
        )

    return schema


@lru_cache(maxsize=32)
def _load_cached_pipeline(pipeline_path: str, _mtime_ns: int) -> Pipeline:
    # Keep recently used released pipelines in memory for fast repeated predictions.
    loaded = joblib.load(pipeline_path)
    if not isinstance(loaded, Pipeline):
        raise ValueError("Released artifact is not a valid scikit-learn Pipeline")
    return loaded


class ServingService:
    def __init__(self, db: Session, storage: StorageService | None = None) -> None:
        self._runs = PipelineRepository(db)
        self._storage = storage or get_storage_service()

    def _ensure_release_file(self, run_id: str, relative_path: str) -> Path:
        # Resolve a release file inside output/<run_id>, pulling from MinIO if missing locally.
        run_dir = run_output_dir(run_id).resolve()
        candidate = (run_dir / relative_path).resolve()
        try:
            candidate.relative_to(run_dir)
        except ValueError as error:
            raise HTTPException(status_code=422, detail="Invalid release artifact path") from error

        if not candidate.is_file() and self._storage.enabled:
            try:
                self._storage.download_file(f"runs/{run_id}/{relative_path}", candidate)
            except Exception as error:
                raise HTTPException(
                    status_code=404,
                    detail=f"Released model artifact not found: {relative_path}",
                ) from error

        if not candidate.is_file():
            raise HTTPException(
                status_code=404,
                detail=f"Released model artifact not found: {relative_path}",
            )
        return candidate

    def _load_release_bundle(self, run_id: str) -> tuple[Any, dict[str, Any], Pipeline]:
        # Load the released run record, metadata.json, and cached sklearn Pipeline.
        run = self._runs.get_released_by_run_id(run_id)
        if run is None:
            raise HTTPException(
                status_code=404,
                detail="Deployed model not found or not released yet.",
            )

        pipeline_path = self._ensure_release_file(run_id, "release/v1.0.0/pipeline.joblib")
        metadata_path = self._ensure_release_file(run_id, "release/v1.0.0/metadata.json")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        pipeline = _load_cached_pipeline(str(pipeline_path), pipeline_path.stat().st_mtime_ns)
        return run, metadata, pipeline

    def _resolve_input_schema(
        self,
        metadata: dict[str, Any],
        pipeline: Pipeline,
    ) -> list[InputFeatureSchema]:
        raw_schema = metadata.get("input_schema")
        if not isinstance(raw_schema, list) or not raw_schema:
            raw_schema = extract_input_schema(
                pipeline.named_steps.get("preprocess"),
                raw_columns=metadata.get("raw_feature_columns"),
            )
        return [InputFeatureSchema.model_validate(item) for item in raw_schema]

    def get_model_info(self, run_id: str) -> ServedModelInfo:
        # Return public model metadata and input form schema for the template page.
        run, metadata, pipeline = self._load_release_bundle(run_id)
        schema = self._resolve_input_schema(metadata, pipeline)
        test_metrics = metadata.get("test", {}).get("metrics") or {}

        return ServedModelInfo(
            run_id=run.run_id,
            title=run.title or "Deployed Model",
            version=str(metadata.get("release_version", "1.0.0")),
            task_type=metadata.get("task_type") or run.task_type,
            target=metadata.get("target") or run.target,
            algorithm=metadata.get("algorithm"),
            test_metrics={k: _to_json_scalar(v) for k, v in test_metrics.items()},
            input_schema=schema,
            predict_url=f"/serve/{run.run_id}/predict",
            released_at=run.updated_at,
        )

    def predict(self, run_id: str, request: PredictionRequest) -> PredictionResponse:
        # Run raw-input inference using the single packaged sklearn Pipeline.
        run, metadata, pipeline = self._load_release_bundle(run_id)
        schema = self._resolve_input_schema(metadata, pipeline)
        rows = [request.inputs] if request.inputs is not None else list(request.records or [])

        normalized_rows: list[dict[str, Any]] = []
        for idx, row in enumerate(rows):
            if not isinstance(row, dict):
                raise HTTPException(status_code=422, detail=f"Record #{idx + 1} must be a JSON object")
            normalized: dict[str, Any] = {}
            for feature in schema:
                raw_val = row.get(feature.name)
                if raw_val is None or (isinstance(raw_val, str) and raw_val.strip() == ""):
                    normalized[feature.name] = np.nan
                    continue
                if feature.type == "numeric":
                    try:
                        normalized[feature.name] = float(raw_val)
                    except (TypeError, ValueError) as error:
                        raise HTTPException(
                            status_code=422,
                            detail=f"Feature '{feature.name}' must be a valid number",
                        ) from error
                else:
                    normalized[feature.name] = str(raw_val)
            normalized_rows.append(normalized)

        frame = pd.DataFrame(normalized_rows, columns=[f.name for f in schema])
        try:
            raw_preds = pipeline.predict(frame)
        except Exception as error:
            raise HTTPException(
                status_code=422,
                detail=f"Prediction failed for the provided inputs: {error}",
            ) from error

        predictions = [_to_json_scalar(val) for val in np.asarray(raw_preds).tolist()]

        probabilities: list[dict[str, float]] | None = None
        if hasattr(pipeline, "predict_proba"):
            try:
                proba_matrix = pipeline.predict_proba(frame)
                classes = [str(_to_json_scalar(c)) for c in getattr(pipeline, "classes_", [])]
                if classes and len(classes) == proba_matrix.shape[1]:
                    probabilities = [
                        {cls: round(float(prob), 4) for cls, prob in zip(classes, probs)}
                        for probs in proba_matrix
                    ]
            except Exception:
                probabilities = None

        return PredictionResponse(
            target=metadata.get("target") or run.target,
            task_type=metadata.get("task_type") or run.task_type,
            prediction=predictions[0] if predictions else None,
            predictions=predictions,
            probabilities=probabilities,
        )
