"""Runner summary components for Step 6"""

from typing import Any

import streamlit as st


def render_run_session(session: dict[str, Any]) -> None:
    """Render a run session summary"""
    if not session:
        st.info("No run session available.")
        return

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Session ID", session.get("session_id", "unknown")[:16] + "...")
    with col2:
        status = session.get("status", "unknown")
        if status == "success":
            st.metric("Status", status, delta="OK", delta_color="normal")
        elif status in ("failed", "timeout", "interrupted"):
            st.metric("Status", status, delta="Error", delta_color="inverse")
        else:
            st.metric("Status", status)
    with col3:
        st.metric("Phase", session.get("phase", "unknown"))
    with col4:
        duration = session.get("duration_seconds")
        if duration:
            st.metric("Duration", f"{duration:.1f}s")
        else:
            st.metric("Duration", "-")

    if session.get("exit_code") is not None:
        st.write(f"Exit code: {session['exit_code']}")

    if session.get("notes"):
        st.write("**Notes:**")
        for note in session["notes"]:
            st.write(f"- {note}")


def render_runtime_status(status: dict[str, Any]) -> None:
    """Render runtime status display"""
    if not status:
        st.caption("No runtime status available.")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        startup = status.get("startup_status", "unknown")
        if startup == "startup_success":
            st.metric("Startup", "Success", delta="OK", delta_color="normal")
        elif startup == "startup_failure":
            st.metric("Startup", "Failed", delta="Error", delta_color="inverse")
        else:
            st.metric("Startup", startup)
    with col2:
        if status.get("solver_completed"):
            st.metric("Progress", "Completed", delta="Done", delta_color="normal")
        elif status.get("diverged"):
            st.metric("Progress", "Diverged", delta="Error", delta_color="inverse")
        elif status.get("solver_started"):
            st.metric("Progress", "Running")
        else:
            st.metric("Progress", "Pending")
    with col3:
        iteration = status.get("last_observed_iteration")
        if iteration:
            st.metric("Iteration", iteration)
        else:
            st.metric("Iteration", "-")

    if status.get("warnings"):
        with st.expander(f"Warnings ({len(status['warnings'])})", expanded=False):
            for warning in status["warnings"][:5]:
                st.warning(warning)

    if status.get("errors"):
        with st.expander(f"Errors ({len(status['errors'])})", expanded=False):
            for error in status["errors"][:5]:
                st.error(error)


def render_residual_summary(summary: dict[str, Any]) -> None:
    """Render residual convergence summary"""
    if not summary:
        st.caption("No residual summary available.")
        return

    col1, col2 = st.columns(2)
    with col1:
        st.metric("Total Iterations", summary.get("total_iterations", 0))
    with col2:
        hint = summary.get("convergence_hint", "unknown")
        if hint == "converged":
            st.metric("Convergence", hint, delta="OK", delta_color="normal")
        elif hint == "diverging":
            st.metric("Convergence", hint, delta="Poor", delta_color="inverse")
        else:
            st.metric("Convergence", hint)

    fields = summary.get("field_records", [])
    if fields:
        st.write("**Field Residuals:**")
        field_data = []
        for field in fields:
            field_data.append({
                "Field": field.get("field_name", "unknown"),
                "Initial": f"{field.get('initial_residual', 0):.2e}" if field.get('initial_residual') else "-",
                "Final": f"{field.get('final_residual', 0):.2e}" if field.get('final_residual') else "-",
                "Iterations": field.get("iteration_count", 0),
                "Converged": str(field.get("converged", False)),
            })
        if field_data:
            st.dataframe(field_data, use_container_width=True, hide_index=True)


def render_runner_section(case_id: int, api_url: str) -> None:
    """Render the complete runner section with controls"""
    import requests

    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("Run checkMesh", type="secondary", key=f"checkmesh_{case_id}"):
            try:
                response = requests.post(
                    f"{api_url}/runner/cases/{case_id}/run",
                    json={
                        "run_phase": "checkmesh",
                        "solver_name": "simpleFoam",
                    },
                    timeout=300,
                )
                if response.status_code == 200:
                    st.success(f"checkMesh started: {response.json().get('session_id', 'unknown')}")
                    st.rerun()
                else:
                    st.error(f"Failed: {response.text}")
            except Exception as exc:
                st.error(f"Error: {exc}")

    with col2:
        solver_name = st.select_input(
            "Solver",
            ["simpleFoam", "pimpleFoam"],
            key=f"solver_select_{case_id}",
        )
        if st.button("Run Solver", type="primary", key=f"solver_{case_id}"):
            try:
                response = requests.post(
                    f"{api_url}/runner/cases/{case_id}/run",
                    json={
                        "run_phase": "solver",
                        "solver_name": solver_name,
                    },
                    timeout=3600,
                )
                if response.status_code == 200:
                    st.success(f"Solver started: {response.json().get('session_id', 'unknown')}")
                    st.rerun()
                else:
                    st.error(f"Failed: {response.text}")
            except Exception as exc:
                st.error(f"Error: {exc}")

    with col3:
        if st.button("Refresh Status", key=f"refresh_{case_id}"):
            st.rerun()

    try:
        session_response = requests.get(f"{api_url}/runner/cases/{case_id}/run-session", timeout=10)
        if session_response.status_code == 200:
            session_data = session_response.json()
            render_run_session(session_data)

            session_id = session_data.get("session_id")
            if session_id:
                runtime_response = requests.get(
                    f"{api_url}/runner/cases/{case_id}/runtime-status",
                    params={"session_id": session_id},
                    timeout=10,
                )
                if runtime_response.status_code == 200:
                    render_runtime_status(runtime_response.json())
        else:
            st.info("No run sessions found for this case.")
    except Exception as exc:
        st.warning(f"Could not load runner data: {exc}")
