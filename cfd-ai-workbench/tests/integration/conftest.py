"""
Integration test configuration and fixtures.

Provides comprehensive fixtures for end-to-end workflow testing,
OpenFOAM version compatibility testing, and concurrent scenario testing.
"""

import sys
import asyncio
import tempfile
from pathlib import Path
from typing import Generator, AsyncGenerator
from unittest.mock import AsyncMock, MagicMock
import pytest
import pytest_asyncio
from sqlalchemy.orm import Session

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.storage.database import get_session_factory
from core.domain.models import Project, Case
from core.storage.paths import get_path_manager
from core.async_processing.task_queue import TaskQueue, AsyncTask
from core.async_processing.progress_tracker import ProgressRegistry
from core.async_processing.notification_manager import NotificationManager
from core.exceptions.base import CFDWorkbenchError, ErrorCategory


# =============================================================================
# Test Environment Fixtures
# =============================================================================

@pytest.fixture(scope="session")
def test_workspace(tmp_path_factory) -> Path:
    """Create a temporary workspace for integration tests."""
    workspace = tmp_path_factory.mktemp("cfd_integration_workspace")
    (workspace / "projects").mkdir()
    (workspace / "cases").mkdir()
    (workspace / "artifacts").mkdir()
    (workspace / "meshes").mkdir()
    (workspace / "results").mkdir()
    return workspace


@pytest.fixture(scope="session")
def test_cad_file(test_workspace: Path) -> Path:
    """Create or provide a test CAD file."""
    # For testing, we create a minimal STEP file
    step_file = test_workspace / "test_geometry.step"
    if not step_file.exists():
        # Create a minimal STEP file for testing
        step_content = """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('Test Geometry'),'2;1');
FILE_NAME('test.step','2024-01-01T00:00:00',('Author'),('Org'),'PreProcessor','Origin','');
FILE_SCHEMA(('CONFIG_CONTROL_DESIGN'));
ENDSEC;
DATA;
/* Minimal valid STEP content */
#1=CARTESIAN_POINT('',(0.,0.,0.));
#2=DIRECTION('',(1.,0.,0.));
#3=DIRECTION('',(0.,1.,0.));
#4=DIRECTION('',(0.,0.,1.));
#5=AXIS2_PLACEMENT_3D('',#1,#2,#3);
ENDSEC;
END-ISO-10303-21;
"""
        step_file.write_text(step_content)
    return step_file


@pytest.fixture(scope="session")
def test_airfoil_cad(test_workspace: Path) -> Path:
    """Create a test airfoil CAD file."""
    airfoil_file = test_workspace / "naca0012.step"
    if not airfoil_file.exists():
        # NACA 0012 airfoil approximation
        step_content = """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('NACA 0012 Airfoil'),'2;1');
FILE_NAME('naca0012.step','2024-01-01T00:00:00',('CFD-AI'),('Org'),'PreProcessor','');
FILE_SCHEMA(('CONFIG_CONTROL_DESIGN'));
ENDSEC;
DATA;
#10=CARTESIAN_POINT('',(0.,0.,0.));
#11=CARTESIAN_POINT('',(1.,0.,0.));
#12=CARTESIAN_POINT('',(0.,0.1,0.));
#13=CARTESIAN_POINT('',(0.5,0.05,0.));
#14=LINE('',#10,#11);
#15=LINE('',#10,#12);
ENDSEC;
END-ISO-10303-21;
"""
        airfoil_file.write_text(step_content)
    return airfoil_file


# =============================================================================
# Async Processing Fixtures
# =============================================================================

@pytest_asyncio.fixture(scope="function")
async def async_task_queue() -> AsyncGenerator[TaskQueue, None]:
    """Create an async task queue for testing."""
    queue = TaskQueue(max_concurrent_tasks=2, max_queue_size=50)

    yield queue

    # Cleanup
    await queue.shutdown(wait_for_completion=False)


@pytest_asyncio.fixture(scope="function")
async def progress_registry() -> AsyncGenerator[ProgressRegistry, None]:
    """Create a progress registry for testing."""
    registry = ProgressRegistry()
    yield registry
    # Cleanup is automatic


@pytest_asyncio.fixture(scope="function")
async def notification_manager() -> AsyncGenerator[NotificationManager, None]:
    """Create a notification manager for testing."""
    manager = NotificationManager()
    yield manager
    # Cleanup is automatic


@pytest.fixture
def event_loop():
    """Create an event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# =============================================================================
# Database Fixtures
# =============================================================================

@pytest.fixture(scope="function")
def integration_db_session(test_engine) -> Generator[Session, None, None]:
    """Create a fresh database session for integration tests."""
    from core.domain.models import Base
    from sqlalchemy.orm import sessionmaker

    # Create all tables
    Base.metadata.create_all(bind=test_engine)

    # Create session
    SessionLocal = sessionmaker(bind=test_engine)
    session = SessionLocal()

    yield session

    session.close()
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def integration_project(integration_db_session: Session) -> Project:
    """Create a comprehensive test project."""
    project = Project(
        name="Integration Test Project",
        description="Comprehensive integration testing project",
        metadata_json={"test_type": "integration"},
    )
    integration_db_session.add(project)
    integration_db_session.commit()
    integration_db_session.refresh(project)
    return project


@pytest.fixture
def integration_case(integration_db_session: Session, integration_project: Project) -> Case:
    """Create a comprehensive test case."""
    from core.domain.models import Case, Artifact
    from core.domain.enums import ArtifactType, ArtifactStatus
    import datetime

    case = Case(
        project_id=integration_project.id,
        name="Integration Test Case",
        description="Case for comprehensive integration testing",
        status="uploaded",
    )
    integration_db_session.add(case)
    integration_db_session.commit()
    integration_db_session.refresh(case)

    # Add initial artifact
    artifact = Artifact(
        case_id=case.id,
        artifact_type=ArtifactType.UPLOAD_INFO.value,
        status=ArtifactStatus.COMPLETED.value,
        relative_path=f"cases/{case.id}/upload_info.json",
        metadata_json={"original_filename": "test.step", "file_size": 1024},
        created_at=datetime.datetime.utcnow(),
    )
    integration_db_session.add(artifact)
    integration_db_session.commit()

    return case


# =============================================================================
# OpenFOAM Version Fixtures
# =============================================================================

@pytest.fixture(scope="session")
def openfoam_versions():
    """Return available OpenFOAM versions for testing."""
    import subprocess
    versions = []

    # Common OpenFOAM version commands
    version_commands = [
        ("openfoam", "OpenFOAM"),
        ("openfoam2306", "OpenFOAM-v2306"),
        ("openfoam2212", "OpenFOAM-v2212"),
        ("openfoam2112", "OpenFOAM-v2112"),
        ("openfoam10", "OpenFOAM-10"),
        ("openfoam9", "OpenFOAM-9"),
        ("openfoam8", "OpenFOAM-8"),
    ]

    for cmd, name in version_commands:
        try:
            result = subprocess.run(
                [cmd, "--version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                versions.append({
                    "command": cmd,
                    "name": name,
                    "version_string": result.stdout.strip() or name,
                    "available": True
                })
        except (FileNotFoundError, subprocess.TimeoutExpired):
            versions.append({
                "command": cmd,
                "name": name,
                "version_string": name,
                "available": False
            })

    return versions


@pytest.fixture
def mock_openfoam_env(test_workspace: Path):
    """Create a mock OpenFOAM environment for testing."""
    import os

    foam_dir = test_workspace / "mock_openfoam"
    foam_dir.mkdir(exist_ok=True)

    # Create minimal mock structure
    (foam_dir / "etc").mkdir(exist_ok=True)
    (foam_dir / "bin").mkdir(exist_ok=True)
    (foam_dir / "platforms").mkdir(exist_ok=True)

    # Mock environment variables
    env = os.environ.copy()
    env.update({
        "WM_PROJECT": "OpenFOAM",
        "WM_PROJECT_VERSION": "mock-test",
        "FOAM_INST_DIR": str(foam_dir.parent),
        "FOAM_RUN": str(test_workspace / "runs"),
    })

    return env, foam_dir


# =============================================================================
# Performance Testing Fixtures
# =============================================================================

@pytest.fixture
def performance_metrics():
    """Collect performance metrics during tests."""
    import time
    from contextlib import contextmanager

    class MetricsCollector:
        def __init__(self):
            self.metrics = {}

        @contextmanager
        def measure(self, name: str):
            """Context manager to measure execution time."""
            start = time.perf_counter()
            start_memory = self._get_memory_usage()

            yield

            end = time.perf_counter()
            end_memory = self._get_memory_usage()

            self.metrics[name] = {
                "duration_ms": (end - start) * 1000,
                "memory_delta_mb": end_memory - start_memory,
            }

        def _get_memory_usage(self) -> float:
            """Get current memory usage in MB."""
            try:
                import psutil
                import os
                process = psutil.Process(os.getpid())
                return process.memory_info().rss / 1024 / 1024
            except ImportError:
                return 0.0

        def get_metrics(self) -> dict:
            """Return collected metrics."""
            return self.metrics.copy()

        def assert_within(self, name: str, max_duration_ms: float, max_memory_mb: float = None):
            """Assert metrics are within bounds."""
            if name not in self.metrics:
                raise pytest.UsageError(f"No metrics collected for '{name}'")

            metrics = self.metrics[name]

            if metrics["duration_ms"] > max_duration_ms:
                raise AssertionError(
                    f"{name} took {metrics['duration_ms']:.2f}ms, "
                    f"exceeded limit of {max_duration_ms}ms"
                )

            if max_memory_mb and metrics["memory_delta_mb"] > max_memory_mb:
                raise AssertionError(
                    f"{name} used {metrics['memory_delta_mb']:.2f}MB, "
                    f"exceeded limit of {max_memory_mb}MB"
                )

    return MetricsCollector()


# =============================================================================
# Concurrency Testing Fixtures
# =============================================================================

@pytest.fixture
def concurrent_test_config():
    """Configuration for concurrent testing."""
    return {
        "num_concurrent_cases": 5,
        "num_concurrent_operations": 10,
        "max_wait_time": 30.0,
        "expected_consistency": True,
    }


@pytest_asyncio.fixture
async def concurrent_scenarios(integration_project, concurrent_test_config):
    """Create test scenarios for concurrent operations."""
    from core.domain.models import Case
    import uuid

    scenarios = []
    for i in range(concurrent_test_config["num_concurrent_cases"]):
        case = Case(
            project_id=integration_project.id,
            name=f"Concurrent Test Case {i}",
            status="uploaded",
        )
        scenarios.append({
            "case": case,
            "case_id": f"concurrent-{uuid.uuid4().hex[:8]}",
            "operations": ["quality_check", "heal", "mesh", "generate"],
        })

    return scenarios


# =============================================================================
# Error Injection Fixtures
# =============================================================================

@pytest.fixture
def error_injector():
    """Inject errors for testing error handling."""
    class ErrorInjector:
        def __init__(self):
            self.injected_errors = {}

        def should_fail(self, operation: str) -> bool:
            """Check if operation should fail."""
            return self.injected_errors.get(operation, False)

        def inject_failure(self, operation: str, should_fail: bool = True):
            """Configure operation to fail."""
            self.injected_errors[operation] = should_fail

        def clear(self):
            """Clear all injected errors."""
            self.injected_errors.clear()

        @contextmanager
        def inject_at(self, operation: str, error: Exception = None):
            """Context manager to inject error at specific point."""
            if error is None:
                error = CFDWorkbenchError(
                    f"Injected failure at {operation}",
                    category=ErrorCategory.INFRASTRUCTURE,
                )

            original_should_fail = self.injected_errors.get(operation, False)
            self.injected_errors[operation] = True

            try:
                yield
            finally:
                self.injected_errors[operation] = original_should_fail

    return ErrorInjector()


# =============================================================================
# Test Data Fixtures
# =============================================================================

@pytest.fixture
def workflow_test_data():
    """Test data for workflow tests."""
    return {
        "cfd_cases": [
            {
                "name": "External Flow - Airfoil",
                "type": "external",
                "solver": "simpleFoam",
                "turbulence": "kOmegaSST",
                "expected_mesh_size": 50000,
            },
            {
                "name": "Internal Flow - Pipe",
                "type": "internal",
                "solver": "pimpleFoam",
                "turbulence": "kEpsilon",
                "expected_mesh_size": 30000,
            },
        ],
        "mesh_parameters": {
            " refinement_levels": 3,
            "min_cell_size": 0.001,
            "max_cell_size": 0.1,
            "boundary_layer": True,
            "layers": 5,
        },
        "solver_settings": {
            "max_iterations": 100,
            "tolerance": 1e-6,
            "write_interval": 10,
        },
    }


# =============================================================================
# API Testing Fixtures
# =============================================================================

@pytest_asyncio.fixture
async def test_api_client():
    """Create a test API client."""
    from fastapi.testclient import TestClient
    from main import app

    # This would be the actual FastAPI app
    # For now, return a mock
    client = MagicMock()

    async def mock_get(*args, **kwargs):
        response = AsyncMock()
        response.status_code = 200
        response.json.return_value = {"status": "ok"}
        return response

    client.get = mock_get
    client.post = mock_get

    return client
