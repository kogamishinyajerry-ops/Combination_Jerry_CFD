"""Cases page for the Step 1 Streamlit UI."""

import streamlit as st

from core.domain.models import Case, Project
from core.storage.database import get_db_sync
from core.utils.logging import get_logger

logger = get_logger(__name__)

STATUS_COLORS = {
    "uploaded": "#f59e0b",
    "cad_checked": "#10b981",
    "healed": "#10b981",
    "domain_ready": "#10b981",
    "meshed": "#10b981",
    "case_generated": "#10b981",
    "running": "#2563eb",
    "reviewed": "#7c3aed",
    "completed": "#15803d",
    "failed": "#dc2626",
}


def show_cases_page() -> None:
    """Display the case list and recent timeline."""
    st.header("Cases")

    with st.sidebar:
        st.subheader("Filters")
        filter_db = get_db_sync()
        try:
            projects = filter_db.query(Project).order_by(Project.name).all()
        finally:
            filter_db.close()

        project_options = {"All Projects": None}
        project_options.update({project.name: project.id for project in projects})
        selected_project_name = st.selectbox("Project", list(project_options.keys()))
        selected_project_id = project_options[selected_project_name]

        status_options = [
            "All Statuses",
            "uploaded",
            "cad_checked",
            "healed",
            "domain_ready",
            "meshed",
            "case_generated",
            "running",
            "reviewed",
            "completed",
            "failed",
        ]
        selected_status = st.selectbox("Status", status_options)

    db = get_db_sync()
    try:
        query = db.query(Case).join(Project)
        if selected_project_id is not None:
            query = query.filter(Case.project_id == selected_project_id)
        if selected_status != "All Statuses":
            query = query.filter(Case.status == selected_status)

        cases = query.order_by(Case.created_at.desc()).limit(100).all()
        if not cases:
            st.info("No cases found.")
            return

        st.subheader(f"Found {len(cases)} case(s)")
        for case in cases:
            display_case(case)
    except Exception as exc:  # pragma: no cover - UI path
        logger.exception("Failed to load cases")
        st.error(f"Failed to load cases: {exc}")
    finally:
        db.close()


def display_case(case: Case) -> None:
    """Render a case card with timeline and artifact count."""
    color = STATUS_COLORS.get(case.status, "#6b7280")
    header = f"{case.name} | {case.project.name} | {case.status}"

    with st.expander(header, expanded=False):
        col1, col2, col3 = st.columns(3)
        with col1:
            st.write(f"ID: {case.id}")
            st.write(f"Created: {case.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
            st.write(f"Updated: {case.updated_at.strftime('%Y-%m-%d %H:%M:%S')}")
        with col2:
            st.write(f"Input file: {case.input_file_name or '-'}")
            st.write(f"Simulation type: {case.simulation_type or '-'}")
            st.write(f"Solver: {case.solver or '-'}")
        with col3:
            st.markdown(
                f"<span style='color:{color};font-weight:600'>Status: {case.status}</span>",
                unsafe_allow_html=True,
            )
            st.write(f"Artifacts: {len(case.artifacts)}")
            st.write(f"Events: {len(case.events)}")
            if case.failure_reason:
                st.error(case.failure_reason)

        # View details button
        st.divider()
        col1, col2 = st.columns([1, 3])
        with col1:
            if st.button("View Details", key=f"detail_{case.id}"):
                st.session_state["page"] = "Case Detail"
                st.session_state["selected_case_id"] = case.id
                st.rerun()

        if case.events:
            with col2:
                st.write("Timeline (recent)")
                for event in sorted(case.events, key=lambda item: item.created_at)[-3:]:
                    timestamp = event.created_at.strftime('%Y-%m-%d %H:%M:%S')
                    st.caption(f"{timestamp} | {event.event_type} | {event.message}")
