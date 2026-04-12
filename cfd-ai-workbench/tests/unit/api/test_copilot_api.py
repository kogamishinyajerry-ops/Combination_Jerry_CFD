import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from fastapi.testclient import TestClient
from apps.api.routes.copilot import router

app = FastAPI()
app.include_router(router)
client = TestClient(app)

def test_copilot_instruct_endpoint():
    request_data = {
        "text": "I need setting aerodynamic lift and drag for a vehicle",
        "case_path": "/fake/case",
        "available_fields": ["p", "U", "k"],
        "available_patches": ["inlet", "outlet", "wing", "carBody"]
    }
    
    response = client.post("/api/v1/copilot/instruct", json=request_data)
    assert response.status_code == 200, response.text
    
    data = response.json()
    assert data["plan_id"] is not None
    assert len(data["steps"]) >= 2
    
    # Based on the golden aerodynamic procedure:
    assert data["source_instruction"]["intent"] == "golden_run"
    assert data["steps"][0]["step_type"] == "contour_plot"
    print("Test passed successfully:", data)
    
def test_copilot_execute_blocked_without_authorization():
    """Governance MUST block solver execution without engineer authorization."""
    request_data = {
        "text": "run aerodynamics",
        "case_path": "/fake/case",
        "available_fields": ["p", "U", "k"],
        "available_patches": ["inlet", "outlet", "wing"]
    }
    response = client.post("/api/v1/copilot/instruct", json=request_data)
    assert response.status_code == 200, response.text
    plan_data = response.json()
    
    # Execute WITHOUT engineer authorization — should be BLOCKED
    exec_request = {"plan": plan_data, "engineer_authorized": False}
    exec_response = client.post("/api/v1/copilot/execute", json=exec_request)
    assert exec_response.status_code == 200, exec_response.text
    exec_result = exec_response.json()
    
    # Governance MUST deny this
    assert exec_result["success"] is False, "Expected governance to block unauthorized execution!"
    assert len(exec_result["step_results"]) == 0, "No steps should have been executed"
    assert "PERMISSION DENIED" in exec_result["summary_explanation"], exec_result["summary_explanation"]
    print("✅ Governance block test PASSED:", exec_result["summary_explanation"])

def test_copilot_execute_authorized():
    """Execution MUST succeed when engineer authorizes."""
    request_data = {
        "text": "run aerodynamics",
        "case_path": "/fake/case",
        "available_fields": ["p", "U", "k"],
        "available_patches": ["inlet", "outlet", "wing"]
    }
    response = client.post("/api/v1/copilot/instruct", json=request_data)
    assert response.status_code == 200, response.text
    plan_data = response.json()
    
    # Execute WITH engineer authorization
    exec_request = {"plan": plan_data, "engineer_authorized": True}
    exec_response = client.post("/api/v1/copilot/execute", json=exec_request)
    assert exec_response.status_code == 200, exec_response.text
    exec_result = exec_response.json()
    
    assert exec_result["success"] is True
    assert exec_result["plan_id"] == plan_data["plan_id"]
    assert len(exec_result["step_results"]) == len(plan_data["steps"])
    assert exec_result["step_results"][0]["success"] is True
    # Check governance audit trail is present
    assert any("Governance cleared" in w for w in exec_result.get("warnings", []))
    print("✅ Authorized execution test PASSED:", exec_result)

if __name__ == "__main__":
    test_copilot_instruct_endpoint()
    test_copilot_execute_blocked_without_authorization()
    test_copilot_execute_authorized()
