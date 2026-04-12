"""
Pytest configuration and fixtures for CFD-AI Workbench tests.
"""

import sys
import asyncio
from pathlib import Path
from typing import Generator

import pytest
import pytest_asyncio
from sqlalchemy.orm import Session

# Configure pytest-asyncio
pytest_plugins = ("pytest_asyncio",)


@pytest.fixture(scope="session")
def event_loop_policy():
    """Create event loop policy for async tests."""
    return asyncio.DefaultEventLoopPolicy()


@pytest.fixture
def event_loop():
    """Create an event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.storage.database import get_session_factory, init_db
from core.domain.models import Project, Case
from core.storage.paths import get_path_manager


@pytest.fixture(scope="session")
def test_db_path(tmp_path_factory):
    """Create a temporary database for testing."""
    tmp_dir = tmp_path_factory.mktemp("cfd_ai_test")
    return tmp_dir / "test.db"


@pytest.fixture(scope="session")
def test_engine(test_db_path):
    """Create a test database engine."""
    from sqlalchemy import create_engine

    engine = create_engine(
        f"sqlite:///{test_db_path}",
        connect_args={"check_same_thread": False},
    )
    return engine


@pytest.fixture(scope="function")
def db_session(test_engine) -> Generator[Session, None, None]:
    """Create a fresh database session for each test."""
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
def sample_project(db_session: Session) -> Project:
    """Create a sample project for testing."""
    project = Project(
        name="Test Project",
        description="A project for testing",
    )
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)
    return project


@pytest.fixture
def sample_case(db_session: Session, sample_project: Project) -> Case:
    """Create a sample case for testing."""
    case = Case(
        project_id=sample_project.id,
        name="Test Case",
        status="uploaded",
    )
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)
    return case


# =============================================================================
# P2-M2B: Enhanced Database Fixtures
# =============================================================================

@pytest.fixture
def project_with_multiple_cases(db_session: Session) -> tuple[Project, list[Case]]:
    """Create a project with multiple cases in different states."""
    from core.domain.enums import CaseStatus
    import datetime

    project = Project(
        name=f"Multi-Case Project {datetime.datetime.now().timestamp()}",
        description="Project with multiple cases for integration testing",
    )
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    cases = []
    statuses = [
        CaseStatus.UPLOADED,
        CaseStatus.CAD_CHECKED,
        CaseStatus.HEALED,
        CaseStatus.DOMAIN_READY,
        CaseStatus.MESHED,
    ]

    for i, status in enumerate(statuses):
        case = Case(
            project_id=project.id,
            name=f"Test Case {i+1} - {status.value}",
            status=status.value,
        )
        db_session.add(case)
        db_session.commit()
        db_session.refresh(case)
        cases.append(case)

    return project, cases


@pytest.fixture
def case_with_artifacts(db_session: Session, sample_case: Case) -> tuple[Case, list]:
    """Create a case with pre-existing artifacts."""
    from core.domain.models import Artifact
    from core.domain.enums import ArtifactType, ArtifactStatus
    import datetime

    artifact_types = [
        ArtifactType.QUALITY_REPORT,
        ArtifactType.HEALING_REPORT,
        ArtifactType.MESH_REPORT,
    ]

    artifacts = []
    for artifact_type in artifact_types:
        artifact = Artifact(
            case_id=sample_case.id,
            artifact_type=artifact_type.value,
            status=ArtifactStatus.COMPLETED.value,
            relative_path=f"artifacts/{artifact_type.value}.json",
            file_path=f"/tmp/artifacts/{artifact_type.value}.json",
            created_at=datetime.datetime.utcnow(),
        )
        db_session.add(artifact)
        db_session.commit()
        db_session.refresh(artifact)
        artifacts.append(artifact)

    return sample_case, artifacts


@pytest.fixture
def case_in_running_state(db_session: Session, sample_project: Project) -> Case:
    """Create a case in running state for runner tests."""
    from core.domain.enums import CaseStatus

    case = Case(
        project_id=sample_project.id,
        name="Running Case",
        status=CaseStatus.RUNNING.value,
    )
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)
    return case


@pytest.fixture
def case_with_run_history(db_session: Session, sample_project: Project) -> tuple[Case, list]:
    """Create a case with run history for history tracking tests."""
    from core.domain.enums import CaseStatus
    from core.domain.models import Artifact, CaseEvent
    from core.domain.enums import ArtifactType, EventType
    import datetime

    case = Case(
        project_id=sample_project.id,
        name="Case with History",
        status=CaseStatus.REVIEWED.value,
    )
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    # Create events for run history
    events = []
    for i in range(3):
        event = CaseEvent(
            case_id=case.id,
            event_type=EventType.RUN_COMPLETED.value,
            message=f"Run {i+1} completed",
            created_at=datetime.datetime.utcnow() - datetime.timedelta(hours=i),
        )
        db_session.add(event)
        db_session.commit()
        db_session.refresh(event)
        events.append(event)

    # Create artifacts for run
    artifacts = []
    for artifact_type in [ArtifactType.RUN_SESSION, ArtifactType.RESIDUAL_SUMMARY]:
        artifact = Artifact(
            case_id=case.id,
            artifact_type=artifact_type.value,
            status="completed",
            relative_path=f"artifacts/runs/{artifact_type.value}.json",
        )
        db_session.add(artifact)
        db_session.commit()
        db_session.refresh(artifact)
        artifacts.append(artifact)

    return case, events, artifacts
