"""HTTP API for starting supervised ML pipeline runs."""

from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

BACKEND_DIR = Path(__file__).resolve().parents[2]
INPUTS_DIR = BACKEND_DIR / "inputs"

app = FastAPI(title="MLOps Multi-Agent Pipeline API", version="1.0.0")


@app.get("/health", include_in_schema=False)
def health_check() -> dict[str, str]:
    return {"status": "ok"}


class PipelineRunRequest(BaseModel):
    dataset_ref: str = Field(min_length=1)
    objective: str = Field(min_length=1)

    @field_validator("dataset_ref", "objective")
    @classmethod
    def reject_blank_values(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value must not be blank")
        return value


class PipelineRunResponse(BaseModel):
    run_id: str
    status: str
    target: str | None = None
    task_type: str | None = None
    qa_results_ref: str | None = None
    release_status: str | None = None
    release_package_ref: str | None = None
    release_metadata_ref: str | None = None
    error: str | None = None


def _resolve_dataset(dataset_ref: str) -> Path:
    """Resolve a CSV reference while restricting reads to the inputs directory."""
    requested = Path(dataset_ref)
    if requested.is_absolute():
        raise HTTPException(status_code=422, detail="dataset_ref must be relative to inputs/")

    candidate = (BACKEND_DIR / requested).resolve()
    inputs_root = INPUTS_DIR.resolve()
    try:
        candidate.relative_to(inputs_root)
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail="dataset_ref must point to a CSV inside inputs/",
        ) from error

    if candidate.suffix.lower() != ".csv":
        raise HTTPException(status_code=422, detail="Only CSV datasets are supported")
    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="Dataset was not found inside inputs/")
    return candidate


def _execute_pipeline(initial_state: dict[str, object]) -> dict[str, object]:
    """Import the graph only when a run is requested."""
    from app.pipeline.graph import build_graph

    return build_graph().invoke(initial_state)


@app.post("/pipeline/runs", response_model=PipelineRunResponse, status_code=201)
def create_pipeline_run(request: PipelineRunRequest) -> PipelineRunResponse:
    dataset_path = _resolve_dataset(request.dataset_ref)
    run_id = str(uuid4())
    result = _execute_pipeline(
        {
            "run_id": run_id,
            "dataset_ref": str(dataset_path),
            "objective": request.objective,
            "status": "STARTING",
        }
    )

    status = str(result.get("status", "FAILED"))
    release_status = result.get("release_status")
    error = result.get("release_error")
    if status != "RELEASE_READY" and not error:
        error = f"Pipeline ended before release completed (status: {status})"

    return PipelineRunResponse(
        run_id=run_id,
        status=status,
        target=result.get("target"),
        task_type=result.get("task_type"),
        qa_results_ref=result.get("qa_results_ref"),
        release_status=release_status,
        release_package_ref=result.get("release_package_ref"),
        release_metadata_ref=result.get("release_metadata_ref"),
        error=error,
    )
