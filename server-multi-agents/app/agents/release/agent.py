"""Release Agent for packaging and verifying the QA-selected model."""

from app.pipeline.state import PipelineState

from .tools import create_release_package


def run_release_agent(state: PipelineState) -> dict[str, object]:
    """Package the fixed QA selection and return the release handoff."""
    if state.get("status") != "QA_PASSED":
        return {
            "status": "FAILED",
            "release_status": "FAILED",
            "release_error": "Release requires a successful QA evaluation",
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
