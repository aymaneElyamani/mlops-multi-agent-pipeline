# Pipeline routes to start, list, view, resume, delete runs, and download files.

from fastapi import APIRouter, Depends, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.schemas import (
    ApprovalRequest,
    PipelineMessageRequest,
    PipelineRunRequest,
    PipelineRunResponse,
    PipelineRunSummary,
)
from app.db.models import User
from app.db.session import get_db
from app.services.pipeline_service import PipelineService

router = APIRouter(prefix="/pipeline/runs", tags=["pipeline"])


@router.post("", response_model=PipelineRunResponse, status_code=201)
def create_pipeline_run(
    request: PipelineRunRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PipelineRunResponse:
    return PipelineService(db).start_run(current_user, request)


@router.get("", response_model=list[PipelineRunSummary])
def list_pipeline_runs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PipelineRunSummary]:
    runs = PipelineService(db).list_runs(current_user)
    return [PipelineRunSummary.model_validate(run) for run in runs]


@router.get("/{run_id}", response_model=PipelineRunResponse)
def get_pipeline_run(
    run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PipelineRunResponse:
    return PipelineService(db).get_run(current_user, run_id)


@router.post("/{run_id}/resume", response_model=PipelineRunResponse)
def resume_pipeline_run(
    run_id: str,
    request: ApprovalRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PipelineRunResponse:
    return PipelineService(db).resume_run(current_user, run_id, request)


@router.post("/{run_id}/messages", response_model=PipelineRunResponse)
def reply_to_pipeline_run(
    run_id: str,
    request: PipelineMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PipelineRunResponse:
    return PipelineService(db).reply_to_run(current_user, run_id, request)


@router.delete("/{run_id}", status_code=204)
def delete_pipeline_run(
    run_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    PipelineService(db).delete_run(current_user, run_id)
    return Response(status_code=204)


@router.get("/{run_id}/artifacts/{artifact_name:path}")
def download_artifact(
    run_id: str,
    artifact_name: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    path = PipelineService(db).get_artifact_path(current_user, run_id, artifact_name)
    return FileResponse(path, filename=path.name)
