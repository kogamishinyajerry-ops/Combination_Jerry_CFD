"""Projects page for the Step 1 Streamlit UI."""

import streamlit as st

from core.domain.models import Project
from core.storage.database import get_db_sync
from core.utils.logging import get_logger

logger = get_logger(__name__)


STATUS_LABELS = {
    "uploaded": "Uploaded",
    "cad_checked": "CAD Checked",
    "healed": "Healed",
    "domain_ready": "Domain Ready",
    "meshed": "Meshed",
    "case_generated": "Case Generated",
    "running": "Running",
    "reviewed": "Reviewed",
    "completed": "Completed",
    "failed": "Failed",
}


def show_projects_page() -> None:
    """Display the projects page."""
    st.header("Projects")
    col1, col2 = st.columns([1, 2])

    with col1:
        st.subheader("Create Project")
        with st.form("create_project_form"):
            name = st.text_input("Project Name*", placeholder="External Flow - Wing")
            description = st.text_area("Description", height=100)
            submitted = st.form_submit_button("Create", type="primary")

            if submitted:
                if not name.strip():
                    st.error("Project name is required")
                else:
                    create_project(name.strip(), description.strip() or None)

    with col2:
        st.subheader("Project List")
        list_projects()


def create_project(name: str, description: str | None) -> None:
    """Persist a new project."""
    db = get_db_sync()
    try:
        existing = db.query(Project).filter(Project.name == name).first()
        if existing:
            st.error(f"Project '{name}' already exists")
            return

        project = Project(name=name, description=description)
        db.add(project)
        db.commit()
        db.refresh(project)
        logger.info("Created project %s (%s)", project.name, project.id)
        st.success(f"Project '{name}' created")
        st.rerun()
    except Exception as exc:  # pragma: no cover - UI path
        db.rollback()
        logger.exception("Failed to create project")
        st.error(f"Failed to create project: {exc}")
    finally:
        db.close()


def list_projects() -> None:
    """Display all projects with recent cases."""
    db = get_db_sync()
    try:
        projects = db.query(Project).order_by(Project.created_at.desc()).limit(50).all()
        if not projects:
            st.info("No projects yet.")
            return

        for project in projects:
            title = f"{project.name} ({len(project.cases)} cases)"
            with st.expander(title, expanded=False):
                st.write(f"ID: {project.id}")
                st.write(f"Created: {project.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
                if project.description:
                    st.write(project.description)

                if project.cases:
                    st.divider()
                    st.write("Recent cases")
                    for case in project.cases[:5]:
                        label = STATUS_LABELS.get(case.status, case.status)
                        st.write(f"- {case.name} | {label}")
    except Exception as exc:  # pragma: no cover - UI path
        logger.exception("Failed to load projects")
        st.error(f"Failed to load projects: {exc}")
    finally:
        db.close()
