# Database queries for pipeline runs and approval history.

import json
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.models import PipelineRun, RunApproval


class PipelineRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def create(
        self,
        *,
        run_id: str,
        user_id: int,
        title: str,
        dataset_ref: str,
        objective: str,
        dataset_id: str | None = None,
        status: str = "STARTING",
    ) -> PipelineRun:
        run = PipelineRun(
            run_id=run_id,
            user_id=user_id,
            dataset_id=dataset_id,
            title=title,
            dataset_ref=dataset_ref,
            objective=objective,
            status=status,
        )
        self._db.add(run)
        self._db.commit()
        self._db.refresh(run)
        return run

    def get_by_run_id_for_user(self, run_id: str, user_id: int) -> PipelineRun | None:
        return self._db.scalar(
            select(PipelineRun).where(
                PipelineRun.run_id == run_id,
                PipelineRun.user_id == user_id,
            )
        )

    def get_released_by_run_id(self, run_id: str) -> PipelineRun | None:
        # Return a pipeline run only when it has been released and verified.
        return self._db.scalar(
            select(PipelineRun).where(
                PipelineRun.run_id == run_id,
                PipelineRun.status == "RELEASE_READY",
            )
        )

    def list_by_user(self, user_id: int) -> list[PipelineRun]:
        return list(
            self._db.scalars(
                select(PipelineRun)
                .where(PipelineRun.user_id == user_id)
                .order_by(desc(PipelineRun.created_at))
            )
        )

    def update(
        self,
        run: PipelineRun,
        *,
        status: str,
        target: str | None = None,
        task_type: str | None = None,
        qa_results_ref: str | None = None,
        release_status: str | None = None,
        release_package_ref: str | None = None,
        release_metadata_ref: str | None = None,
        error: str | None = None,
    ) -> PipelineRun:
        run.status = status
        if target is not None:
            run.target = target
        if task_type is not None:
            run.task_type = task_type
        if qa_results_ref is not None:
            run.qa_results_ref = qa_results_ref
        if release_status is not None:
            run.release_status = release_status
        if release_package_ref is not None:
            run.release_package_ref = release_package_ref
        if release_metadata_ref is not None:
            run.release_metadata_ref = release_metadata_ref
        run.error = error
        self._db.commit()
        self._db.refresh(run)
        return run

    def update_inputs(
        self,
        run: PipelineRun,
        *,
        objective: str | None = None,
        dataset_id: str | None = None,
        dataset_ref: str | None = None,
    ) -> PipelineRun:
        # Update objective or attached dataset when the user clarifies in chat.
        if objective is not None:
            run.objective = objective
        if dataset_id is not None:
            run.dataset_id = dataset_id
        if dataset_ref is not None:
            run.dataset_ref = dataset_ref
        run.error = None
        self._db.commit()
        self._db.refresh(run)
        return run

    def add_approval(
        self,
        *,
        run_id: str,
        user_id: int,
        stage: str,
        tool: str,
        decision: str,
        payload: dict[str, Any] | None = None,
    ) -> RunApproval:
        approval = RunApproval(
            run_id=run_id,
            user_id=user_id,
            stage=stage,
            tool=tool,
            decision=decision,
            payload_json=json.dumps(payload) if payload is not None else None,
        )
        self._db.add(approval)
        self._db.commit()
        self._db.refresh(approval)
        return approval

    def delete(self, run: PipelineRun) -> None:
        self._db.delete(run)
        self._db.commit()
