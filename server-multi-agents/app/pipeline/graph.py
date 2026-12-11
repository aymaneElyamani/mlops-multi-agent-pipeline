from langgraph.graph import END, START, StateGraph

from app.agents.data.agent import run_data_agent
from app.agents.qa.agent import run_qa_agent
from app.agents.training.agent import run_training_agent
from app.pipeline.state import PipelineState


def build_graph():
    """Prepare data, train candidates, then pass the handoff to QA."""
    workflow = StateGraph(PipelineState)

    workflow.add_node("data", run_data_agent)
    workflow.add_node("training", run_training_agent)
    workflow.add_node("qa", run_qa_agent)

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

    workflow.add_conditional_edges(
        "training",
        lambda state: (
            "qa"
            if state.get("status") in {"TRAINING_DATA_READY", "EVALUATING_DONE"}
            else END
        ),
        {
            "qa": "qa",
            END: END,
        },
    )

    workflow.add_edge("qa", END)

    return workflow.compile()