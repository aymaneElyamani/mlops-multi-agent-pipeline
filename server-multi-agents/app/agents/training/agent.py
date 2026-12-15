from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langgraph.graph import END, START, StateGraph

from app.agents.training.state import TrainingAgentState
from app.services.llm import llm

from ..agents_config import ALGORITHMS_BY_TASK
from . import evaluate_models, save_final_model, train_models

training_agent = create_agent(
    model=llm,
    tools=[train_models, evaluate_models, save_final_model],
    state_schema=TrainingAgentState,
    middleware=[
        HumanInTheLoopMiddleware(
            interrupt_on={
                "train_models": {
                    "allowed_decisions": ["approve", "edit", "reject"],
                }
            }
        )
    ],
    system_prompt=(
        "Train and evaluate supervised ML models. "
        f"Choose algorithms for the requested task from: {ALGORITHMS_BY_TASK}. "
        "Use mapping keys as algorithm identifiers, unique model IDs, "
        "and default hyperparameters unless otherwise requested. "
        "Tools read dataset references and run_id from runtime; do not ask for them. "
        "Call train_models(training_plan), then evaluate_models() only after training succeeds. "
        "Use the returned selection rules and candidate scores to choose the best eligible "
        "model_id, breaking equal scores by ascending model_id. "
        "Call save_final_model(selection) with selected_model_id, its exact "
        "selection_score from the tool result, and a short "
        "selection_explanation containing the exact primary metric name and score. "
        "Do not choose from failed or ineligible models. "
        "Train on train data and evaluate on validation data only. Never read test data. "
        "Summarize only returned metrics in plain language. "
        "Never mention internal file paths, storage URIs, or manifest filenames. "
        "On tool failure, report it clearly and stop."
    ),
)


def _prepare_messages(state: TrainingAgentState) -> dict[str, object]:
    return {
        "messages": [
            {
                "role": "user",
                "content": (
                    f"Objective: {state['objective']}\n"
                    f"Target: {state['target']}\n"
                    f"Task type: {state['task_type']}"
                ),
            }
        ]
    }


_training_workflow = StateGraph(TrainingAgentState)
_training_workflow.add_node("prepare", _prepare_messages)
_training_workflow.add_node("agent", training_agent)
_training_workflow.add_edge(START, "prepare")
_training_workflow.add_edge("prepare", "agent")
_training_workflow.add_edge("agent", END)

run_training_agent = _training_workflow.compile()
