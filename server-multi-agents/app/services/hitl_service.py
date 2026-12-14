# Translate between LangGraph HITL interrupts, natural-language summaries, and REST payloads.

import json
import math
from typing import Any

from fastapi import HTTPException
from langgraph.types import Command
from pydantic import ValidationError

from app.agents.data.schemas import PreparationPlan
from app.agents.release.tools.package_model_tool import RELEASE_VERSION
from app.agents.training.schemas import TrainingPlan
from app.api.schemas import (
    ApprovalHistoryItem,
    ApprovalRequest,
    ArtifactDownload,
    ChatMessage,
    PendingApproval,
    PipelineRunResponse,
)
from app.db.models import PipelineRun

_APPROVAL_SPEC = {
    "cleaning_partitions": ("data", "plan", PreparationPlan),
    "train_models": ("training", "training_plan", TrainingPlan),
    "create_release_package": ("release", None, None),
}


def _sanitize_json_numbers(value: Any) -> Any:
    # Replace non-finite floats (NaN/Inf) with None for safe JSON serialization.
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: _sanitize_json_numbers(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize_json_numbers(item) for item in value]
    return value


def extract_analysis_summary(messages: list[Any] | None) -> dict[str, Any] | None:
    # Return the parsed analyze_dataset ToolMessage payload if present.
    if not messages:
        return None

    for message in reversed(messages):
        if getattr(message, "name", None) != "analyze_dataset":
            continue
        content = getattr(message, "content", None)
        if isinstance(content, dict):
            return _sanitize_json_numbers(content)
        if isinstance(content, str):
            try:
                parsed = json.loads(content)
            except json.JSONDecodeError:
                return None
            if isinstance(parsed, dict):
                return _sanitize_json_numbers(parsed)
    return None


def extract_last_assistant_text(messages: list[Any] | None) -> str | None:
    # Extract the latest plain-text AI message (e.g., clarification questions).
    if not messages:
        return None
    for message in reversed(messages):
        if getattr(message, "type", None) != "ai":
            continue
        content = getattr(message, "content", None)
        if isinstance(content, str) and content.strip():
            return content.strip()
    return None


def _clean_user_prompt(text: str, fallback_objective: str | None) -> str:
    # Hide internal prompt scaffolding ("Objective: ...\nDataset reference: ...") in chat bubbles.
    if text.startswith("Objective: ") and "\nDataset reference:" in text:
        return (fallback_objective or text.split("\nDataset reference:", 1)[0][11:]).strip()
    return text.strip()


def extract_chat_messages(
    messages: list[Any] | None,
    fallback_objective: str | None = None,
) -> list[ChatMessage]:
    # Build a clean user/assistant chat history without raw tool calls or system prompts.
    chat: list[ChatMessage] = []
    if not messages:
        return chat

    for message in messages:
        msg_type = getattr(message, "type", None)
        if msg_type not in {"human", "ai"}:
            continue
        content = getattr(message, "content", None)
        if not isinstance(content, str) or not content.strip():
            continue
        # Skip internal handoff prompts created automatically for Training/QA agents.
        if msg_type == "human" and content.startswith("Run ID: "):
            continue
        role = "user" if msg_type == "human" else "assistant"
        cleaned = (
            _clean_user_prompt(content, fallback_objective)
            if role == "user"
            else content.strip()
        )
        if cleaned and (not chat or chat[-1].role != role or chat[-1].content != cleaned):
            chat.append(ChatMessage(role=role, content=cleaned))
    return chat


def collect_snapshot_messages(snapshot: Any) -> list[Any]:
    # Collect messages across the parent graph and any nested subgraph tasks.
    if snapshot is None:
        return []
    collected: list[Any] = []
    values = getattr(snapshot, "values", None)
    if isinstance(values, dict) and values.get("messages"):
        collected.extend(values["messages"])
    for task in getattr(snapshot, "tasks", ()) or ():
        collected.extend(collect_snapshot_messages(getattr(task, "state", None)))
    return collected


def build_pending_approval(
    interrupts: list[Any] | tuple[Any, ...],
    messages: list[Any] | None = None,
) -> PendingApproval:
    # Translate a LangGraph HITL Interrupt into the REST approval payload.
    interrupt_value = getattr(interrupts[0], "value", interrupts[0])
    action_requests = interrupt_value.get("action_requests", [])
    review_configs = interrupt_value.get("review_configs", [])
    action = action_requests[0] if action_requests else {}
    tool_name = str(action.get("name", "cleaning_partitions"))
    args = action.get("args", {})
    allowed = review_configs[0].get("allowed_decisions", []) if review_configs else []

    stage, plan_arg_key, _ = _APPROVAL_SPEC.get(tool_name, ("unknown", None, None))
    proposed_plan = args.get(plan_arg_key, {}) if plan_arg_key else args

    return PendingApproval(
        stage=stage,
        tool=tool_name,
        target=args.get("target"),
        task_type=args.get("task_type"),
        proposed_plan=proposed_plan,
        analysis_summary=extract_analysis_summary(messages) if stage == "data" else None,
        allowed_decisions=list(allowed),
    )


def format_approval_message(pending: PendingApproval) -> str:
    # Build a clear, human-friendly summary of what needs approval at the current stage.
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
        parts.append("Click Continue to apply this plan, edit it, or reject with feedback.")
        return " ".join(parts)

    if pending.stage == "training":
        models = plan.get("selectedModels") or []
        model_list = (
            ", ".join(f"{m.get('model_id')} ({m.get('algorithm')})" for m in models)
            if models
            else "no models"
        )
        return (
            f"Data is ready. I propose training {len(models)} candidate model(s): {model_list}. "
            "Click Continue to start training, edit the candidates, or reject with feedback."
        )

    if pending.stage == "release":
        model_id = plan.get("selected_model_id", "selected model")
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
            f"QA evaluation passed. Best model: '{model_id}' "
            f"(validation {metric}={score_text}"
            f"{f'; test: {test_summary}' if test_summary else ''}). "
            "Click Continue to package and release this model, or Reject to cancel."
        )

    return f"Approval required before running '{pending.tool}'."


def format_completion_message(
    status: str,
    run: PipelineRun,
    state: dict[str, Any],
    messages: list[Any] | None,
    error: str | None,
) -> str:
    # Build a natural-language summary for completed, paused-for-clarification, or failed runs.
    if status == "RELEASE_READY":
        model_id = state.get("selected_model_id") or "your selected model"
        target = state.get("target") or run.target or "the target"
        task_type = state.get("task_type") or run.task_type or "supervised ML"
        return (
            f"Your {task_type} pipeline for '{target}' is complete. "
            f"Model '{model_id}' has been packaged with its preprocessing into a single "
            f"ready-to-use pipeline (v{RELEASE_VERSION}). You can now download the artifacts below."
        )

    last_ai = extract_last_assistant_text(messages)
    if last_ai and status not in {"FAILED"}:
        return last_ai
    if error:
        return error
    return f"Pipeline finished with status {status}."


def build_release_artifacts(run_id: str, status: str) -> list[ArtifactDownload]:
    # Expose downloadable links for the final pipeline package and QA report once released.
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


def build_resume_command(
    interrupts: list[Any] | tuple[Any, ...],
    request: ApprovalRequest,
) -> tuple[Command, str, str]:
    # Validate an ApprovalRequest and return (Command(resume=...), stage, tool_name).
    interrupt_value = getattr(interrupts[0], "value", interrupts[0])
    action_requests = interrupt_value.get("action_requests", [])
    review_configs = interrupt_value.get("review_configs", [])
    action = action_requests[0] if action_requests else {}
    action_name = str(action.get("name", "cleaning_partitions"))
    original_args = dict(action.get("args", {}))
    allowed = review_configs[0].get("allowed_decisions", []) if review_configs else []
    stage, plan_arg_key, schema_cls = _APPROVAL_SPEC.get(action_name, ("unknown", None, None))

    if allowed and request.decision not in allowed:
        raise HTTPException(
            status_code=422,
            detail=f"Decision '{request.decision}' is not allowed for {action_name}",
        )

    if request.decision == "approve":
        decision_payload: dict[str, Any] = {"type": "approve"}
    elif request.decision == "edit":
        if not plan_arg_key or schema_cls is None:
            raise HTTPException(status_code=422, detail=f"Editing is not supported for {action_name}")
        try:
            validated_plan = schema_cls.model_validate(request.plan).model_dump(mode="json")
        except ValidationError as error:
            raise HTTPException(status_code=422, detail=error.errors()) from error

        decision_payload = {
            "type": "edit",
            "edited_action": {
                "name": action_name,
                "args": {**original_args, plan_arg_key: validated_plan},
            },
        }
    else:
        decision_payload = {
            "type": "reject",
            "message": request.feedback or "Rejected by human reviewer",
        }

    return Command(resume={"decisions": [decision_payload]}), stage, action_name


def to_pipeline_response(
    run: PipelineRun,
    *,
    values: dict[str, Any] | None = None,
    interrupts: list[Any] | tuple[Any, ...] | None = None,
    messages: list[Any] | None = None,
) -> PipelineRunResponse:
    # Combine persisted PipelineRun metadata with live LangGraph state.
    state = values or {}
    all_messages = messages if messages is not None else state.get("messages")
    active_interrupts = interrupts or state.get("__interrupt__")
    approvals = [
        ApprovalHistoryItem(
            id=item.id,
            stage=item.stage,
            tool=item.tool,
            decision=item.decision,
            created_at=item.created_at,
        )
        for item in run.approvals
    ]

    chat_messages = extract_chat_messages(all_messages, fallback_objective=run.objective)

    if active_interrupts:
        pending = build_pending_approval(active_interrupts, all_messages)
        approval_text = format_approval_message(pending)
        if not chat_messages or chat_messages[-1].content != approval_text:
            chat_messages.append(ChatMessage(role="assistant", content=approval_text))
        return PipelineRunResponse(
            run_id=run.run_id,
            title=run.title,
            dataset_ref=run.dataset_ref,
            objective=run.objective,
            status="WAITING_APPROVAL",
            assistant_message=approval_text,
            messages=chat_messages,
            target=pending.target or state.get("target") or run.target,
            task_type=pending.task_type or state.get("task_type") or run.task_type,
            pending_approval=pending,
            approvals=approvals,
            created_at=run.created_at,
            updated_at=run.updated_at,
        )

    status = str(state.get("status", run.status))
    release_status = state.get("release_status", run.release_status)
    error = state.get("release_error", run.error)
    last_ai = extract_last_assistant_text(all_messages)

    # If the agent stopped cleanly during STARTING with an AI reply, it needs user clarification.
    if status == "STARTING" and last_ai and not error:
        status = "NEEDS_INPUT"

    if status not in {"RELEASE_READY", "WAITING_APPROVAL", "NEEDS_INPUT"} and not error:
        error = last_ai or f"Pipeline ended before release completed (status: {status})"

    completion_text = format_completion_message(status, run, state, all_messages, error)
    if completion_text and (not chat_messages or chat_messages[-1].content != completion_text):
        chat_messages.append(ChatMessage(role="assistant", content=completion_text))

    return PipelineRunResponse(
        run_id=run.run_id,
        title=run.title,
        dataset_ref=run.dataset_ref,
        objective=run.objective,
        status=status,
        assistant_message=completion_text,
        messages=chat_messages,
        target=state.get("target", run.target),
        task_type=state.get("task_type", run.task_type),
        approvals=approvals,
        artifacts=build_release_artifacts(run.run_id, status),
        qa_results_ref=state.get("qa_results_ref", run.qa_results_ref),
        release_status=release_status,
        release_package_ref=state.get("release_package_ref", run.release_package_ref),
        release_metadata_ref=state.get("release_metadata_ref", run.release_metadata_ref),
        error=error,
        created_at=run.created_at,
        updated_at=run.updated_at,
    )
