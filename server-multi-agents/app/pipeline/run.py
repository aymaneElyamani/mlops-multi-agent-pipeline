"""Run the ML pipeline from the command line."""

import json
from uuid import uuid4

from app.pipeline.graph import build_graph
from app.pipeline.state import PipelineState


def main() -> int:
    """Run the pipeline and print its final state."""
    initial_state: PipelineState = {
        "run_id": str(uuid4()),
        "dataset_ref": "inputs/houses.csv",
        "objective": "Predict the price of a house based on its features.",
        "status": "STARTING",
    }

    result = build_graph().invoke(initial_state)

    printable_result = {
        **result,
        "messages": [
            message.model_dump(mode="json")
            for message in result.get("messages", [])
        ],
    }

    print(json.dumps(printable_result, indent=2))

    return 0 if result["status"] == "TRAINING_DATA_READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())