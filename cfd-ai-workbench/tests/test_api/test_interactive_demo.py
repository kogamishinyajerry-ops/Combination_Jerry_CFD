"""API tests for the single-case interactive demo MVP surface."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from apps.api.main import app
from apps.api.routes import interactive_demo


class _FakeInteractiveDemoService:
    def __init__(self):
        self._state = {
            "session_id": "demo-session-1",
            "fixture_name": "backward_facing_step",
            "flow_regime": "internal_flow",
            "mesh_profile": "demo_grade_v1",
            "status": "ready",
            "created_at": "2026-03-30T00:00:00",
            "updated_at": "2026-03-30T00:00:00",
            "session_dir": "/tmp/demo-session-1",
            "steps": [
                {
                    "id": "case_preview",
                    "label": "1. Case Preview",
                    "question": "What case are we running?",
                    "delivery_label": "Session manifest",
                    "status": "pending",
                    "started_at": None,
                    "finished_at": None,
                    "error_message": None,
                },
                {
                    "id": "geometry_preprocess",
                    "label": "2. Geometry / CAD Preprocess",
                    "question": "Did export work?",
                    "delivery_label": "Bundle",
                    "status": "pending",
                    "started_at": None,
                    "finished_at": None,
                    "error_message": None,
                },
            ],
            "active_step_id": None,
            "display": {
                "kind": "case_preview",
                "title": "Interactive demo ready",
                "summary": "Waiting for first step.",
                "source": "fake_service",
                "content": {"why_this_case": ["One real BFS path"]},
            },
            "deliverables": [],
            "logs": ["session created"],
            "context": {"bundle_dir": "/tmp/demo-session-1/bundle"},
        }

    def create_session(self):
        return deepcopy(self._state)

    def get_session(self, _session_id: str):
        return deepcopy(self._state)

    def run_step(self, _session_id: str, step_id: str):
        for step in self._state["steps"]:
            if step["id"] == step_id:
                step["status"] = "completed"
                self._state["active_step_id"] = step_id
                self._state["deliverables"] = [
                    {
                        "label": "artifact.json",
                        "summary": f"Deliverable for {step_id}",
                        "path": f"/tmp/{step_id}.json",
                        "preview": '{"ok": true}',
                    }
                ]
                self._state["display"] = {
                    "kind": "planning_summary" if step_id == "geometry_preprocess" else "case_preview",
                    "title": f"Completed {step_id}",
                    "summary": "The step completed.",
                    "source": "fake_service",
                    "content": {"step_id": step_id},
                }
                self._state["logs"].append(f"completed {step_id}")
                break
        return deepcopy(self._state)

    def reference_asset_path(self, _asset_key: str):
        return (
            Path("/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench")
            / "docs"
            / "demo_assets"
            / "generated"
            / "mesh_structure_panel.png"
        )


@pytest.fixture
def client():
    fake_service = _FakeInteractiveDemoService()
    app.dependency_overrides[interactive_demo.get_interactive_demo_service] = lambda: fake_service
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_interactive_demo_page_serves(client):
    response = client.get("/interactive-demo")
    assert response.status_code == 200
    assert "CFD 单案例交互式演示控制台" in response.text
    assert "backward_facing_step" in response.text


def test_interactive_demo_session_flow_endpoints(client):
    create = client.post("/api/v1/interactive-demo/sessions")
    assert create.status_code == 200
    data = create.json()
    assert data["fixture_name"] == "backward_facing_step"
    assert data["mesh_profile"] == "demo_grade_v1"

    fetch = client.get(f"/api/v1/interactive-demo/sessions/{data['session_id']}")
    assert fetch.status_code == 200
    assert fetch.json()["session_id"] == data["session_id"]

    run = client.post(f"/api/v1/interactive-demo/sessions/{data['session_id']}/steps/case_preview")
    assert run.status_code == 200
    run_data = run.json()
    assert run_data["active_step_id"] == "case_preview"
    assert run_data["steps"][0]["status"] == "completed"
    assert run_data["deliverables"][0]["label"] == "artifact.json"


def test_interactive_demo_reference_asset_endpoint(client):
    response = client.get("/api/v1/interactive-demo/reference-assets/mesh_structure_panel")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
