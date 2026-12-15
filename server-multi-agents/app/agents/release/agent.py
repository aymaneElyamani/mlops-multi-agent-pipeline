# Release agent that packages and checks the model selected by QA.

from langgraph.types import interrupt

from app.pipeline.state import PipelineState

from .tools import create_release_package


def _selected_algorithm(state: PipelineState) -> str | None:
    # Look up the winning model algorithm from the QA validation ranking.
    selected_id = state.get("selected_model_id")
    for candidate in state.get("validation_ranking") or []:
        if isinstance(candidate, dict) and candidate.get("model_id") == selected_id:
            algorithm = candidate.get("algorithm")
            if isinstance(algorithm, str) and algorithm:
                return algorithm
    return None


def run_release_agent(state: PipelineState) -> dict[str, object]:
    # Require human approval after QA passes, then package the fixed selection.
    if state.get("status") != "QA_PASSED":
        return {
            "status": "FAILED",
            "release_status": "FAILED",
            "release_error": "Release requires a successful QA evaluation",
        }

    algorithm = _selected_algorithm(state)
    resume_payload = interrupt(
        {
            "action_requests": [
                {
                    "name": "create_release_package",
                    "args": {
                        "algorithm": algorithm,
                        "selection_metric": state.get("selection_metric"),
                        "selection_score": state.get("selection_score"),
                        "test_metrics": state.get("test_metrics"),
                    },
                    "description": (
                        "Human approval required before creating the release package "
                        f"for the selected {algorithm or 'ML'} model."
                    ),
                }
            ],
            "review_configs": [
                {
                    "action_name": "create_release_package",
                    "allowed_decisions": ["approve", "reject"],
                }
            ],
        }
    )

    decisions = (
        resume_payload.get("decisions", [])
        if isinstance(resume_payload, dict)
        else []
    )
    decision = decisions[0] if decisions else {}
    if decision.get("type") != "approve":
        return {
            "status": "FAILED",
            "release_status": "REJECTED",
            "release_error": decision.get("message")
            or "Release rejected by human reviewer",
        }

    try:
        return create_release_package(state)
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        ImportError,
        EOFError,
    ) as error:
        return {
            "status": "FAILED",
            "release_status": "FAILED",
            "release_error": f"{type(error).__name__}: {error}",
        }
