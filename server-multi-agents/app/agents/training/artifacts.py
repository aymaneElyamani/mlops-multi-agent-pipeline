"""Validate references before reading artifacts from a pipeline run."""

import json
from pathlib import Path

from app.config import run_output_dir


def require_run_file(reference: str, run_id: str) -> Path:
    run_directory = run_output_dir(run_id).resolve()
    path = Path(reference).resolve()
    if not path.is_relative_to(run_directory) or not path.is_file():
        raise ValueError(f"Artifact does not belong to run {run_id}: {reference}")
    return path


def load_run_manifest(reference: str, run_id: str) -> dict:
    path = require_run_file(reference, run_id)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    return manifest
