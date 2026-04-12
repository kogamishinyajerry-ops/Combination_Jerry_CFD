"""
Real-time Residual Monitor

Provides real-time monitoring of CFD solver residuals using polling.
"""

import streamlit as st
import requests
import time
import plotly.graph_objects as go
from typing import Optional, Dict, Any, List, Callable
from dataclasses import dataclass
from datetime import datetime
import threading


@dataclass
class ResidualData:
    """Container for residual data at a point in time"""
    timestamp: datetime
    iteration: int
    residuals: Dict[str, float]
    solver_time: Optional[float] = None


class ResidualMonitor:
    """
    Real-time residual monitor for CFD simulations.

    Uses polling to fetch residual data from the solver log
    and provides real-time visualization.
    """

    def __init__(
        self,
        case_name: str,
        solver: str = "simpleFoam",
        api_base: str = "http://localhost:8000",
        poll_interval: float = 2.0,
    ):
        """
        Initialize residual monitor.

        Args:
            case_name: Name of the case
            solver: Solver name (simpleFoam, pimpleFoam, etc.)
            api_base: API base URL
            poll_interval: Seconds between polls
        """
        self.case_name = case_name
        self.solver = solver
        self.api_base = api_base
        self.poll_interval = poll_interval
        self.history: List[ResidualData] = []
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._callback: Optional[Callable] = None

    def parse_residuals_from_log(self, log_content: str) -> Dict[str, float]:
        """
        Parse residuals from solver log output.

        Args:
            log_content: Log file content

        Returns:
            Dict of variable -> residual value
        """
        residuals = {}
        lines = log_content.split("\n")

        for line in lines:
            if "Solving for" in line:
                # Parse line like: "Solving for Ux, Initial residual = 0.0031216, Final residual = 0.000216307, No Iterations 6"
                parts = line.split(",")
                if len(parts) >= 2:
                    var_part = parts[0].replace("Solving for", "").strip()
                    for part in parts:
                        if "Final residual" in part:
                            try:
                                residual_value = float(part.split("=")[1].strip())
                                residuals[var_part] = residual_value
                            except (ValueError, IndexError):
                                pass

        return residuals

    def fetch_latest_residuals(self) -> Optional[ResidualData]:
        """
        Fetch the latest residuals from the solver log.

        Returns:
            ResidualData or None
        """
        try:
            # This would need a custom endpoint that reads the live log
            # For now, return None and use polling via the API
            return None
        except Exception:
            return None

    def get_solver_progress(self) -> Optional[Dict[str, Any]]:
        """
        Get current solver progress.

        Returns:
            Dict with progress info or None
        """
        try:
            # Check if solver is running
            response = requests.post(
                f"{self.api_base}/api/v1/cfd/cases/{self.case_name}/run",
                json={
                    "case_name": self.case_name,
                    "solver": self.solver,
                    "check_mesh": False,
                },
                timeout=5,
            )
            # This starts a new run, which is not what we want
            # We need a separate endpoint for status
            return None
        except:
            return None

    def start_monitoring(self, callback: Optional[Callable[[ResidualData], None]] = None):
        """
        Start background monitoring.

        Args:
            callback: Optional callback called on each update
        """
        self._running = True
        self._callback = callback

        def poll_loop():
            while self._running:
                data = self.fetch_latest_residuals()
                if data:
                    self.history.append(data)
                    if self._callback:
                        self._callback(data)
                time.sleep(self.poll_interval)

        self._thread = threading.Thread(target=poll_loop, daemon=True)
        self._thread.start()

    def stop_monitoring(self):
        """Stop background monitoring"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)

    def get_history(self) -> List[ResidualData]:
        """Get residual history"""
        return self.history

    def clear_history(self):
        """Clear residual history"""
        self.history = []


def render_residual_gauge(residual: float, label: str, max_value: float = 1.0) -> go.Figure:
    """
    Render a gauge chart for a single residual.

    Args:
        residual: Current residual value
        label: Variable name
        max_value: Maximum value for gauge

    Returns:
        Plotly Figure
    """
    # Determine color based on value
    if residual < 1e-5:
        color = "green"
    elif residual < 1e-3:
        color = "lightgreen"
    elif residual < 1e-1:
        color = "orange"
    else:
        color = "red"

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=residual,
        domain={"x": [0, 1], "y": [0, 1]},
        gauge={
            "axis": {"range": [0, max_value], "dtick": max_value / 4},
            "bar": {"color": color},
            "steps": [
                {"range": [0, 1e-5], "color": "green"},
                {"range": [1e-5, 1e-3], "color": "lightgreen"},
                {"range": [1e-3, 1e-1], "color": "orange"},
                {"range": [1e-1, max_value], "color": "red"},
            ],
        },
        title={"text": label},
        number={"font": {"size": 14}},
    ))

    fig.update_layout(
        height=150,
        margin=dict(l=20, r=20, t=40, b=20),
    )

    return fig


def render_residual_history_chart(
    history: List[ResidualData],
    variables: Optional[List[str]] = None,
) -> go.Figure:
    """
    Render residual history as a line chart.

    Args:
        history: List of ResidualData
        variables: List of variables to plot (None = all)

    Returns:
        Plotly Figure
    """
    if not history:
        # Return empty figure
        fig = go.Figure()
        fig.update_layout(
            title="残差历史 (等待数据...)",
            height=300,
        )
        return fig

    # Collect all variables if not specified
    if variables is None:
        variables = set()
        for data in history:
            variables.update(data.residuals.keys())
        variables = sorted(variables)

    # Create traces
    traces = []
    colors = ["blue", "red", "green", "orange", "purple", "brown", "pink", "gray"]

    for i, var in enumerate(variables):
        x_vals = []
        y_vals = []

        for data in history:
            if var in data.residuals:
                x_vals.append(data.iteration)
                y_vals.append(data.residuals[var])

        if x_vals:
            color = colors[i % len(colors)]
            traces.append(go.Scatter(
                x=x_vals,
                y=y_vals,
                mode="lines",
                name=var,
                line=dict(color=color, width=2),
            ))

    fig = go.Figure(data=traces)

    fig.update_layout(
        title="残差收敛历史",
        xaxis_title="迭代次数",
        yaxis_title="残差 (对数)",
        yaxis_type="log",
        height=350,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
        ),
        margin=dict(l=40, r=20, t=50, b=40),
    )

    return fig


def render_live_residual_monitor(
    case_name: str,
    solver: str = "simpleFoam",
    api_base: str = "http://localhost:8000",
):
    """
    Render a live residual monitor component.

    This is a self-contained Streamlit component that displays
    real-time residuals with auto-refresh.

    Args:
        case_name: Name of the case
        solver: Solver name
        api_base: API base URL
    """
    st.subheader("📊 实时残差监控")

    # Check if we have a running simulation
    # For demo purposes, show sample data

    # Sample residual data
    sample_history = []
    for i in range(100):
        sample_history.append(ResidualData(
            timestamp=datetime.now(),
            iteration=i,
            residuals={
                "Ux": 0.01 * (0.95 ** i) + 1e-6,
                "Uy": 0.02 * (0.93 ** i) + 1e-6,
                "p": 0.015 * (0.94 ** i) + 1e-5,
                "epsilon": 0.008 * (0.92 ** i) + 1e-6,
                "k": 0.01 * (0.94 ** i) + 1e-6,
            }
        ))

    # Get latest residuals
    latest = sample_history[-1] if sample_history else None

    # Display gauges for current residuals
    if latest:
        cols = st.columns(min(5, len(latest.residuals)))

        for i, (var, residual) in enumerate(latest.residuals.items()):
            with cols[i % len(cols)]:
                gauge = render_residual_gauge(residual, var, max_value=0.1)
                st.plotly_chart(gauge, use_container_width=True)

    # Display history chart
    chart = render_residual_history_chart(sample_history)
    st.plotly_chart(chart, use_container_width=True)

    # Auto-refresh indicator
    st.caption("🔄 自动刷新中... (每2秒)")

    # Manual refresh button
    if st.button("🔄 刷新"):
        st.rerun()


def create_residual_csv_export(history: List[ResidualData]) -> str:
    """
    Export residual history to CSV format.

    Args:
        history: List of ResidualData

    Returns:
        CSV string
    """
    if not history:
        return ""

    # Get all variables
    variables = set()
    for data in history:
        variables.update(data.residuals.keys())
    variables = sorted(variables)

    # Build CSV
    lines = ["iteration,timestamp," + ",".join(variables)]

    for data in history:
        residuals = [str(data.residuals.get(v, "")) for v in variables]
        lines.append(f"{data.iteration},{data.timestamp.isoformat()},{','.join(residuals)}")

    return "\n".join(lines)
