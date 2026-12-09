from langchain.agents import create_agent

from app.agents.training.state import TrainingAgentState
from app.pipeline.state import PipelineState
from app.services.llm import llm

from ..agents_config import ALGORITHMS_BY_TASK
from . import evaluate_models, save_final_model, train_models

training_agent = create_agent(
    model=llm,
    tools=[train_models, evaluate_models, save_final_model],
    state_schema=TrainingAgentState,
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
        "Summarize only returned results. On tool failure, report it and stop."
    ),
)


def run_training_agent(state: PipelineState):
    """Run the training agent with the given state."""

    input_agent = {
        **state,
        "messages": [
            *state.get("messages", []),
            {
                "role": "user",
                "content": (
                    f"Objective: {state['objective']}\n"
                    f"Target: {state['target']}\n"
                    f"Task type: {state['task_type']}"
                ),
            },
        ],
    }
    return training_agent.invoke(input_agent)
