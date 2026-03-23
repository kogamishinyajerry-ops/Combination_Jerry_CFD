"""
Cases API tests.
"""

import pytest
from fastapi.testclient import TestClient
from io import BytesIO

from apps.api.main import app
from core.storage.database import configure_db, init_db


@pytest.fixture
def client(tmp_path):
    """Create a test client with a temporary database."""
    db_path = tmp_path / "test.db"
    configure_db(db_path)
    init_db(db_path)

    return TestClient(app)


@pytest.fixture
def sample_project(client):
    """Create a sample project for testing."""
    response = client.post(
        "/api/v1/projects",
        json={"name": "Test Project", "description": "For testing"},
    )
    return response.json()


def test_create_case(client, sample_project):
    """Test creating a new case."""
    response = client.post(
        "/api/v1/cases",
        json={
            "name": "Test Case",
            "project_id": sample_project["id"],
            "simulation_type": "external_flow",
            "solver": "simpleFoam",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Case"
    assert data["project_id"] == sample_project["id"]
    assert data["simulation_type"] == "external_flow"
    assert data["solver"] == "simpleFoam"
    assert data["status"] == "uploaded"


def test_create_case_project_not_found(client):
    """Test creating a case with non-existent project."""
    response = client.post(
        "/api/v1/cases",
        json={
            "name": "Test Case",
            "project_id": 99999,
        },
    )

    assert response.status_code == 404


def test_upload_case(client, sample_project):
    """Test uploading a CAD file and creating a case."""
    # Create a fake STEP file
    file_content = b"Fake STEP file content for testing"
    files = {
        "file": ("test_part.step", BytesIO(file_content), "application/octet-stream")
    }
    data = {
        "name": "Uploaded Case",
        "project_id": str(sample_project["id"]),
    }

    response = client.post(
        "/api/v1/cases/upload",
        files=files,
        data=data,
    )

    assert response.status_code == 201
    case_data = response.json()
    assert case_data["name"] == "Uploaded Case"
    assert case_data["input_file_name"] == "test_part.step"
    assert case_data["status"] == "uploaded"
    assert case_data["workspace_path"]

    detail_response = client.get(f"/api/v1/cases/{case_data['id']}")
    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert len(detail["artifacts"]) == 1
    assert detail["artifacts"][0]["artifact_type"] == "input_file"
    assert len(detail["timeline"]) == 1
    assert detail["timeline"][0]["event_type"] == "upload_completed"


def test_upload_invalid_extension(client, sample_project):
    """Test uploading a file with invalid extension."""
    files = {
        "file": ("test.txt", BytesIO(b"not a CAD file"), "text/plain")
    }
    data = {
        "name": "Invalid Case",
        "project_id": str(sample_project["id"]),
    }

    response = client.post(
        "/api/v1/cases/upload",
        files=files,
        data=data,
    )

    assert response.status_code == 400


def test_list_cases(client, sample_project):
    """Test listing cases."""
    # Create some cases
    client.post(
        "/api/v1/cases",
        json={"name": "Case A", "project_id": sample_project["id"]},
    )
    client.post(
        "/api/v1/cases",
        json={"name": "Case B", "project_id": sample_project["id"]},
    )

    response = client.get("/api/v1/cases")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert len(data["cases"]) == 2


def test_list_cases_by_project(client, sample_project):
    """Test listing cases filtered by project."""
    # Create cases in different projects
    client.post(
        "/api/v1/cases",
        json={"name": "Case A", "project_id": sample_project["id"]},
    )

    # Create another project
    project2 = client.post(
        "/api/v1/projects",
        json={"name": "Project 2"},
    ).json()

    client.post(
        "/api/v1/cases",
        json={"name": "Case B", "project_id": project2["id"]},
    )

    # Filter by first project
    response = client.get(f"/api/v1/cases?project_id={sample_project['id']}")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["cases"][0]["name"] == "Case A"


def test_get_case(client, sample_project):
    """Test getting a specific case."""
    # Create a case
    create_response = client.post(
        "/api/v1/cases",
        json={"name": "Test Case", "project_id": sample_project["id"]},
    )
    case_id = create_response.json()["id"]

    # Get the case
    response = client.get(f"/api/v1/cases/{case_id}")

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == case_id
    assert data["name"] == "Test Case"
    assert "timeline" in data
    assert "artifacts" in data


def test_get_case_not_found(client):
    """Test getting a non-existent case."""
    response = client.get("/api/v1/cases/99999")

    assert response.status_code == 404


def test_case_persistence(client, sample_project):
    """Test that case data persists across requests."""
    # Create a case
    create_response = client.post(
        "/api/v1/cases",
        json={
            "name": "Persistent Case",
            "project_id": sample_project["id"],
            "simulation_type": "internal_flow",
            "solver": "pimpleFoam",
        },
    )
    case_id = create_response.json()["id"]

    # Retrieve it
    get_response = client.get(f"/api/v1/cases/{case_id}")

    assert get_response.status_code == 200
    data = get_response.json()
    assert data["simulation_type"] == "internal_flow"
    assert data["solver"] == "pimpleFoam"
