"""Case detail page for Streamlit.

Shows quality, healing, domain, mesh, and case generator sections for Step 5.
"""

from typing import Any

import requests
import streamlit as st

from apps.web.components import (
    render_case_generator_section,
    render_domain_section,
    render_healing_section,
    render_issue_table,
    render_mesh_section,
    render_quality_summary,
    render_runner_section,
    render_reviewer_section,
)
from configs.settings import get_settings
from core.domain.models import Case
from core.storage.database import get_db_sync
from core.utils.logging import get_logger

logger = get_logger(__name__)


def show_case_detail_page(case_id: int) -> None:
    st.header(f"Case Details #{case_id}")

    db = get_db_sync()
    try:
        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            st.error(f"Case {case_id} not found")
            return

        col1, col2, col3 = st.columns(3)
        with col1:
            st.write(f"**ID:** {case.id}")
            st.write(f"**Name:** {case.name}")
            st.write(f"**Project:** {case.project.name}")
        with col2:
            st.write(f"**Status:** {case.status}")
            st.write(f"**Created:** {case.created_at.strftime('%Y-%m-%d %H:%M')}")
            st.write(f"**Updated:** {case.updated_at.strftime('%Y-%m-%d %H:%M')}")
        with col3:
            st.write(f"**Input:** {case.input_file_name or '-'}")
            st.write(f"**Type:** {case.simulation_type or '-'}")
            st.write(f"**Solver:** {case.solver or '-'}")

        st.divider()
        show_quality_section(case)
        st.divider()
        show_healing_block(case)
        st.divider()
        show_domain_block(case)
        st.divider()
        show_mesh_block(case)
        st.divider()
        show_case_generator_block(case)
        st.divider()
        show_runner_block(case)
        st.divider()
        show_reviewer_block(case)

        st.divider()
        show_residual_block(case)

        if case.events:
            st.divider()
            st.subheader("Event Timeline")
            for event in sorted(case.events, key=lambda item: item.created_at):
                timestamp = event.created_at.strftime('%Y-%m-%d %H:%M:%S')
                st.caption(f"{timestamp} | {event.event_type} | {event.message}")

        if case.artifacts:
            st.divider()
            st.subheader("Artifacts")
            for artifact in case.artifacts:
                with st.expander(f"{artifact.artifact_type} - {artifact.relative_path or artifact.file_path}"):
                    st.write(f"**Created:** {artifact.created_at}")
                    if artifact.file_path:
                        st.write(f"**File:** {artifact.file_path}")
                    if artifact.metadata_json:
                        st.json(artifact.metadata_json)
    except Exception as exc:  # pragma: no cover
        logger.exception("Failed to load case detail")
        st.error(f"Failed to load case: {exc}")
    finally:
        db.close()


def show_quality_section(case: Case) -> None:
    st.subheader("CAD Quality Gate v1")
    api_url = get_api_url()
    summary = fetch_json(f"{api_url}/quality/cases/{case.id}/report/summary")
    if summary is None:
        st.info("Quality summary unavailable. Start the API server and run the check.")
        return
    render_quality_summary(summary)
    if summary.get("has_report"):
        issues_payload = fetch_json(f"{api_url}/quality/cases/{case.id}/report/issues")
        if issues_payload:
            with st.expander("Issue Table", expanded=False):
                render_issue_table(issues_payload)


def show_healing_block(case: Case) -> None:
    st.subheader("Geometry Healing")
    render_healing_section(case.id, get_api_url())


def show_domain_block(case: Case) -> None:
    st.subheader("Domain Builder")
    render_domain_section(case.id, get_api_url())


def show_mesh_block(case: Case) -> None:
    st.subheader("Mesh Builder")
    render_mesh_section(case.id, get_api_url())


def show_case_generator_block(case: Case) -> None:
    st.subheader("OpenFOAM Case Generator")
    render_case_generator_section(case.id, get_api_url())


def show_runner_block(case: Case) -> None:
    st.subheader("Runner")
    render_runner_section(case.id, get_api_url())


def show_reviewer_block(case: Case) -> None:
    st.subheader("Reviewer")
    render_reviewer_section(case.id, get_api_url())


def show_residual_block(case: Case) -> None:
    st.subheader("Residuals")
    import requests

    api_url = get_api_url()
    try:
        response = requests.get(f"{api_url}/runner/cases/{case.id}/run-session", timeout=10)
        if response.status_code == 200:
            session = response.json()
            session_id = session.get("session_id")
            if session_id:
                residual_response = requests.get(
                    f"{api_url}/runner/cases/{case.id}/residual-summary",
                    params={"session_id": session_id},
                    timeout=10,
                )
                if residual_response.status_code == 200:
                    from apps.web.components.runner_summary import render_residual_summary
                    render_residual_summary(residual_response.json())
                else:
                    st.info("No residual data available for this session.")
            else:
                st.info("No session ID found.")
        else:
            st.info("No run sessions found. Run a solver first.")
    except Exception as exc:
        st.warning(f"Could not load residual data: {exc}")


def get_api_url() -> str:
    settings = get_settings()
    return f"http://{settings.api_host}:{settings.api_port}{settings.api_prefix}"


def fetch_json(url: str) -> dict[str, Any] | None:
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return None
        return response.json()
    except Exception:  # pragma: no cover
        return None
