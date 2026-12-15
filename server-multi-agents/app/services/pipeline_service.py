# Service to start runs, track history, handle approvals, and return output files.

from pathlib import Path
from typing import Any
from uuid import uuid4

from app.api.schemas import (
    ApprovalRequest,
    PipelineMessageRequest,
    PipelineRunRequest,
    PipelineRunResponse,
    PipelineRunSummary,
)
from app.config import run_output_dir
from app.db.models import PipelineRun, User
from app.repositories.pipeline_repository import PipelineRepository
from app.services.dataset_service import DatasetService
from app.services.hitl_service import (
    build_resume_command,
    collect_snapshot_messages,
)
from app.services.response_presenter import PipelineResponsePresenter
from app.services.storage_service import StorageService, get_storage_service
from fastapi import HTTPException
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from sqlalchemy.orm import Session

_pipeline_graph = None


def get_pipeline_graph():
    # Lazily compile and cache the checkpointed pipeline graph.
    global _pipeline_graph
    if _pipeline_graph is None:
        from app.pipeline.checkpoints import get_checkpointer
        from app.pipeline.graph import build_graph

        _pipeline_graph = build_graph(checkpointer=get_checkpointer())
    return _pipeline_graph


def run_config(run_id: str) -> dict[str, dict[str, str]]:
    return {"configurable": {"thread_id": run_id}}


def execute_pipeline(initial_state: dict[str, object]) -> dict[str, object]:
    # Start a new pipeline run using its run_id as the LangGraph thread_id.
    run_id = str(initial_state["run_id"])
    return get_pipeline_graph().invoke(initial_state, config=run_config(run_id))


def get_pipeline_snapshot(run_id: str):
    # Fetch the latest checkpointed state (including active subgraph interrupts).
    return get_pipeline_graph().get_state(run_config(run_id), subgraphs=True)


def resume_pipeline(run_id: str, command: Command) -> dict[str, object]:
    # Resume an interrupted pipeline run using the same thread_id.
    return get_pipeline_graph().invoke(command, config=run_config(run_id))


def _read_messages_if_interrupted(run_id: str, result: dict[str, Any]) -> list[Any] | None:
    messages = result.get("messages")
    if result.get("__interrupt__"):
        try:
            collected = collect_snapshot_messages(get_pipeline_snapshot(run_id))
            if collected:
                return collected
        except Exception:
            pass
    return messages


class PipelineService:
    def __init__(self, db: Session, storage: StorageService | None = None) -> None:
        self._runs = PipelineRepository(db)
        self._storage = storage or get_storage_service()
        self._datasets = DatasetService(db, storage=self._storage)
        self._presenter = PipelineResponsePresenter()

    def start_run(self, user: User, request: PipelineRunRequest) -> PipelineRunResponse:
        dataset_path, dataset_ref, dataset_id = self._datasets.resolve_for_run(
            user,
            dataset_id=request.dataset_id,
            dataset_ref=request.dataset_ref,
        )
        dataset_name = self._datasets.get_dataset_name(
            user, dataset_id=dataset_id, dataset_ref=dataset_ref
        )
        run_id = str(uuid4())
        title = (request.title or request.objective).strip()[:160]
        run = self._runs.create(
            run_id=run_id,
            user_id=user.id,
            dataset_id=dataset_id,
            title=title,
            dataset_ref=dataset_ref,
            objective=request.objective,
            status="STARTING",
        )

        result = execute_pipeline(
            {
                "run_id": run_id,
                "dataset_ref": str(dataset_path),
                "dataset_name": dataset_name,
                "objective": request.objective,
                "status": "STARTING",
            }
        )
        messages = _read_messages_if_interrupted(run_id, result)
        response = self._presenter.present(run, values=result, messages=messages)
        self._sync_run_record(run, result, response)
        self._storage.sync_run_directory(run_id, run_output_dir(run_id))
        return response

    def list_runs(self, user: User) -> list[PipelineRunSummary]:
        runs = self._runs.list_by_user(user.id)
        return [self._presenter.present_summary(run) for run in runs]

    def get_run(self, user: User, run_id: str) -> PipelineRunResponse:
        run = self._require_user_run(user, run_id)
        try:
            snapshot = get_pipeline_snapshot(run_id)
        except Exception:
            snapshot = None

        values = getattr(snapshot, "values", None)
        if snapshot and isinstance(values, dict) and values:
            return self._presenter.present(
                run,
                values=values,
                interrupts=getattr(snapshot, "interrupts", None),
                messages=collect_snapshot_messages(snapshot),
            )
        return self._presenter.present(run)

    def resume_run(
        self,
        user: User,
        run_id: str,
        request: ApprovalRequest,
    ) -> PipelineRunResponse:
        run = self._require_user_run(user, run_id)
        snapshot = get_pipeline_snapshot(run_id)
        interrupts = getattr(snapshot, "interrupts", None)
        if not interrupts:
            raise HTTPException(
                status_code=409,
                detail=f"Run {run_id} is not waiting for human approval",
            )

        command, stage, tool_name = build_resume_command(
            interrupts,
            request,
            messages=collect_snapshot_messages(snapshot),
            task_type=run.task_type,
        )
        self._runs.add_approval(
            run_id=run_id,
            user_id=user.id,
            stage=stage,
            tool=tool_name,
            decision=request.decision,
            payload=request.model_dump(exclude_none=True),
        )

        result = resume_pipeline(run_id, command)
        messages = _read_messages_if_interrupted(run_id, result)
        response = self._presenter.present(run, values=result, messages=messages)
        self._sync_run_record(run, result, response)
        self._storage.sync_run_directory(run_id, run_output_dir(run_id))
        return response

    def reply_to_run(
        self,
        user: User,
        run_id: str,
        request: PipelineMessageRequest,
    ) -> PipelineRunResponse:
        # Send a follow-up user message (and optional new CSV dataset) into the conversation.
        run = self._require_user_run(user, run_id)
        if run.status == "RELEASE_READY":
            raise HTTPException(
                status_code=409,
                detail="This pipeline is already released and closed.",
            )

        snapshot = get_pipeline_snapshot(run_id)
        interrupts = getattr(snapshot, "interrupts", None)
        if interrupts:
            # If the pipeline is paused for human approval, treat chat text as revision feedback.
            return self.resume_run(
                user,
                run_id,
                ApprovalRequest(decision="reject", feedback=request.message),
            )

        # Resolve either the newly attached dataset or the existing dataset for this run.
        if request.dataset_id:
            dataset_path, dataset_ref, dataset_id = self._datasets.resolve_for_run(
                user, dataset_id=request.dataset_id
            )
            dataset_name = self._datasets.get_dataset_name(
                user, dataset_id=dataset_id, dataset_ref=dataset_ref
            )
            self._runs.update_inputs(run, dataset_id=dataset_id, dataset_ref=dataset_ref)
            reply_text = (
                f"{request.message}\n\n"
                f"Updated dataset: {dataset_name}. "
                "Please call load_dataset again to inspect the new dataset."
            )
        else:
            dataset_path, _, _ = self._datasets.resolve_for_run(
                user, dataset_id=run.dataset_id, dataset_ref=run.dataset_ref
            )
            dataset_name = self._datasets.get_dataset_name(
                user, dataset_id=run.dataset_id, dataset_ref=run.dataset_ref
            )
            reply_text = request.message

        existing_messages = collect_snapshot_messages(snapshot)
        updated_messages = [*existing_messages, HumanMessage(content=reply_text)]
        updated_objective = f"{run.objective}\nUser clarification: {request.message}"
        self._runs.update_inputs(run, objective=updated_objective)

        result = execute_pipeline(
            {
                "run_id": run_id,
                "dataset_ref": str(dataset_path),
                "dataset_name": dataset_name,
                "objective": updated_objective,
                "status": "STARTING",
                "messages": updated_messages,
            }
        )
        messages = _read_messages_if_interrupted(run_id, result)
        response = self._presenter.present(run, values=result, messages=messages)
        self._sync_run_record(run, result, response)
        self._storage.sync_run_directory(run_id, run_output_dir(run_id))
        return response

    def delete_run(self, user: User, run_id: str) -> None:
        run = self._require_user_run(user, run_id)
        self._runs.delete(run)

    def get_artifact_path(self, user: User, run_id: str, artifact_name: str) -> Path:
        self._require_user_run(user, run_id)
        run_dir = run_output_dir(run_id).resolve()
        candidate = (run_dir / artifact_name).resolve()
        try:
            candidate.relative_to(run_dir)
        except ValueError as error:
            raise HTTPException(status_code=422, detail="Invalid artifact path") from error
        if not candidate.is_file() and self._storage.enabled:
            try:
                self._storage.download_file(f"runs/{run_id}/{artifact_name}", candidate)
            except Exception as error:
                raise HTTPException(
                    status_code=404, detail=f"Artifact not found: {artifact_name}"
                ) from error
        if not candidate.is_file():
            raise HTTPException(status_code=404, detail=f"Artifact not found: {artifact_name}")
        return candidate

    def _require_user_run(self, user: User, run_id: str) -> PipelineRun:
        run = self._runs.get_by_run_id_for_user(run_id, user.id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
        return run

    def _sync_run_record(
        self,
        run: PipelineRun,
        state: dict[str, Any],
        response: PipelineRunResponse,
    ) -> None:
        # Persist both public status fields and internal server artifact refs to PostgreSQL.
        self._runs.update(
            run,
            status=response.status,
            target=response.target,
            task_type=response.task_type,
            qa_results_ref=state.get("qa_results_ref", run.qa_results_ref),
            release_status=response.release_status,
            release_package_ref=state.get("release_package_ref", run.release_package_ref),
            release_metadata_ref=state.get("release_metadata_ref", run.release_metadata_ref),
            error=response.error,
        )
