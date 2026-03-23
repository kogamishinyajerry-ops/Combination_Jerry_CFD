"""
Pytest configuration and fixtures for CAD Quality Gate tests.
"""

import sys
from pathlib import Path
from typing import Generator

import pytest
from sqlalchemy.orm import Session

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.storage.database import get_session_factory, init_db
from core.domain.models import Base, Project, Case
from core.storage.paths import get_path_manager


@pytest.fixture(scope="session")
def test_db_path(tmp_path_factory):
    """Create a temporary database for testing."""
    tmp_dir = tmp_path_factory.mktemp("cfd_quality_test")
    return tmp_dir / "test.db"


@pytest.fixture(scope="function")
def db_session(test_db_path) -> Generator[Session, None, None]:
    """Create a fresh database session for each test."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(
        f"sqlite:///{test_db_path}",
        connect_args={"check_same_thread": False},
    )

    Base.metadata.create_all(bind=engine)

    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()

    yield session

    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def sample_project(db_session: Session) -> Project:
    """Create a sample project for testing."""
    project = Project(
        name="Test Project",
        description="A project for quality gate testing",
    )
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)
    return project


@pytest.fixture
def sample_case(db_session: Session, sample_project: Project) -> Case:
    """Create a sample case with a test CAD file."""
    case = Case(
        project_id=sample_project.id,
        name="Test Case",
        status="uploaded",
        input_file_name="test_box.step",
    )
    db_session.add(case)
    db_session.commit()
    db_session.refresh(case)

    # Create workspace and copy test file
    path_manager = get_path_manager()
    case_dir = path_manager.get_case_dir(sample_project.id, case.id)
    case_dir.mkdir(parents=True, exist_ok=True)

    # Copy test fixture if available
    fixture_path = Path(__file__).parent / "fixtures" / "test_box.step"
    if fixture_path.exists():
        import shutil
        input_path = path_manager.get_case_input_path(
            sample_project.id, case.id, "test_box.step"
        )
        shutil.copy(fixture_path, input_path)
        case.input_file_path = str(input_path)
        db_session.commit()

    return case


@pytest.fixture
def mock_shape():
    """
    Create a mock OCCT shape for testing.

    This fixture allows tests to run without actual CAD files.
    """
    try:
        from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox
        # Create a simple box
        shape = BRepPrimAPI_MakeBox(10, 10, 10).Shape()
        return shape
    except ImportError:
        pytest.skip("pythonocc-core not available")


@pytest.fixture
def detector_config():
    """Default detector configuration for testing."""
    from services.cad_quality_gate.schemas import DetectorConfig, QualityGateConfig

    return QualityGateConfig(
        detectors={
            "non_manifold_detector": DetectorConfig(enabled=True),
            "open_edges_detector": DetectorConfig(enabled=True),
            "small_faces_detector": DetectorConfig(
                thresholds={
                    "min_face_area": 1e-6,
                    "tiny_face_threshold": 1e-9,
                }
            ),
            "duplicate_detector": DetectorConfig(enabled=True),
            "fluid_domain_gate": DetectorConfig(enabled=True),
        }
    )


# Test fixture file paths
TEST_FIXTURES_DIR = Path(__file__).parent / "fixtures"


def get_fixture_path(name: str) -> Path:
    """Get the path to a test fixture file."""
    return TEST_FIXTURES_DIR / name
