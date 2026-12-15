# Parse LangGraph HITL interrupts and validate human resume commands.

import json
import math
from typing import Any

from fastapi import HTTPException
from langgraph.types import Command
from pydantic import ValidationError

from app.agents.agents_config import ALGORITHMS_BY_TASK, MLTypeProblem
from app.agents.data.schemas import PreparationPlan
from app.agents.training.schemas import TrainingPlan
from app.api.schemas import ApprovalRequest, PendingApproval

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
        target=args.get("target"),
        task_type=args.get("task_type"),
        proposed_plan=proposed_plan,
        analysis_summary=extract_analysis_summary(messages) if stage == "data" else None,
        allowed_decisions=list(allowed),
    )


def _validate_edited_plan(
    action_name: str,
    validated_plan: dict[str, Any],
    original_args: dict[str, Any],
    messages: list[Any] | None = None,
    task_type: str | None = None,
) -> None:
    # Check business rules on edited plans before resuming the LangGraph checkpoint.
    if action_name == "cleaning_partitions":
        target = original_args.get("target")
        summary = extract_analysis_summary(messages)
        known_columns = (
            set((summary.get("missing_counts") or {}).keys())
            if isinstance(summary, dict)
            else set()
        )
        seen_columns: set[str] = set()
        for rule in [*(validated_plan.get("imputation") or []), *(validated_plan.get("encoding") or [])]:
            col = str(rule.get("column", "")).strip()
            if not col:
                raise HTTPException(status_code=422, detail="Every cleaning rule must specify a column name.")
            if target and col == target:
                raise HTTPException(
                    status_code=422,
                    detail=f"Cannot transform target column '{target}'. Missing target rows are dropped automatically.",
                )
            if known_columns and col not in known_columns:
                allowed_features = ", ".join(sorted(c for c in known_columns if c != target))
                raise HTTPException(
                    status_code=422,
                    detail=f"Unknown column '{col}'. Available features: {allowed_features}.",
                )
            if col in seen_columns:
                raise HTTPException(
                    status_code=422,
                    detail=f"Column '{col}' appears more than once in the cleaning plan.",
                )
            seen_columns.add(col)

    elif action_name == "train_models":
        models = validated_plan.get("selectedModels") or []
        if not models:
            raise HTTPException(status_code=422, detail="Select at least one candidate model.")
        seen_ids: set[str] = set()
        allowed_algos = (
            {algo.value for algo in ALGORITHMS_BY_TASK[MLTypeProblem(task_type)]}
            if task_type in MLTypeProblem.allValues()
            else None
        )
        for model in models:
            model_id = str(model.get("model_id", "")).strip()
            algorithm = str(model.get("algorithm", "")).strip()
            if model_id in seen_ids:
                raise HTTPException(status_code=422, detail=f"Duplicate model_id '{model_id}'.")
            seen_ids.add(model_id)
            if allowed_algos is not None and algorithm not in allowed_algos:
                raise HTTPException(
                    status_code=422,
                    detail=f"Algorithm '{algorithm}' is not supported for {task_type}.",
                )


def _prepare_plan_for_validation(
    action_name: str,
    raw_plan: dict[str, Any] | None,
) -> dict[str, Any]:
    # Auto-assign internal model IDs when the client edits a training plan without IDs.
    if action_name != "train_models" or not isinstance(raw_plan, dict):
        return raw_plan or {}
    models = raw_plan.get("selectedModels")
    if not isinstance(models, list):
        return raw_plan

    used_ids: set[str] = set()
    normalized_models: list[Any] = []
    for idx, item in enumerate(models, start=1):
        if not isinstance(item, dict):
            normalized_models.append(item)
            continue
        model_copy = dict(item)
        raw_id = str(model_copy.get("model_id") or "").strip()
        if not raw_id:
            algo = str(model_copy.get("algorithm") or "model").strip() or "model"
            candidate_id = f"{algo}_{idx}"
            while candidate_id in used_ids:
                idx += 1
                candidate_id = f"{algo}_{idx}"
            model_copy["model_id"] = candidate_id
        used_ids.add(str(model_copy["model_id"]))
        normalized_models.append(model_copy)

    return {**raw_plan, "selectedModels": normalized_models}


def build_resume_command(
    interrupts: list[Any] | tuple[Any, ...],
    request: ApprovalRequest,
    *,
    messages: list[Any] | None = None,
    task_type: str | None = None,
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
            prepared_plan = _prepare_plan_for_validation(action_name, request.plan)
            validated_plan = schema_cls.model_validate(prepared_plan).model_dump(mode="json")
        except ValidationError as error:
            raise HTTPException(status_code=422, detail=error.errors()) from error

        _validate_edited_plan(
            action_name,
            validated_plan,
            original_args,
            messages=messages,
            task_type=task_type or original_args.get("task_type"),
        )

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
