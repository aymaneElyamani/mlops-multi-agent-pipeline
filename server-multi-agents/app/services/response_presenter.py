# Presenter that converts internal LangGraph pipeline state into safe, controlled REST responses.

from pathlib import Path
from typing import Any

from app.agents.release.tools.package_model_tool import RELEASE_VERSION
from app.api.schemas import (
    ApprovalHistoryItem,
    ArtifactDownload,
    ChatMessage,
    PendingApproval,
    PipelineRunResponse,
    PipelineRunSummary,
)
from app.db.models import PipelineRun
from app.services.hitl_service import build_pending_approval

ALGORITHM_LABELS: dict[str, str] = {
    "linear_regression": "Linear Regression",
    "decision_tree_regressor": "Decision Tree Regressor",
    "random_forest_regressor": "Random Forest Regressor",
    "logistic_regression": "Logistic Regression",
    "random_forest_classifier": "Random Forest Classifier",
}

ALLOWED_ANALYSIS_KEYS = frozenset({"row_count", "missing_counts", "numeric_statistics"})


def format_algorithm_label(algorithm: str | None) -> str:
    # Turn an internal algorithm key into a readable name for users.
    if not algorithm:
        return "selected model"
    return ALGORITHM_LABELS.get(algorithm, algorithm.replace("_", " ").title())


class PipelineResponsePresenter:
    # Internal state keys that stay server-side and are never exposed in public responses.
    INTERNAL_STATE_KEYS = frozenset(
        {
            "dataset_ref",
            "partitions_ref",
            "cleaned_partitions_ref",
            "training_results_ref",
            "evaluation_results_ref",
            "qa_results_ref",
            "selected_model_id",
            "selected_model_ref",
            "release_package_ref",
            "release_metadata_ref",
            "preprocessing_refs",
        }
    )

    def present_summary(self, run: PipelineRun) -> PipelineRunSummary:
        # Project a database PipelineRun row onto the public list summary DTO.
        return PipelineRunSummary(
            run_id=run.run_id,
            title=run.title,
            dataset_name=self._resolve_dataset_name(run),
            objective=run.objective,
            status=run.status,
            target=run.target,
            task_type=run.task_type,
            created_at=run.created_at,
            updated_at=run.updated_at,
        )

    def present(
        self,
        run: PipelineRun,
        *,
        values: dict[str, Any] | None = None,
        interrupts: list[Any] | tuple[Any, ...] | None = None,
        messages: list[Any] | None = None,
    ) -> PipelineRunResponse:
        # Project internal DB + LangGraph state onto the public PipelineRunResponse DTO.
        state = values or {}
        raw_messages = messages if messages is not None else state.get("messages")
        active_interrupts = interrupts or state.get("__interrupt__")
        approvals = self._format_approvals(run)
        has_qa_report = bool(state.get("qa_results_ref") or run.qa_results_ref)
        dataset_name = self._resolve_dataset_name(run, state)

        if active_interrupts:
            raw_pending = build_pending_approval(active_interrupts, raw_messages)
            pending = self._project_pending_approval(raw_pending, state)
            assistant_text = self._format_approval_message(pending)
            chat = self._build_chat_messages(
                raw_messages,
                fallback_objective=run.objective,
                include_ai_clarification=False,
                closing_assistant_message=assistant_text,
            )
            return PipelineRunResponse(
                run_id=run.run_id,
                title=run.title,
                dataset_name=dataset_name,
                objective=run.objective,
                status="WAITING_APPROVAL",
                assistant_message=assistant_text,
                messages=chat,
                target=pending.target or state.get("target") or run.target,
                task_type=pending.task_type or state.get("task_type") or run.task_type,
                pending_approval=pending,
                approvals=approvals,
                has_qa_report=has_qa_report,
                created_at=run.created_at,
                updated_at=run.updated_at,
            )

        status = str(state.get("status", run.status))
        release_status = state.get("release_status", run.release_status)
        error = state.get("release_error", run.error)
        last_ai = self._extract_last_ai_text(raw_messages)

        # When Data finishes early with an AI reply and no error, it is asking for clarification.
        if status == "STARTING" and last_ai and not error:
            status = "NEEDS_INPUT"

        if status not in {"RELEASE_READY", "WAITING_APPROVAL", "NEEDS_INPUT"} and not error:
            error = last_ai or f"Pipeline ended before release completed (status: {status})"

        assistant_text = self._format_terminal_or_clarification_message(
            status=status,
            run=run,
            state=state,
            last_ai=last_ai,
            error=error,
        )
        chat = self._build_chat_messages(
            raw_messages,
            fallback_objective=run.objective,
            include_ai_clarification=(status == "NEEDS_INPUT"),
            closing_assistant_message=assistant_text,
        )

        return PipelineRunResponse(
            run_id=run.run_id,
            title=run.title,
            dataset_name=dataset_name,
            objective=run.objective,
            status=status,
            assistant_message=assistant_text,
            messages=chat,
            target=state.get("target", run.target),
            task_type=state.get("task_type", run.task_type),
            approvals=approvals,
            artifacts=self._build_release_artifacts(run.run_id, status),
            has_qa_report=has_qa_report,
            release_status=release_status,
            error=error,
            created_at=run.created_at,
            updated_at=run.updated_at,
        )

    def _resolve_dataset_name(
        self,
        run: PipelineRun,
        state: dict[str, Any] | None = None,
    ) -> str:
        # Return the clean original CSV filename without storage paths or internal prefixes.
        if state and isinstance(state.get("dataset_name"), str) and state["dataset_name"].strip():
            return state["dataset_name"].strip()
        if run.dataset is not None and run.dataset.filename:
            return run.dataset.filename
        if run.dataset_ref:
            return Path(run.dataset_ref).name
        return "dataset.csv"

    def _resolve_selected_algorithm(
        self,
        state: dict[str, Any],
        proposed_plan: dict[str, Any] | None = None,
    ) -> str | None:
        # Find the winning algorithm name from the plan or QA validation ranking.
        if proposed_plan and isinstance(proposed_plan.get("algorithm"), str):
            return proposed_plan["algorithm"]
        selected_id = state.get("selected_model_id")
        for candidate in state.get("validation_ranking") or []:
            if isinstance(candidate, dict) and candidate.get("model_id") == selected_id:
                algorithm = candidate.get("algorithm")
                if isinstance(algorithm, str) and algorithm:
                    return algorithm
        return None

    def _project_pending_approval(
        self,
        pending: PendingApproval,
        state: dict[str, Any],
    ) -> PendingApproval:
        # Remove internal IDs and file references from the approval payload before sending to clients.
        raw_plan = pending.proposed_plan or {}
        clean_plan: dict[str, Any]

        if pending.stage == "data":
            clean_plan = {
                "imputation": raw_plan.get("imputation") or [],
                "encoding": raw_plan.get("encoding") or [],
            }
        elif pending.stage == "training":
            clean_plan = {
                "selectedModels": [
                    {
                        "algorithm": item.get("algorithm"),
                        "hyperparameters": item.get("hyperparameters") or {},
                    }
                    for item in (raw_plan.get("selectedModels") or [])
                    if isinstance(item, dict)
                ]
            }
        elif pending.stage == "release":
            clean_plan = {
                "algorithm": self._resolve_selected_algorithm(state, raw_plan),
                "selection_metric": raw_plan.get("selection_metric"),
                "selection_score": raw_plan.get("selection_score"),
                "test_metrics": raw_plan.get("test_metrics") or {},
            }
        else:
            clean_plan = {
                key: value
                for key, value in raw_plan.items()
                if key not in self.INTERNAL_STATE_KEYS
            }

        clean_summary = (
            {
                key: value
                for key, value in pending.analysis_summary.items()
                if key in ALLOWED_ANALYSIS_KEYS
            }
            if isinstance(pending.analysis_summary, dict)
            else None
        )

        return PendingApproval(
            stage=pending.stage,
            target=pending.target,
            task_type=pending.task_type,
            proposed_plan=clean_plan,
            analysis_summary=clean_summary,
            allowed_decisions=pending.allowed_decisions,
        )

    def _format_approvals(self, run: PipelineRun) -> list[ApprovalHistoryItem]:
        return [
            ApprovalHistoryItem(
                stage=item.stage,
                decision=item.decision,
                created_at=item.created_at,
            )
            for item in run.approvals
        ]

    def _extract_last_ai_text(self, messages: list[Any] | None) -> str | None:
        if not messages:
            return None
        for message in reversed(messages):
            if getattr(message, "type", None) != "ai":
                continue
            content = getattr(message, "content", None)
            if isinstance(content, str) and content.strip():
                return content.strip()
        return None

    def _is_internal_handoff_prompt(self, content: str) -> bool:
        # Filter out synthetic prompts generated between subagents.
        return content.startswith("Run ID: ") or (
            content.startswith("Objective: ")
            and "\nTarget: " in content
            and "\nTask type: " in content
        )

    def _extract_user_message_text(self, content: str, fallback_objective: str | None) -> str:
        # Show the user's own text without internal prompt headers.
        if content.startswith("Objective: ") and (
            "\nDataset file:" in content or "\nDataset reference:" in content
        ):
            return (fallback_objective or content.split("\nDataset ", 1)[0][11:]).strip()
        if "\n\nUpdated dataset:" in content:
            return content.split("\n\nUpdated dataset:", 1)[0].strip()
        return content.strip()

    def _build_chat_messages(
        self,
        raw_messages: list[Any] | None,
        *,
        fallback_objective: str | None,
        include_ai_clarification: bool,
        closing_assistant_message: str | None,
    ) -> list[ChatMessage]:
        # Build a clean chat transcript: keep user turns and controlled assistant replies only.
        chat: list[ChatMessage] = []
        for message in raw_messages or []:
            msg_type = getattr(message, "type", None)
            content = getattr(message, "content", None)
            if not isinstance(content, str) or not content.strip():
                continue

            if msg_type == "human":
                if self._is_internal_handoff_prompt(content):
                    continue
                cleaned = self._extract_user_message_text(content, fallback_objective)
                if cleaned and (not chat or chat[-1].role != "user" or chat[-1].content != cleaned):
                    chat.append(ChatMessage(role="user", content=cleaned))
            elif msg_type == "ai" and include_ai_clarification:
                # Only include free-form LLM replies when the agent is asking for user input.
                cleaned = content.strip()
                if cleaned and (not chat or chat[-1].role != "assistant" or chat[-1].content != cleaned):
                    chat.append(ChatMessage(role="assistant", content=cleaned))

        if not chat and fallback_objective:
            chat.append(ChatMessage(role="user", content=fallback_objective))

        if closing_assistant_message and (
            not chat
            or chat[-1].role != "assistant"
            or chat[-1].content != closing_assistant_message
        ):
            chat.append(ChatMessage(role="assistant", content=closing_assistant_message))

        return chat

    def _format_approval_message(self, pending: PendingApproval) -> str:
        # Controlled natural-language message for each human-in-the-loop approval gate.
        plan = pending.proposed_plan or {}

        if pending.stage == "data":
            parts = [
                f"I analyzed your dataset for a {pending.task_type or 'supervised'} task "
                f"predicting '{pending.target or 'target'}'."
            ]
            if pending.analysis_summary:
                rows = pending.analysis_summary.get("row_count")
                missing = {
                    col: count
                    for col, count in (pending.analysis_summary.get("missing_counts") or {}).items()
                    if count
                }
                if rows is not None:
                    parts.append(f"Found {rows} rows.")
                if missing:
                    missing_text = ", ".join(f"{col} ({count})" for col, count in missing.items())
                    parts.append(f"Missing values detected in: {missing_text}.")
            imputations = plan.get("imputation") or []
            encodings = plan.get("encoding") or []
            imp_text = (
                ", ".join(f"{r['column']} ({r['method']})" for r in imputations)
                if imputations
                else "none"
            )
            enc_text = (
                ", ".join(f"{r['column']} ({r['method']})" for r in encodings)
                if encodings
                else "none"
            )
            parts.append(f"Proposed preparation plan — Imputation: {imp_text}; Encoding: {enc_text}.")
            parts.append("Approve to apply this plan, edit the rules, or request a revision.")
            return " ".join(parts)

        if pending.stage == "training":
            models = plan.get("selectedModels") or []
            model_list = (
                ", ".join(format_algorithm_label(m.get("algorithm")) for m in models)
                if models
                else "no models"
            )
            return (
                f"Data preparation is complete. I propose training {len(models)} candidate "
                f"model(s): {model_list}. Approve to start training, edit the candidates, "
                "or request a revision."
            )

        if pending.stage == "release":
            model_label = format_algorithm_label(plan.get("algorithm"))
            metric = plan.get("selection_metric", "metric")
            score = plan.get("selection_score")
            test_metrics = plan.get("test_metrics") or {}
            test_summary = ", ".join(
                f"{k}={round(v, 4) if isinstance(v, float) else v}"
                for k, v in test_metrics.items()
                if v is not None
            )
            score_text = f"{round(score, 4)}" if isinstance(score, float) else str(score)
            return (
                f"QA evaluation passed. Selected model: {model_label} "
                f"(validation {metric}={score_text}"
                f"{f'; test: {test_summary}' if test_summary else ''}). "
                "Approve to package and release this model, or reject to stop."
            )

        return f"Approval required before continuing stage '{pending.stage}'."

    def _format_terminal_or_clarification_message(
        self,
        *,
        status: str,
        run: PipelineRun,
        state: dict[str, Any],
        last_ai: str | None,
        error: str | None,
    ) -> str:
        if status == "RELEASE_READY":
            algorithm = self._resolve_selected_algorithm(state)
            model_phrase = (
                f"The selected {format_algorithm_label(algorithm)} model"
                if algorithm
                else "The selected model"
            )
            target = state.get("target") or run.target or "the target"
            task_type = state.get("task_type") or run.task_type or "supervised ML"
            return (
                f"Your {task_type} pipeline for '{target}' is complete. "
                f"{model_phrase} has been packaged with its preprocessing into a single "
                f"ready-to-use pipeline (v{RELEASE_VERSION}). You can test it live or download "
                "the artifacts below."
            )
        if status == "NEEDS_INPUT" and last_ai:
            return last_ai
        if error:
            return error
        return f"Pipeline finished with status {status}."

    def _build_release_artifacts(self, run_id: str, status: str) -> list[ArtifactDownload]:
        if status != "RELEASE_READY":
            return []
        base = f"/pipeline/runs/{run_id}/artifacts"
        return [
            ArtifactDownload(
                name="pipeline.joblib",
                label="Final ML Pipeline (preprocessing + model)",
                download_url=f"{base}/release/v{RELEASE_VERSION}/pipeline.joblib",
            ),
            ArtifactDownload(
                name="metadata.json",
                label="Release Metadata & Metrics",
                download_url=f"{base}/release/v{RELEASE_VERSION}/metadata.json",
            ),
            ArtifactDownload(
                name="qa_results.json",
                label="QA Evaluation Report",
                download_url=f"{base}/qa_results.json",
            ),
        ]
