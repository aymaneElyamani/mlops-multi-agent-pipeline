from langgraph.graph import END, START, StateGraph

from app.agents.data.agent import run_data_agent
from app.agents.training.agent import run_training_agent
from app.pipeline.state import PipelineState


def build_graph():
    """Prepare data, then pass the successful handoff to Training."""
    workflow = StateGraph(PipelineState)

    workflow.add_node("data", run_data_agent)
    workflow.add_node("training", run_training_agent)

    workflow.add_edge(START, "data")

    workflow.add_conditional_edges(
        "data",
        lambda state: (
            "training"
            if state.get("status") == "DATA_READY"
            else END
        ),
        {
            "training": "training",
            END: END,
        },
    )

    workflow.add_edge("training", END)

    return workflow.compile()