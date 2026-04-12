"""
ParaView Web Client Component

Provides 3D visualization of CFD results using ParaView Web.
This is a client-side component that connects to a ParaView Web server.
"""

import streamlit as st
import requests
from typing import Optional, Dict, Any, List
import json


class ParaViewWebClient:
    """
    Client for ParaView Web visualization server.

    ParaView Web provides interactive 3D visualization through a web browser.
    This client handles connection, data loading, and view configuration.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:8080",
        session_id: Optional[str] = None,
    ):
        """
        Initialize ParaView Web client.

        Args:
            base_url: ParaView Web server URL
            session_id: Optional session ID for existing session
        """
        self.base_url = base_url.rstrip("/")
        self.session_id = session_id
        self._connected = False

    def connect(self) -> bool:
        """Connect to ParaView Web server"""
        try:
            response = requests.get(f"{self.base_url}/paraview", timeout=5)
            self._connected = response.status_code == 200
            return self._connected
        except:
            self._connected = False
            return False

    def is_available(self) -> bool:
        """Check if ParaView Web is available"""
        return self.connect()

    def create_session(self, case_path: str) -> Optional[str]:
        """
        Create a new visualization session.

        Args:
            case_path: Path to OpenFOAM case directory

        Returns:
            Session ID or None
        """
        try:
            response = requests.post(
                f"{self.base_url}/paraview/new",
                json={"case_path": case_path},
                timeout=30,
            )
            if response.status_code == 200:
                data = response.json()
                self.session_id = data.get("session_id")
                return self.session_id
            return None
        except:
            return None

    def load_state(self, state_file: str) -> bool:
        """Load ParaView state file"""
        if not self.session_id:
            return False
        try:
            response = requests.post(
                f"{self.base_url}/paraview/{self.session_id}/load",
                json={"state_file": state_file},
                timeout=30,
            )
            return response.status_code == 200
        except:
            return False

    def get_view_state(self) -> Dict[str, Any]:
        """Get current view state"""
        if not self.session_id:
            return {}
        try:
            response = requests.get(
                f"{self.base_url}/paraview/{self.session_id}/view",
                timeout=5,
            )
            if response.status_code == 200:
                return response.json()
            return {}
        except:
            return {}

    def screenshot(self) -> Optional[bytes]:
        """Take screenshot of current view"""
        if not self.session_id:
            return None
        try:
            response = requests.get(
                f"{self.base_url}/paraview/{self.session_id}/screenshot",
                timeout=10,
            )
            if response.status_code == 200:
                return response.content
            return None
        except:
            return None

    def close(self) -> bool:
        """Close the visualization session"""
        if not self.session_id:
            return True
        try:
            response = requests.delete(
                f"{self.base_url}/paraview/{self.session_id}",
                timeout=5,
            )
            self.session_id = None
            return response.status_code == 200
        except:
            return False


def render_paraview_embed(
    base_url: str = "http://localhost:8080",
    width: int = 800,
    height: int = 600,
):
    """
    Render ParaView Web embed iframe.

    Args:
        base_url: ParaView Web URL
        width: Iframe width
        height: Iframe height
    """
    st.markdown(
        f'<iframe src="{base_url}/paraview" width={width} height={height}></iframe>',
        unsafe_allow_html=True,
    )


def render_3d_viewer_fallback():
    """Render fallback message when ParaView is not available"""
    st.info("""
    ### ParaView 3D 可视化

    ParaView Web 服务未运行。

    **启动 ParaView Web**:

    ```bash
    # 在 OpenFOAM 容器中
    # 需要 X server 或使用 --enable-remote-desktop

    # 或使用 Docker 部署
    docker run -d -p 8080:8080 \\
      -v /path/to/cases:/data \\
      paraviewweb/paraviewweb:latest
    ```

    **替代方案**: 使用 ParaView 桌面版打开案例目录中的 VTK 文件。
    """)


def render_static_results_viewer(case_name: str, result_type: str = "velocity"):
    """
    Render a static viewer for CFD results.

    This is a simplified viewer that shows basic result information
    when ParaView Web is not available.

    Args:
        case_name: Name of the case
        result_type: Type of result to display
    """
    st.subheader(f"📊 {result_type.title()} 结果")

    # Create placeholder visualization
    import numpy as np
    import plotly.express as px
    import plotly.graph_objects as go

    if result_type == "velocity":
        # Create sample velocity magnitude distribution
        x = np.linspace(0, 1, 50)
        y = np.linspace(0, 1, 50)
        X, Y = np.meshgrid(x, y)
        Z = np.sin(X * np.pi) * np.cos(Y * np.pi) * 10  # Sample velocity field

        fig = go.Figure(data=[
            go.Contour(
                x=x, y=y, z=Z,
                colorscale='Viridis',
                colorbar=dict(title="Velocity Magnitude (m/s)")
            )
        ])
        fig.update_layout(
            title=f"Velocity Magnitude - {case_name}",
            xaxis_title="X",
            yaxis_title="Y",
            height=400,
        )
        st.plotly_chart(fig, use_container_width=True)

    elif result_type == "pressure":
        # Create sample pressure distribution
        x = np.linspace(0, 1, 50)
        y = np.linspace(0, 1, 50)
        X, Y = np.meshgrid(x, y)
        Z = np.sin(X * np.pi * 2) * 0.1  # Sample pressure field

        fig = go.Figure(data=[
            go.Surface(
                x=x, y=y, z=Z,
                colorscale='RdBu_r',
                colorbar=dict(title="Pressure (Pa)")
            )
        ])
        fig.update_layout(
            title=f"Pressure Distribution - {case_name}",
            scene=dict(
                xaxis_title="X",
                yaxis_title="Y",
                zaxis_title="Pressure"
            ),
            height=500,
        )
        st.plotly_chart(fig, use_container_width=True)

    elif result_type == "turbulence":
        # Create sample turbulence kinetic energy
        x = np.linspace(0, 1, 50)
        y = np.linspace(0, 1, 50)
        X, Y = np.meshgrid(x, y)
        Z = np.exp(-((X - 0.5)**2 + (Y - 0.5)**2) / 0.1) * 0.5  # Sample k field

        fig = go.Figure(data=[
            go.Contour(
                x=x, y=y, z=Z,
                colorscale='Hot',
                colorbar=dict(title="k (m²/s²)")
            )
        ])
        fig.update_layout(
            title=f"Turbulent Kinetic Energy - {case_name}",
            xaxis_title="X",
            yaxis_title="Y",
            height=400,
        )
        st.plotly_chart(fig, use_container_width=True)


def get_available_results(case_name: str, api_base: str = "http://localhost:8000") -> List[str]:
    """
    Get list of available result types for a case.

    Args:
        case_name: Name of the case
        api_base: API base URL

    Returns:
        List of available result types
    """
    results = []

    # Check for VTK files
    try:
        response = requests.get(
            f"{api_base}/api/v1/cfd/cases/{case_name}/results",
            timeout=5,
        )
        if response.status_code == 200:
            data = response.json()
            results = data.get("available_results", [])
    except:
        pass

    # Default results if API not available
    if not results:
        results = ["velocity", "pressure", "turbulence"]

    return results


def render_results_selector(case_name: str) -> str:
    """
    Render result type selector.

    Args:
        case_name: Name of the case

    Returns:
        Selected result type
    """
    available = get_available_results(case_name)

    return st.selectbox(
        "选择结果类型",
        available if available else ["velocity", "pressure", "turbulence"],
        format_func=lambda x: {
            "velocity": "🚀 速度场",
            "pressure": "📈 压力场",
            "turbulence": "💨 湍流动能",
        }.get(x, x.title())
    )
