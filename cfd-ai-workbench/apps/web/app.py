"""Streamlit entry point for the Step 1 skeleton UI."""

import streamlit as st

from configs.settings import get_settings
from core.storage.database import configure_db
from core.utils.logging import get_logger

st.set_page_config(
    page_title="CFD-AI Workbench",
    page_icon="CFD",
    layout="wide",
    initial_sidebar_state="expanded",
)

settings = get_settings()
configure_db(settings.db_path)
logger = get_logger(__name__)


def main() -> None:
    """Render the main Streamlit application."""
    st.title(settings.app_name)
    st.caption(f"v{settings.app_version} | Local CFD Automation Workbench")

    # Check for case detail in session state
    if st.session_state.get("page") == "Case Detail":
        from apps.web.pages.case_detail import show_case_detail_page

        case_id = st.session_state.get("selected_case_id")
        if case_id:
            show_case_detail_page(case_id)

            # Back button
            if st.button("← Back to Cases"):
                st.session_state["page"] = "Cases"
                st.session_state.pop("selected_case_id", None)
                st.rerun()
        return

    with st.sidebar:
        st.header("Navigation")
        page = st.radio(
            "Select a page",
            ["Projects", "Cases", "Upload", "About"],
            label_visibility="collapsed",
        )
        st.divider()
        st.subheader("Workspace")
        st.code(str(settings.workspace_path))

    if page == "Projects":
        from apps.web.pages.projects import show_projects_page

        show_projects_page()
    elif page == "Cases":
        from apps.web.pages.cases import show_cases_page

        show_cases_page()
    elif page == "Upload":
        from apps.web.pages.upload import show_upload_page

        show_upload_page()
    else:
        show_about_page()


def show_about_page() -> None:
    """Display the about page."""
    st.header("About CFD-AI Workbench")
    st.markdown(
        """
### Overview

CFD-AI Workbench is a local automation platform for Computational Fluid Dynamics
simulations. Step 1 only builds the repository skeleton and traceable workflow shell.

### Available in Step 1

- Project management
- Case creation with CAD upload
- SQLite persistence for project, case, artifact, and event
- Workspace file storage
- Case list with status and event timeline

### Deferred after Step 1

- CAD quality checking
- Geometry healing
- Mesh generation
- OpenFOAM case generation and running
- Result post-processing

### Technical Stack

- Backend: FastAPI + SQLAlchemy + SQLite
- Frontend: Streamlit
- Workspace: local filesystem under `workspace/`
        """
    )


if __name__ == "__main__":
    main()
