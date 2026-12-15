# QA agent that picks the best model on validation and tests it once on the test split.

from langchain.agents import create_agent

from app.agents.qa.state import QAAgentState
from app.agents.qa.tools import evaluate_selected_model_on_test, select_best_model
from app.pipeline.state import PipelineState
from app.services.llm import llm

qa_agent = create_agent(
    model=llm,
    tools=[select_best_model, evaluate_selected_model_on_test],
    state_schema=QAAgentState,
    system_prompt=(
        "You are the QA Agent of a supervised ML pipeline. "
        "Tools read run_id, task_type, target, and manifest references from runtime; "
        "never ask for them. "
        "First call select_best_model() to compare validation candidates and fix the "
        "best eligible model using the configured primary metric and direction "
        "(breaking ties by ascending model_id). "
        "Only if select_best_model() returns status QA_MODEL_SELECTED, call "
        "evaluate_selected_model_on_test() once to evaluate that fixed model on the "
        "prepared test partition. "
        "Never select, rank, retrain, or tune models using test scores, and never "
        "switch candidates if test evaluation fails. "
        "If any tool fails or returns status FAILED, report the error and stop. "
        "Report only returned metrics in plain language, keeping validation selection scores "
        "explicitly separate from final test metrics. Never mention internal file paths, "
        "storage URIs, or manifest filenames."
    ),
)


def run_qa_agent(state: PipelineState) -> dict[str, object]:
    # Run the QA agent and return the selected model and test results.
    agent_input = {
        **state,
        "messages": [
            *state.get("messages", []),
            {
                "role": "user",
                "content": (
                    f"Run ID: {state['run_id']}\n"
                    f"Task type: {state['task_type']}\n"
                    f"Target: {state['target']}\n"
                    "Compare validation results, select the best eligible model, "
                    "and evaluate only that fixed model once on the test partition."
                ),
            },
        ],
    }
    result = qa_agent.invoke(agent_input)

    handoff_keys = (
        "status",
        "qa_results_ref",
        "selected_model_id",
        "selected_model_ref",
        "selection_metric",
        "selection_score",
        "selection_direction",
        "validation_ranking",
        "test_partition_ref",
        "test_metrics",
        "validation_ref",
        "preprocessing_refs",
        "feature_columns",
        "messages",
    )
    return {key: result[key] for key in handoff_keys if key in result}
