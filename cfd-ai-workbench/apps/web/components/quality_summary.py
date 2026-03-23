"""Reusable Streamlit components for quality summary cards."""

from typing import Any

import streamlit as st


def render_quality_summary(summary: dict[str, Any]) -> None:
    """Render a compact quality summary card."""
    if not summary.get("has_report"):
        st.info(summary.get("message", "No quality report available."))
        return

    status_col, gate_col = st.columns(2)
    with status_col:
        if summary.get("readiness"):
            st.success("Ready for fluid domain extraction")
        else:
            st.error("Not ready for fluid domain extraction")
    with gate_col:
        if summary.get("gate_passed"):
            st.success("Quality gate passed")
        else:
            st.warning("Quality gate not passed")

    metric1, metric2, metric3 = st.columns(3)
    metric1.metric("Issues", summary.get("issue_count") or summary.get("total_issues") or 0)
    metric2.metric("Readiness", "Yes" if summary.get("readiness") else "No")
    metric3.metric("Gate", "Pass" if summary.get("gate_passed") else "Hold")
