"""Healing summary components."""

from typing import Any

import streamlit as st


def render_healing_summary(summary: dict[str, Any]) -> None:
    if not summary:
        st.info("No healing summary available.")
        return
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Actions Run", summary.get("actions_run", 0))
    col2.metric("Success", summary.get("success_count", 0))
    col3.metric("Failed", summary.get("failed_count", 0))
    col4.metric("Stability", summary.get("geometry_stability", "unknown"))
    if summary.get("residual_readiness"):
        st.success("Geometry is ready for domain building")
    else:
        st.warning("Geometry has blocking issues for domain building")
        for item in summary.get("blocking_failures", []):
            st.write(f"- {item}")


def render_healing_actions(actions: list[dict[str, Any]]) -> None:
    if not actions:
        st.caption("No healing actions recorded.")
        return
    for action in actions:
        title = action.get("action_type", "unknown")
        with st.expander(title, expanded=False):
            st.write(action.get("message", ""))
            if action.get("before_metrics"):
                st.json(action["before_metrics"])
            if action.get("after_metrics"):
                st.json(action["after_metrics"])
            if action.get("error_details"):
                st.error(action["error_details"])


def render_healing_section(case_id: int, api_url: str) -> None:
    col1, _ = st.columns([1, 2])
    with col1:
        if st.button("Run Healing", type="primary", key=f"heal_{case_id}"):
            try:
                import requests

                response = requests.post(
                    f"{api_url}/healing/cases/{case_id}/run",
                    json={"action_plan": None, "config": None},
                    timeout=120,
                )
                if response.status_code == 200:
                    st.success("Healing completed")
                    st.rerun()
                else:
                    st.error(response.text)
            except Exception as exc:
                st.error(f"Failed to run healing: {exc}")

    try:
        import requests

        response = requests.get(f"{api_url}/healing/cases/{case_id}/report", timeout=10)
        if response.status_code != 200:
            st.info("Healing report not available. Run healing first.")
            return
        report = response.json()
        render_healing_summary(report.get("summary", {}))
        with st.expander("Healing Actions", expanded=False):
            render_healing_actions(report.get("actions", []))
    except Exception:
        st.info("Healing report not available.")
