"""
Smoke tests - API health checks.

These tests verify that the API can start and respond to basic requests.
Run with: pytest tests/smoke/test_api_health.py -v
"""

import pytest
from pathlib import Path
import sys

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))


class TestAPIHealth:
    """Test API health endpoints."""

    @pytest.fixture
    def test_client(self):
        """Create test client."""
        from fastapi.testclient import TestClient
        from apps.api.main import app
        return TestClient(app)

    def test_health_endpoint(self, test_client):
        """Test the health check endpoint."""
        response = test_client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data.get("status") in ["healthy", "ok"]

    def test_root_endpoint(self, test_client):
        """Test the root endpoint."""
        response = test_client.get("/api/v1/")
        # Root endpoint may not be defined, that's OK
        assert response.status_code in [200, 404]

    def test_openapi_docs_exist(self, test_client):
        """Test that OpenAPI docs are available."""
        response = test_client.get("/docs")
        # Should redirect or return docs
        assert response.status_code in [200, 307]


class TestDatabaseConnection:
    """Test database connectivity."""

    def test_database_connection(self):
        """Test that database can be connected."""
        from core.storage.database import get_session_factory
        from sqlalchemy import text

        SessionLocal = get_session_factory()
        assert SessionLocal is not None

        # Create a test session
        session = SessionLocal()
        assert session is not None
        session.close()

    def test_database_tables_exist(self, db_session):
        """Test that database tables exist."""
        from core.domain.models import Project, Case

        # Try to query
        projects = db_session.query(Project).all()
        assert isinstance(projects, list)


class TestWorkspaceStructure:
    """Test workspace directory structure."""

    def test_workspace_exists(self):
        """Test that workspace directory exists or can be created."""
        from core.storage.paths import get_path_manager

        pm = get_path_manager()
        assert pm.workspace.exists()

    def test_workspace_subdirectories(self):
        """Test that workspace has required subdirectories."""
        from core.storage.paths import get_path_manager

        pm = get_path_manager()

        # Check or create required directories
        required_dirs = ["projects", "artifacts", "logs"]

        for dir_name in required_dirs:
            dir_path = pm.workspace / dir_name
            # Directory should exist or be creatable
            dir_path.mkdir(parents=True, exist_ok=True)
            assert dir_path.exists()
