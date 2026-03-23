"""Reviewer summary components for Step 6"""

from typing import Any

import streamlit as st


def render_review_report(report: dict[str, Any]) -> None:
    """Render a review report"""
    if not report:
        st.info("No review report available.")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        error_type = report.get("primary_error_type", "unknown")
        if error_type == "unknown":
            st.metric("Error Type", "None", delta="OK", delta_color="normal")
        else:
            st.metric("Error Type", error_type.replace("_", " ").title())
    with col2:
            retryable = report.get("retryable", "no")
            if retryable == "yes":
                st.metric("Retryable", "Yes", delta="Auto-fix", delta_color="normal")
            elif retryable == "maybe":
                st.metric("Retryable", "Maybe", delta="Check", delta_color="normal")
            else:
                st.metric("Retryable", "No", delta="Manual", delta_color="inverse")
    with col3:
            st.metric("Confidence", f"{report.get('confidence', 0):.0%}")

    st.write(f"**Summary:** {report.get('summary', '-')}")

    if report.get("evidence_lines"):
        with st.expander("Evidence", expanded=False):
            for line in report["evidence_lines"][:5]:
                st.code(line, language="bash")

    if report.get("recommended_patch_types"):
            st.write("**Recommended Patches:**")
            for patch in report["recommended_patch_types"]:
                st.write(f"- {patch}")

    if report.get("recommended_actions"):
            st.write("**Recommended Actions:**")
            for action in report["recommended_actions"]:
                st.write(f"- {action}")


def render_retry_decision(decision: dict[str, Any]) -> None:
    """Render a retry decision"""
    if not decision:
        st.caption("No retry decision available.")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        should_retry = decision.get("should_retry", False)
        if should_retry:
            st.metric("Retry", "Recommended", delta="Go", delta_color="normal")
        else:
            st.metric("Retry", "Not Recommended", delta="Stop", delta_color="inverse")
    with col2:
            st.metric("Retries Left", decision.get("retries_remaining", 0))
    with col3:
            st.metric("Confidence", f"{decision.get('confidence', 0):.0%}")

    st.write(f"**Reason:** {decision.get('reason', '-')}")

    if decision.get("patch_types"):
        st.write("**Patches to Apply:**")
        for patch in decision["patch_types"]:
            st.write(f"- {patch}")


def render_patch_records(patches: list[dict[str, Any]]) -> None:
    """Render patch records"""
    if not patches:
        st.caption("No patch records available.")
        return

    st.write(f"**Patches Applied:** {len(patches)}")

    for patch in patches:
        with st.expander(f"{patch.get('patch_type', 'unknown')} - {patch.get('patch_id', 'unknown')[:12]}"):
            st.write(f"**Description:** {patch.get('description', '-')}")

            if patch.get("target_files"):
                st.write("**Target Files:**")
                for file in patch["target_files"]:
                    st.write(f"- {file}")

            if patch.get("changes"):
                st.write("**Changes Made:**")
                for change in patch["changes"][:5]:
                    st.code(change, language="yaml")

            st.write(f"**Success:** {patch.get('success', False)}")


def render_final_outcome(outcome: dict[str, Any]) -> None:
    """Render final run outcome"""
    if not outcome:
        st.caption("No final outcome available.")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
            success = outcome.get("run_success", False)
            if success:
                st.metric("Result", "Success", delta="OK", delta_color="normal")
            else:
                st.metric("Result", "Failed", delta="Error", delta_color="inverse")
    with col2:
            st.metric("Retry Attempted", str(outcome.get("retry_attempted", False)))
    with col3:
            st.metric("Status", outcome.get("review_status", "unknown"))

    if outcome.get("blocking_reasons"):
        st.write("**Blocking Reasons:**")
        for reason in outcome["blocking_reasons"]:
            st.error(reason)

    st.write(f"**Next Step:** {outcome.get('recommended_next_step', '-')}")


def render_reviewer_section(case_id: int, api_url: str) -> None:
    """Render the complete reviewer section"""
    import requests

    try:
        session_response = requests.get(f"{api_url}/runner/cases/{case_id}/run-session", timeout=10)
        if session_response.status_code != 200:
            st.info("No run sessions available. Run a solver first.")
            return

        session_id = session_response.json().get("session_id")
        if not session_id:
            st.info("No session ID found.")
            return

        col1, col2 = st.columns(2)
        with col1:
            if st.button("Review Run", type="secondary", key=f"review_{case_id}"):
                st.rerun()

        with col2:
            force_retry = st.checkbox("Force Retry", key=f"force_{case_id}")

        try:
            report_response = requests.get(
                f"{api_url}/reviewer/cases/{case_id}/review-report",
                params={"session_id": session_id},
                timeout=30,
            )
            if report_response.status_code == 200:
                render_review_report(report_response.json())

            decision_response = requests.get(
                f"{api_url}/reviewer/cases/{case_id}/retry-decision",
                params={"session_id": session_id},
                timeout=30,
            )
            if decision_response.status_code == 200:
                render_retry_decision(decision_response.json())

                decision = decision_response.json()
                if decision.get("should_retry") or force_retry:
                    if st.button("Apply Patches and Retry", type="primary", key=f"apply_{case_id}"):
                        try:
                            retry_response = requests.post(
                                f"{api_url}/reviewer/cases/{case_id}/retry",
                                params={"session_id": session_id},
                                json={"force_retry": force_retry},
                                timeout=120,
                            )
                            if retry_response.status_code == 200:
                                st.success(f"Retry started: {retry_response.json().get('new_session_id', 'unknown')}")
                                st.rerun()
                            else:
                                st.error(f"Failed: {retry_response.text}")
                        except Exception as exc:
                            st.error(f"Error: {exc}")

            patches_response = requests.get(
                f"{api_url}/reviewer/cases/{case_id}/patch-records",
                params={"session_id": session_id},
                timeout=10,
            )
            if patches_response.status_code == 200:
                patches = patches_response.json().get("patches", [])
                if patches:
                    render_patch_records(patches)

            outcome_response = requests.get(
                f"{api_url}/reviewer/cases/{case_id}/final-outcome",
                params={"session_id": session_id},
                timeout=10,
            )
            if outcome_response.status_code == 200:
                render_final_outcome(outcome_response.json())

        except Exception as exc:
            st.warning(f"Could not load reviewer data: {exc}")

    except Exception as exc:
        st.warning(f"Could not get session: {exc}")
