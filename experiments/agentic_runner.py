# Runner that executes the real LangGraph multi-agent pipeline for benchmark comparison.
# It measures stage-by-stage latency, LLM call count, token consumption, HITL gates,
# and final held-out test metrics without altering production application code.

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import time
from typing import Any
from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

import app.config as app_config
from app.agents.agents_config import evaluation_config_for
from app.pipeline.graph import build_graph


class LLMTelemetryCallback(BaseCallbackHandler):
    # Lightweight callback handler that counts LLM invocations and token usage.

    def __init__(self) -> None:
        self.llm_calls = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.total_tokens = 0

    def on_llm_start(self, serialized: dict[str, Any], prompts: list[str], **kwargs: Any) -> None:
        self.llm_calls += 1

    def on_chat_model_start(
        self, serialized: dict[str, Any], messages: list[list[Any]], **kwargs: Any
    ) -> None:
        self.llm_calls += 1

    def on_llm_end(self, response: Any, **kwargs: Any) -> None:
        # Read token usage from LangChain llm_output or per-message usage_metadata.
        usage = (response.llm_output or {}).get("token_usage") if hasattr(response, "llm_output") else None
        if isinstance(usage, dict):
            self.prompt_tokens += int(usage.get("prompt_tokens", 0) or 0)
            self.completion_tokens += int(usage.get("completion_tokens", 0) or 0)
            self.total_tokens += int(usage.get("total_tokens", 0) or 0)
            return

        for generation_group in getattr(response, "generations", []) or []:
            for gen in generation_group:
                msg = getattr(gen, "message", None)
                meta = getattr(msg, "usage_metadata", None)
                if isinstance(meta, dict):
                    self.prompt_tokens += int(meta.get("input_tokens", 0) or 0)
                    self.completion_tokens += int(meta.get("output_tokens", 0) or 0)
                    self.total_tokens += int(meta.get("total_tokens", 0) or 0)


@dataclass
class AgenticRunMetrics:
    # Structured result returned by one execution of the multi-agent LangGraph pipeline.
    scenario_id: str
    dataset_name: str
    approach: str = "agentic"
    status: str = "STARTING"
    task_type: str | None = None
    target: str | None = None
    selected_algorithm: str | None = None
    primary_metric: str | None = None
    validation_score: float | None = None
    test_metrics: dict[str, float | None] = field(default_factory=dict)
    total_duration_sec: float = 0.0
    stage_durations_sec: dict[str, float] = field(default_factory=dict)
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    human_gates: int = 0
    clarification_requested: bool = False
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _extract_algorithm_from_qa(qa_manifest: dict[str, Any]) -> str | None:
    # Look up the winning algorithm name from the QA validation ranking.
    selected_id = qa_manifest.get("selected_model_id")
    for item in qa_manifest.get("validation_ranking") or []:
        if isinstance(item, dict) and item.get("model_id") == selected_id:
            return item.get("algorithm")
    return None


def _last_ai_text(messages: list[Any] | None) -> str | None:
    # Return the last non-empty AI message text if the agent stopped to ask a question.
    for msg in reversed(messages or []):
        if getattr(msg, "type", None) == "ai":
            content = getattr(msg, "content", None)
            if isinstance(content, str) and content.strip():
                return content.strip()
    return None


def run_agentic_pipeline(
    *,
    scenario_id: str,
    csv_path: Path,
    objective: str,
    output_root: Path,
) -> AgenticRunMetrics:
    # Run the full LangGraph multi-agent workflow, auto-approving each HITL gate to measure compute time.
    previous_output_dir = app_config.output_dir
    app_config.output_dir = output_root
    run_id = f"bench-{scenario_id}-{uuid4().hex[:8]}"
    telemetry = LLMTelemetryCallback()
    stage_durations: dict[str, float] = {}
    human_gates = 0
    total_started = time.perf_counter()

    try:
        graph = build_graph(checkpointer=InMemorySaver())
        config: dict[str, Any] = {
            "configurable": {"thread_id": run_id},
            "callbacks": [telemetry],
        }

        # Stage 1: Launch Data Agent until the first HITL pause (or NEEDS_INPUT clarification).
        t0 = time.perf_counter()
        result = graph.invoke(
            {
                "run_id": run_id,
                "dataset_ref": str(csv_path.resolve()),
                "dataset_name": csv_path.name,
                "objective": objective,
                "status": "STARTING",
            },
            config=config,
        )
        stage_durations["data_analysis"] = round(time.perf_counter() - t0, 4)

        # Resume through every HITL gate (Data -> Training -> Release) with automated approval.
        stage_labels = ["data_cleaning_to_training_plan", "training_and_qa", "release_packaging"]
        step_idx = 0
        while result.get("__interrupt__"):
            human_gates += 1
            label = stage_labels[step_idx] if step_idx < len(stage_labels) else f"gate_{step_idx}"
            step_idx += 1

            t_stage = time.perf_counter()
            result = graph.invoke(
                Command(resume={"decisions": [{"type": "approve"}]}),
                config=config,
            )
            stage_durations[label] = round(time.perf_counter() - t_stage, 4)

        total_duration = round(time.perf_counter() - total_started, 4)
        status = str(result.get("status", "UNKNOWN"))
        last_ai = _last_ai_text(result.get("messages"))
        clarification_requested = status == "STARTING" and bool(last_ai) and not result.get("release_error")
        if clarification_requested:
            status = "NEEDS_INPUT"

        # Load verified metrics from qa_results.json when QA completed.
        selected_algorithm: str | None = None
        primary_metric: str | None = None
        validation_score: float | None = None
        test_metrics: dict[str, float | None] = {}

        qa_ref = result.get("qa_results_ref")
        if qa_ref and Path(qa_ref).is_file():
            qa_data = json.loads(Path(qa_ref).read_text(encoding="utf-8"))
            selected_algorithm = _extract_algorithm_from_qa(qa_data)
            primary_metric = qa_data.get("selection_metric")
            raw_val_score = qa_data.get("selection_score")
            validation_score = round(float(raw_val_score), 4) if isinstance(raw_val_score, (int, float)) else None
            test_metrics = {
                k: round(float(v), 4) if isinstance(v, (int, float)) else None
                for k, v in (qa_data.get("test_metrics") or {}).items()
            }
        elif result.get("task_type"):
            try:
                primary_metric = evaluation_config_for(str(result["task_type"])).primary_metric.value
            except ValueError:
                primary_metric = None

        return AgenticRunMetrics(
            scenario_id=scenario_id,
            dataset_name=csv_path.name,
            status=status,
            task_type=str(result["task_type"]) if result.get("task_type") else None,
            target=result.get("target"),
            selected_algorithm=selected_algorithm,
            primary_metric=primary_metric,
            validation_score=validation_score,
            test_metrics=test_metrics,
            total_duration_sec=total_duration,
            stage_durations_sec=stage_durations,
            llm_calls=telemetry.llm_calls,
            prompt_tokens=telemetry.prompt_tokens,
            completion_tokens=telemetry.completion_tokens,
            total_tokens=telemetry.total_tokens,
            human_gates=human_gates,
            clarification_requested=clarification_requested,
            error=result.get("release_error"),
        )
    except Exception as exc:
        return AgenticRunMetrics(
            scenario_id=scenario_id,
            dataset_name=csv_path.name,
            status="FAILED",
            total_duration_sec=round(time.perf_counter() - total_started, 4),
            stage_durations_sec=stage_durations,
            llm_calls=telemetry.llm_calls,
            prompt_tokens=telemetry.prompt_tokens,
            completion_tokens=telemetry.completion_tokens,
            total_tokens=telemetry.total_tokens,
            human_gates=human_gates,
            error=f"{type(exc).__name__}: {exc}",
        )
    finally:
        app_config.output_dir = previous_output_dir

