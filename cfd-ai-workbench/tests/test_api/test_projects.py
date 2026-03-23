"""
Projects API tests.
"""

import pytest
from fastapi.testclient import TestClient

from apps.api.main import app
from core.storage.database import configure_db, init_db
from core.domain.models import Project
import tempfile
import os


@pytest.fixture
def client(tmp_path):
    """Create a test client with a temporary database."""
    db_path = tmp_path / "test.db"
    configure_db(db_path)
    init_db(db_path)

    return TestClient(app)


def test_create_project(client):
    """Test creating a new project."""
    response = client.post(
        "/api/v1/projects",
        json={
            "name": "Test Project",
            "description": "A test project",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Project"
    assert data["description"] == "A test project"
    assert "id" in data
    assert data["case_count"] == 0


def test_list_projects(client):
    """Test listing projects."""
    # Create some projects
    client.post("/api/v1/projects", json={"name": "Project A"})
    client.post("/api/v1/projects", json={"name": "Project B"})

    response = client.get("/api/v1/projects")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert len(data["projects"]) == 2


def test_get_project(client):
    """Test getting a specific project."""
    # Create a project
    create_response = client.post(
        "/api/v1/projects",
        json={"name": "Test Project"},
    )
    project_id = create_response.json()["id"]

    # Get the project
    response = client.get(f"/api/v1/projects/{project_id}")

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == project_id
    assert data["name"] == "Test Project"


def test_get_project_not_found(client):
    """Test getting a non-existent project."""
    response = client.get("/api/v1/projects/99999")

    assert response.status_code == 404


def test_create_duplicate_project(client):
    """Test creating a project with duplicate name."""
    client.post("/api/v1/projects", json={"name": "Duplicate"})

    response = client.post("/api/v1/projects", json={"name": "Duplicate"})

    assert response.status_code == 409


def test_update_project(client):
    """Test updating a project."""
    # Create a project
    create_response = client.post(
        "/api/v1/projects",
        json={"name": "Original Name"},
    )
    project_id = create_response.json()["id"]

    # Update the project
    response = client.put(
        f"/api/v1/projects/{project_id}",
        json={"name": "Updated Name", "description": "New description"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated Name"
    assert data["description"] == "New description"


def test_delete_project(client):
    """Test deleting a project."""
    # Create a project
    create_response = client.post(
        "/api/v1/projects",
        json={"name": "To Delete"},
    )
    project_id = create_response.json()["id"]

    # Delete the project
    response = client.delete(f"/api/v1/projects/{project_id}")

    assert response.status_code == 204

    # Verify it's gone
    get_response = client.get(f"/api/v1/projects/{project_id}")
    assert get_response.status_code == 404
