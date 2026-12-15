# Offline tests for human approval pause and resume across Data, Training, and Release.

import io
import json
import sys
from types import SimpleNamespace

import joblib
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from sklearn.pipeline import Pipeline

import app.config as app_config
from app.api import main
from app.db.session import configure_database, init_db
from app.services import dataset_service, pipeline_service


class RoutingFakeLLM(FakeMessagesListChatModel):
    # Fake LLM that replays fixed tool calls during offline tests.

    def bind_tools(self, tools, **kwargs):
        return self


@pytest.fixture
def hitl_test_env(tmp_path, monkeypatch):
    configure_database(f"sqlite:///{tmp_path / 'hitl.db'}")
    init_db()
    monkeypatch.setattr(app_config, "output_dir", tmp_path / "output")
    input_dir = tmp_path / "inputs"
    input_dir.mkdir()
    dataset_path = input_dir / "houses.csv"
    pd.DataFrame(
        {
            "surface": [80, 120, 60, 95, None, 150, 70, 110, 85, 130, None],
            "rooms": [3, 4, 2, 3, 3, 4, 2, 4, 3, 4, 2],
            "city": [
                "Casablanca",
                "Rabat",
                "Tanger",
                "Casablanca",
                "Rabat",
                "Tanger",
                "Tanger",
                "Rabat",
                "Casablanca",
                "Casablanca",
                "Rabat",
            ],
            "price": [
                900000,
                1400000,
                650000,
                1100000,
                1000000,
                1800000,
                750000,
                1300000,
                900000,
                1550000,
                800000,
            ],
        }
    ).to_csv(dataset_path, index=False)

    monkeypatch.setattr(dataset_service, "BACKEND_DIR", tmp_path)
    monkeypatch.setattr(dataset_service, "INPUTS_DIR", input_dir)
    monkeypatch.setattr(pipeline_service, "_pipeline_graph", None)
    return tmp_path


def _register_headers(client: TestClient, username: str = "alice") -> dict[str, str]:
    resp = client.post("/auth/register", json={"username": username, "password": "password123"})
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _install_full_hitl_graph(monkeypatch, responses):
    fake_llm = RoutingFakeLLM(responses=responses)
    monkeypatch.setitem(sys.modules, "app.services.llm", SimpleNamespace(llm=fake_llm))

    for mod_name in (
        "app.agents.data.agent",
        "app.agents.training.agent",
        "app.agents.qa.agent",
        "app.agents.release.agent",
        "app.pipeline.graph",
    ):
        sys.modules.pop(mod_name, None)

    import app.pipeline.graph as graph_module

    graph = graph_module.build_graph(checkpointer=InMemorySaver())
    monkeypatch.setattr(pipeline_service, "_pipeline_graph", graph)
    return graph


def _data_responses(imputation_method="mean"):
    return [
        AIMessage(
            content="",
            tool_calls=[
                {"name": "load_dataset", "args": {}, "id": "d1", "type": "tool_call"}
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {"name": "split_dataset", "args": {}, "id": "d2", "type": "tool_call"}
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {"name": "analyze_dataset", "args": {}, "id": "d3", "type": "tool_call"}
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "cleaning_partitions",
                    "args": {
                        "target": "price",
                        "task_type": "regression",
                        "plan": {
                            "imputation": [
                                {"column": "surface", "method": imputation_method}
                            ],
                            "encoding": [
                                {"column": "city", "method": "one_hot", "parameters": {}}
                            ],
                        },
                    },
                    "id": "d4",
                    "type": "tool_call",
                }
            ],
        ),
        AIMessage(content="Data preparation complete."),
    ]


def _training_and_qa_responses():
    return [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "train_models",
                    "args": {
                        "training_plan": {
                            "selectedModels": [
                                {
                                    "model_id": "lin_1",
                                    "algorithm": "linear_regression",
                                    "hyperparameters": {},
                                }
                            ]
                        }
                    },
                    "id": "t1",
                    "type": "tool_call",
                }
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {"name": "evaluate_models", "args": {}, "id": "t2", "type": "tool_call"}
            ],
        ),
        AIMessage(content="Training and validation evaluation finished."),
        AIMessage(
            content="",
            tool_calls=[
                {"name": "select_best_model", "args": {}, "id": "q1", "type": "tool_call"}
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "evaluate_selected_model_on_test",
                    "args": {},
                    "id": "q2",
                    "type": "tool_call",
                }
            ],
        ),
        AIMessage(content="QA completed."),
    ]


def test_full_pipeline_pauses_at_data_training_and_release_then_completes(
    hitl_test_env, monkeypatch,
):
    responses = _data_responses() + _training_and_qa_responses()
    _install_full_hitl_graph(monkeypatch, responses)
    client = TestClient(main.app)
    headers = _register_headers(client, "alice")

    # 1. Start pipeline -> pauses at Data (cleaning_partitions)
    r1 = client.post(
        "/pipeline/runs",
        headers=headers,
        json={"dataset_ref": "inputs/houses.csv", "objective": "Predict house price"},
    )
    assert r1.status_code == 201
    d1 = r1.json()
    run_id = d1["run_id"]
    assert d1["status"] == "WAITING_APPROVAL"
    assert d1["pending_approval"]["stage"] == "data"
    assert d1["pending_approval"]["analysis_summary"]["row_count"] == 11
    assert d1["assistant_message"] and "price" in d1["assistant_message"]
    assert d1["artifacts"] == []

    # 2. Approve Data -> pauses at Training (train_models)
    r2 = client.post(
        f"/pipeline/runs/{run_id}/resume",
        headers=headers,
        json={"decision": "approve"},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["pending_approval"]["stage"] == "training"
    assert "tool" not in d2["pending_approval"]
    assert len(d2["approvals"]) == 1
    assert "id" not in d2["approvals"][0]
    assert "tool" not in d2["approvals"][0]
    proposed_models = d2["pending_approval"]["proposed_plan"]["selectedModels"]
    assert all("model_id" not in m for m in proposed_models)
    assert d2["assistant_message"] and "Linear Regression" in d2["assistant_message"]
    assert "lin_1" not in d2["assistant_message"]
    assert d2["artifacts"] == []

    # 3. Edit Training plan without passing any internal model_id -> runs Training + QA -> pauses at Release
    edited_training_plan = {
        "selectedModels": [
            {
                "algorithm": "decision_tree_regressor",
                "hyperparameters": {"max_depth": 3},
            }
        ]
    }
    r3 = client.post(
        f"/pipeline/runs/{run_id}/resume",
        headers=headers,
        json={"decision": "edit", "plan": edited_training_plan},
    )
    assert r3.status_code == 200
    d3 = r3.json()
    assert d3["pending_approval"]["stage"] == "release"
    release_plan = d3["pending_approval"]["proposed_plan"]
    assert release_plan["algorithm"] == "decision_tree_regressor"
    assert "selected_model_id" not in release_plan
    assert "qa_results_ref" not in release_plan
    assert d3["assistant_message"] and "Decision Tree Regressor" in d3["assistant_message"]
    assert d3["artifacts"] == []

    # Editing Release is rejected with 422
    bad_edit = client.post(
        f"/pipeline/runs/{run_id}/resume",
        headers=headers,
        json={"decision": "edit", "plan": {}},
    )
    assert bad_edit.status_code == 422

    # 4. Approve Release -> RELEASE_READY + artifact download works
    r4 = client.post(
        f"/pipeline/runs/{run_id}/resume",
        headers=headers,
        json={"decision": "approve"},
    )
    assert r4.status_code == 200
    d4 = r4.json()
    assert d4["status"] == "RELEASE_READY"
    assert len(d4["approvals"]) == 3
    assert d4["assistant_message"] and "Decision Tree Regressor" in d4["assistant_message"]

    artifact_names = [a["name"] for a in d4["artifacts"]]
    assert artifact_names == ["pipeline.joblib", "metadata.json", "qa_results.json"]

    # Download pipeline.joblib and predict directly on raw house features
    pipeline_url = next(
        a["download_url"] for a in d4["artifacts"] if a["name"] == "pipeline.joblib"
    )
    pipe_resp = client.get(pipeline_url, headers=headers)
    assert pipe_resp.status_code == 200
    loaded_pipeline = joblib.load(io.BytesIO(pipe_resp.content))
    assert isinstance(loaded_pipeline, Pipeline)
    raw_pred = loaded_pipeline.predict(
        pd.DataFrame([{"surface": None, "rooms": 3, "city": "Casablanca"}])
    )
    assert len(raw_pred) == 1

    art_resp = client.get(f"/pipeline/runs/{run_id}/artifacts/qa_results.json", headers=headers)
    assert art_resp.status_code == 200
    assert json.loads(art_resp.text)["selected_model_id"] == "decision_tree_regressor_1"

    # Public serving endpoints work without Authorization header once RELEASE_READY
    serve_info = client.get(f"/serve/{run_id}")
    assert serve_info.status_code == 200
    info_body = serve_info.json()
    assert info_body["target"] == "price"
    assert info_body["algorithm"] == "decision_tree_regressor"
    assert "selected_model_id" not in info_body
    schema_by_name = {f["name"]: f for f in info_body["input_schema"]}
    assert schema_by_name["surface"]["type"] == "numeric"
    assert schema_by_name["city"]["type"] == "categorical"
    assert len(schema_by_name["city"]["options"]) >= 1

    pred_resp = client.post(
        f"/serve/{run_id}/predict",
        json={"inputs": {"surface": None, "rooms": 3, "city": "Casablanca"}},
    )
    assert pred_resp.status_code == 200
    assert isinstance(pred_resp.json()["prediction"], (int, float))

    # Duplicate resume -> 409
    assert (
        client.post(
            f"/pipeline/runs/{run_id}/resume",
            headers=headers,
            json={"decision": "approve"},
        ).status_code
        == 409
    )


def test_edit_data_plan_and_reject_release_stops_without_packaging(
    hitl_test_env, monkeypatch,
):
    responses = _data_responses(imputation_method="mean") + _training_and_qa_responses()
    _install_full_hitl_graph(monkeypatch, responses)
    client = TestClient(main.app)
    headers = _register_headers(client, "alice")

    run_id = client.post(
        "/pipeline/runs",
        headers=headers,
        json={"dataset_ref": "inputs/houses.csv", "objective": "Predict house price"},
    ).json()["run_id"]

    # Editing Data plan to transform the target column returns 422 without breaking the run.
    bad_target_edit = client.post(
        f"/pipeline/runs/{run_id}/resume",
        headers=headers,
        json={
            "decision": "edit",
            "plan": {
                "imputation": [{"column": "price", "method": "mean"}],
                "encoding": [],
            },
        },
    )
    assert bad_target_edit.status_code == 422
    assert "target" in bad_target_edit.json()["detail"].lower()

    edited_data_plan = {
        "imputation": [{"column": "surface", "method": "max"}],
        "encoding": [{"column": "city", "method": "ordinal", "parameters": {}}],
    }
    d2 = client.post(
        f"/pipeline/runs/{run_id}/resume",
        headers=headers,
        json={"decision": "edit", "plan": edited_data_plan},
    ).json()
    assert d2["pending_approval"]["stage"] == "training"

    cleaned_manifest = json.loads(
        (hitl_test_env / "output" / run_id / "cleaned_partitions.json").read_text()
    )
    assert cleaned_manifest["plan_applied"] == edited_data_plan

    d3 = client.post(
        f"/pipeline/runs/{run_id}/resume",
        headers=headers,
        json={"decision": "approve"},
    ).json()
    assert d3["pending_approval"]["stage"] == "release"

    d4 = client.post(
        f"/pipeline/runs/{run_id}/resume",
        headers=headers,
        json={"decision": "reject", "feedback": "Score below threshold"},
    ).json()
    assert d4["status"] == "FAILED"
    assert d4["release_status"] == "REJECTED"
    assert not (hitl_test_env / "output" / run_id / "release").exists()


def test_reject_data_plan_lets_llm_repropose(hitl_test_env, monkeypatch):
    responses = _data_responses(imputation_method="mean")[:-1] + [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "cleaning_partitions",
                    "args": {
                        "target": "price",
                        "task_type": "regression",
                        "plan": {
                            "imputation": [{"column": "surface", "method": "min"}],
                            "encoding": [
                                {"column": "city", "method": "ordinal", "parameters": {}}
                            ],
                        },
                    },
                    "id": "d5",
                    "type": "tool_call",
                }
            ],
        ),
        AIMessage(content="Revised data preparation complete."),
    ] + _training_and_qa_responses()
    _install_full_hitl_graph(monkeypatch, responses)
    client = TestClient(main.app)
    headers = _register_headers(client, "alice")

    run_id = client.post(
        "/pipeline/runs",
        headers=headers,
        json={"dataset_ref": "inputs/houses.csv", "objective": "Predict house price"},
    ).json()["run_id"]

    revised = client.post(
        f"/pipeline/runs/{run_id}/resume",
        headers=headers,
        json={"decision": "reject", "feedback": "Use min and ordinal encoding."},
    ).json()
    assert revised["status"] == "WAITING_APPROVAL"
    assert revised["pending_approval"]["stage"] == "data"
    assert revised["pending_approval"]["proposed_plan"]["imputation"] == [
        {"column": "surface", "method": "min"}
    ]


def test_api_returns_404_for_unknown_run_and_422_for_edit_without_plan(
    hitl_test_env, monkeypatch,
):
    _install_full_hitl_graph(monkeypatch, _data_responses())
    client = TestClient(main.app)
    headers = _register_headers(client, "alice")

    assert client.get("/pipeline/runs/missing-run", headers=headers).status_code == 404
    assert (
        client.post(
            "/pipeline/runs/missing-run/resume",
            headers=headers,
            json={"decision": "approve"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/pipeline/runs/missing-run/resume",
            headers=headers,
            json={"decision": "edit"},
        ).status_code
        == 422
    )


def test_clarification_question_allows_user_chat_reply_to_continue(
    hitl_test_env, monkeypatch,
):
    responses = [
        AIMessage(
            content="",
            tool_calls=[
                {"name": "load_dataset", "args": {}, "id": "c1", "type": "tool_call"}
            ],
        ),
        AIMessage(content="Which column should I predict as the target?"),
    ] + _data_responses()[1:]

    _install_full_hitl_graph(monkeypatch, responses)
    client = TestClient(main.app)
    headers = _register_headers(client, "alice")

    first = client.post(
        "/pipeline/runs",
        headers=headers,
        json={"dataset_ref": "inputs/houses.csv", "objective": "Classify churn"},
    )
    assert first.status_code == 201
    d1 = first.json()
    assert d1["status"] == "NEEDS_INPUT"
    assert d1["error"] is None
    assert "Which column" in d1["assistant_message"]
    assert len(d1["messages"]) >= 2

    replied = client.post(
        f"/pipeline/runs/{d1['run_id']}/messages",
        headers=headers,
        json={"message": "Predict price as a regression target instead."},
    )
    assert replied.status_code == 200
    d2 = replied.json()
    assert d2["status"] == "WAITING_APPROVAL"
    assert d2["pending_approval"]["stage"] == "data"
    assert any(m["role"] == "user" and "Predict price" in m["content"] for m in d2["messages"])


def test_response_presenter_excludes_internal_refs_and_agent_chatter():
    from langchain_core.messages import HumanMessage
    from app.db.models import PipelineRun
    from app.services.response_presenter import PipelineResponsePresenter

    run = PipelineRun(
        run_id="run-clean-1",
        user_id=1,
        title="House prices",
        dataset_ref="s3://mlops-artifacts/datasets/1/uuid_houses.csv",
        objective="Predict house price",
        status="RELEASE_READY",
        target="price",
        task_type="regression",
    )
    internal_state = {
        "status": "RELEASE_READY",
        "dataset_name": "houses.csv",
        "target": "price",
        "task_type": "regression",
        "selected_model_id": "lin_1",
        "validation_ranking": [
            {"model_id": "lin_1", "algorithm": "linear_regression", "score": 0.12}
        ],
        "qa_results_ref": "output/run-clean-1/qa_results.json",
        "release_package_ref": "output/run-clean-1/release/v1.0.0",
        "release_metadata_ref": "output/run-clean-1/release/v1.0.0/metadata.json",
    }
    raw_messages = [
        HumanMessage(content="Objective: Predict house price\nDataset file: houses.csv"),
        AIMessage(content="Data ready at output/run-clean-1/cleaned_partitions.json"),
        HumanMessage(content="Run ID: run-clean-1\nTask type: regression\nTarget: price"),
        AIMessage(content="QA saved to output/run-clean-1/qa_results.json"),
    ]

    response = PipelineResponsePresenter().present(
        run,
        values=internal_state,
        messages=raw_messages,
    )
    payload = response.model_dump()

    assert "dataset_ref" not in payload
    assert payload["dataset_name"] == "houses.csv"
    assert "qa_results_ref" not in payload
    assert "release_package_ref" not in payload
    assert "release_metadata_ref" not in payload
    assert payload["has_qa_report"] is True
    assert "lin_1" not in (payload["assistant_message"] or "")
    assert "Linear Regression" in (payload["assistant_message"] or "")
    assert all("output/" not in msg["content"] for msg in payload["messages"])
    assert all("Run ID:" not in msg["content"] for msg in payload["messages"])
    assert all("lin_1" not in msg["content"] for msg in payload["messages"])
    assert payload["messages"][0] == {"role": "user", "content": "Predict house price"}
