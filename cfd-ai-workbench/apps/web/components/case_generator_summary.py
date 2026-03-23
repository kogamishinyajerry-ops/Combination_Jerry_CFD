"""Case generator summary components."""

from typing import Any

import streamlit as st


def render_case_plan_summary(plan: dict[str, Any]) -> None:
    if not plan:
        st.info("No case plan available.")
        return
    col1, col2, col3 = st.columns(3)
    col1.metric("Case Type", str(plan.get("case_type", "unknown")))
    col2.metric("Solver", str(plan.get("solver", "unknown")))
    col3.metric("BC Count", len(plan.get("boundary_conditions", [])))
    for warning in plan.get("warnings", []):
        st.write(f"- {warning}")


def render_case_generation_summary(report: dict[str, Any]) -> None:
    if not report:
        st.info("No case generation report available.")
        return
    summary = report.get("summary", {})
    col1, col2, col3 = st.columns(3)
    col1.metric("Success", str(summary.get("success", False)))
    col2.metric("Files", len(summary.get("files_generated", [])))
    col3.metric("Ready", str(summary.get("solver_readiness_result", False)))
    if summary.get("blocking_reason"):
        st.warning(summary["blocking_reason"])


def render_solver_readiness(readiness: dict[str, Any]) -> None:
    if not readiness:
        st.caption("No solver readiness available.")
        return
    payload = readiness.get("readiness") or readiness
    if payload.get("solver_ready"):
        st.success("Solver readiness passed")
    else:
        st.warning("Solver readiness not complete")
    for item in payload.get("configuration_warnings", []) + payload.get("blocking_reasons", []) + payload.get("missing_required_files", []):
        st.write(f"- {item}")


def render_boundary_mapping(mapping: dict[str, Any]) -> None:
    if not mapping:
        st.caption("No boundary mapping report available.")
        return
    mappings = mapping.get("mappings") or []
    if not mappings:
        st.caption("Boundary mapping report is empty.")
        return
    st.dataframe(mappings, use_container_width=True, hide_index=True)


def render_case_generator_section(case_id: int, api_url: str) -> None:
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Create Case Plan", type="primary", key=f"plan_{case_id}"):
            try:
                import requests

                response = requests.post(
                    f"{api_url}/case-generator/cases/{case_id}/plan",
                    json={"case_id": case_id, "user_overrides": None},
                    timeout=120,
                )
                if response.status_code == 200:
                    st.success("Case plan created")
                    st.rerun()
                else:
                    st.error(response.text)
            except Exception as exc:
                st.error(f"Failed to create case plan: {exc}")
    with col2:
        if st.button("Generate OpenFOAM Case", type="primary", key=f"foam_{case_id}"):
            try:
                import requests

                response = requests.post(
                    f"{api_url}/case-generator/cases/{case_id}/generate",
                    json={"case_id": case_id},
                    timeout=120,
                )
                if response.status_code == 200:
                    st.success("OpenFOAM case generated")
                    st.rerun()
                else:
                    st.error(response.text)
            except Exception as exc:
                st.error(f"Failed to generate case: {exc}")

    try:
        import requests

        plan_response = requests.get(f"{api_url}/case-generator/cases/{case_id}/plan", timeout=10)
        if plan_response.status_code == 200:
            render_case_plan_summary(plan_response.json())
        else:
            st.info("Case plan not available. Create a plan first.")
            return

        report_response = requests.get(f"{api_url}/case-generator/cases/{case_id}/report", timeout=10)
        if report_response.status_code == 200:
            with st.expander("Case Generation Report", expanded=False):
                render_case_generation_summary(report_response.json())

        readiness_response = requests.get(f"{api_url}/case-generator/cases/{case_id}/solver-readiness", timeout=10)
        if readiness_response.status_code == 200:
            with st.expander("Solver Readiness", expanded=False):
                render_solver_readiness(readiness_response.json())

        mapping_response = requests.get(f"{api_url}/case-generator/cases/{case_id}/boundary-mapping", timeout=10)
        if mapping_response.status_code == 200:
            with st.expander("Boundary Mapping", expanded=False):
                render_boundary_mapping(mapping_response.json())
    except Exception:
        st.info("Case generator data not available.")
