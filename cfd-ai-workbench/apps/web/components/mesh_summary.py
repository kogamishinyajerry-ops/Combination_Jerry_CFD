"""Mesh summary components."""

from typing import Any

import streamlit as st


def render_mesh_summary(summary: dict[str, Any]) -> None:
    if not summary:
        st.info("No mesh summary available.")
        return
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Build Mode", str(summary.get("build_mode", "unknown")))
    col2.metric("Status", str(summary.get("status", "unknown")))
    col3.metric("Elements", summary.get("element_count", 0))
    col4.metric("Patches", summary.get("patch_count", 0))
    if summary.get("quality_gate_result"):
        st.success("Mesh passed the Step 4 quality gate")
    else:
        st.warning(summary.get("blocking_reason", "Mesh quality gate not passed"))


def render_mesh_quality(payload: dict[str, Any]) -> None:
    if not payload:
        st.caption("No mesh quality payload available.")
        return
    quality_metrics = payload.get("quality_metrics") or {}
    readiness = payload.get("readiness") or {}
    col1, col2, col3 = st.columns(3)
    col1.metric("Nodes", quality_metrics.get("node_count", 0))
    col2.metric("Invalid Elements", quality_metrics.get("invalid_element_count", 0))
    col3.metric("Min Quality", quality_metrics.get("min_quality", 0.0))
    if readiness.get("warnings"):
        for warning in readiness["warnings"]:
            st.write(f"- {warning}")


def render_patch_map(patch_map: dict[str, Any]) -> None:
    if not patch_map or not patch_map.get("patches"):
        st.caption("No patch map available.")
        return
    st.dataframe(patch_map.get("patches", []), use_container_width=True, hide_index=True)


def render_mesh_section(case_id: int, api_url: str) -> None:
    col1, _ = st.columns([1, 2])
    with col1:
        build_mode = st.selectbox("Mesh Mode", ["gmsh", "snappy_fallback"], key=f"mesh_mode_{case_id}")
        if st.button("Build Mesh", type="primary", key=f"mesh_{case_id}"):
            try:
                import requests

                response = requests.post(
                    f"{api_url}/mesh/cases/{case_id}/build",
                    json={"build_mode": build_mode, "config": None},
                    timeout=120,
                )
                if response.status_code == 200:
                    st.success("Mesh build finished")
                    st.rerun()
                else:
                    st.error(response.text)
            except Exception as exc:
                st.error(f"Failed to build mesh: {exc}")

    try:
        import requests

        report_response = requests.get(f"{api_url}/mesh/cases/{case_id}/report", timeout=10)
        if report_response.status_code != 200:
            st.info("Mesh report not available. Build mesh first.")
            return
        report = report_response.json()
        render_mesh_summary(report.get("summary", {}))

        quality_response = requests.get(f"{api_url}/mesh/cases/{case_id}/quality", timeout=10)
        if quality_response.status_code == 200:
            with st.expander("Mesh Quality", expanded=False):
                render_mesh_quality(quality_response.json())

        patch_response = requests.get(f"{api_url}/mesh/cases/{case_id}/patch-map", timeout=10)
        if patch_response.status_code == 200:
            with st.expander("Patch Map", expanded=False):
                render_patch_map((patch_response.json() or {}).get("patch_map", {}))
    except Exception:
        st.info("Mesh report not available.")
