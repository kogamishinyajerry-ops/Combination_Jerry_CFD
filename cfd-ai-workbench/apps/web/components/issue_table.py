"""Reusable Streamlit issue table component."""

from typing import Any

import pandas as pd
import streamlit as st


TABLE_COLUMNS = [
    "severity",
    "issue_type",
    "detector_name",
    "message",
    "recommendation",
]


def render_issue_table(payload: dict[str, Any]) -> None:
    """Render the issue list in a compact table."""
    issues = payload.get("issues", [])
    if not issues:
        st.caption("No issues to display.")
        return

    frame = pd.DataFrame(issues)
    available_columns = [column for column in TABLE_COLUMNS if column in frame.columns]
    if available_columns:
        frame = frame[available_columns]
    st.dataframe(frame, use_container_width=True, hide_index=True)
