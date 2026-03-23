"""Upload page for the Step 1 Streamlit UI."""

from pathlib import Path

import streamlit as st
from sqlalchemy.orm import Session

from core.domain.enums import ArtifactType, EventType
from core.domain.models import Artifact, Case, CaseEvent, Project
from core.storage.database import get_db_sync
from core.storage.paths import get_path_manager
from core.utils.logging import get_logger

logger = get_logger(__name__)
ALLOWED_SUFFIXES = {".step", ".stp", ".iges", ".igs", ".brep"}


def show_upload_page() -> None:
    """Display the CAD upload form."""
    st.header("Upload CAD File")
    st.info("Supported formats: STEP, IGES, BREP")

    db = get_db_sync()
    try:
        projects = db.query(Project).order_by(Project.name).all()
        if not projects:
            st.warning("No projects found. Create a project first.")
            return

        with st.form("upload_form"):
            col1, col2 = st.columns(2)
            with col1:
                project_options = {project.name: project.id for project in projects}
                selected_project_name = st.selectbox("Project*", list(project_options.keys()))
                project_id = project_options[selected_project_name]
                case_name = st.text_input("Case Name*", placeholder="Wing baseline")
            with col2:
                sim_type = st.selectbox("Simulation Type", ["", "external_flow", "internal_flow"])
                solver = st.selectbox("Solver", ["", "simpleFoam", "pimpleFoam"])

            uploaded_file = st.file_uploader(
                "CAD File*",
                type=["step", "stp", "iges", "igs", "brep"],
            )
            submitted = st.form_submit_button("Upload and Create Case", type="primary")

            if submitted:
                if not case_name.strip():
                    st.error("Case name is required")
                elif uploaded_file is None:
                    st.error("CAD file is required")
                else:
                    upload_case(
                        db=db,
                        project_id=project_id,
                        case_name=case_name.strip(),
                        uploaded_file=uploaded_file,
                        sim_type=sim_type or None,
                        solver=solver or None,
                    )
    except Exception as exc:  # pragma: no cover - UI path
        logger.exception("Upload page failed")
        st.error(f"Upload page failed: {exc}")
    finally:
        db.close()


def upload_case(
    db: Session,
    project_id: int,
    case_name: str,
    uploaded_file,
    sim_type: str | None = None,
    solver: str | None = None,
) -> None:
    """Create a case, persist the input file, and record the first artifact/event."""
    try:
        filename = uploaded_file.name
        suffix = Path(filename).suffix.lower()
        file_bytes = uploaded_file.getvalue()
        file_size = len(file_bytes)

        if suffix not in ALLOWED_SUFFIXES:
            st.error(f"Unsupported file type: {suffix}")
            return
        if file_size == 0:
            st.error("Uploaded file is empty")
            return

        case = Case(
            project_id=project_id,
            name=case_name,
            simulation_type=sim_type,
            solver=solver,
            status="uploaded",
            input_file_name=filename,
        )
        db.add(case)
        db.flush()

        path_manager = get_path_manager()
        case_dir = path_manager.get_case_dir(project_id, case.id)
        input_path = path_manager.get_case_input_path(project_id, case.id, filename)
        input_path.write_bytes(file_bytes)

        case.workspace_path = str(case_dir)
        case.input_file_path = str(input_path)

        artifact = Artifact(
            case_id=case.id,
            artifact_type=ArtifactType.INPUT_FILE.value,
            relative_path=f"input/{filename}",
            size_bytes=file_size,
            metadata_json={"filename": filename},
        )
        event = CaseEvent(
            case_id=case.id,
            event_type=EventType.UPLOAD_COMPLETED.value,
            message=f"File uploaded: {filename}",
            metadata_json={"file_size_bytes": file_size},
        )
        db.add(artifact)
        db.add(event)
        db.commit()
        db.refresh(case)

        logger.info(f"Created case {case.id} from upload {filename}")
        st.success(f"Case '{case.name}' created")
        st.write(f"Workspace: {case.workspace_path}")
    except Exception as exc:  # pragma: no cover - UI path
        db.rollback()
        logger.exception("Failed to upload case")
        st.error(f"Failed to create case: {exc}")
