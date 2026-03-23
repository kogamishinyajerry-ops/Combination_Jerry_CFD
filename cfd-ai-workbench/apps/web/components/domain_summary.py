"""Domain summary components."""

from typing import Any

import streamlit as st


def render_domain_summary(summary: dict[str, Any]) -> None:
    if not summary:
        st.info("No domain summary available.")
        return
    col1, col2, col3 = st.columns(3)
    col1.metric("Build Mode", str(summary.get("build_mode", "unknown")))
    col2.metric("Boundaries", summary.get("boundary_candidate_count", 0))
    col3.metric("Regions", summary.get("region_count", 0))
    if summary.get("success"):
        st.success("Domain built successfully")
    else:
        st.warning(summary.get("blocking_reason", "Domain building not complete"))


def render_boundary_candidates(boundaries: list[dict[str, Any]]) -> None:
    if not boundaries:
        st.caption("No boundary candidates detected.")
        return
    st.dataframe(boundaries, use_container_width=True, hide_index=True)


def render_region_map(region_map: dict[str, Any]) -> None:
    if not region_map:
        st.caption("No region map available.")
        return
    st.json(region_map)


def render_domain_section(case_id: int, api_url: str) -> None:
    col1, _ = st.columns([1, 2])
    with col1:
        build_mode = st.selectbox("Build Mode", ["external_flow", "internal_flow"], key=f"mode_{case_id}")
        if st.button("Build Domain", type="primary", key=f"domain_{case_id}"):
            try:
                import requests

                response = requests.post(
                    f"{api_url}/domain/cases/{case_id}/build",
                    json={"build_mode": build_mode, "config": None},
                    timeout=120,
                )
                if response.status_code == 200:
                    st.success("Domain built")
                    st.rerun()
                else:
                    st.error(response.text)
            except Exception as exc:
                st.error(f"Failed to build domain: {exc}")

    try:
        import requests

        response = requests.get(f"{api_url}/domain/cases/{case_id}/report", timeout=10)
        if response.status_code != 200:
            st.info("Domain report not available. Build domain first.")
            return
        report = response.json()
        render_domain_summary(report.get("summary", {}))
        with st.expander("Boundary Candidates", expanded=False):
            render_boundary_candidates(report.get("boundary_candidates", []))
        with st.expander("Region Map", expanded=False):
            render_region_map(report.get("region_map", {}))
    except Exception:
        st.info("Domain report not available.")
