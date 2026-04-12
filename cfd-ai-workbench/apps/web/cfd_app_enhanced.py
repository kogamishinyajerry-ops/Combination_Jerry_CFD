"""
CFD Workbench - Enhanced Streamlit Web UI

Advanced web interface for CFD simulation with:
- Real-time progress tracking
- Interactive parameter settings
- Drag-and-drop file upload
- Results visualization
- Mobile-friendly layout
"""

import streamlit as st
import requests
import time
import json
import plotly.express as plotly_exp
import plotly.graph_objects as go
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List

# Configuration
API_BASE = st.session_state.get("API_BASE", "http://localhost:8000")

# Page config
st.set_page_config(
    page_title="CFD Workbench",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Custom CSS for better mobile support
st.markdown("""
<style>
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 10px 16px;
        border-radius: 8px 8px 0 0;
    }
    .stMetric {
        background-color: #f0f2f6;
        border-radius: 8px;
        padding: 12px;
    }
    .success-box {
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        border-radius: 8px;
        padding: 12px;
        margin: 8px 0;
    }
    .error-box {
        background-color: #f8d7da;
        border: 1px solid #f5c6cb;
        border-radius: 8px;
        padding: 12px;
        margin: 8px 0;
    }
    @media (max-width: 768px) {
        .stMetric {
            padding: 8px;
        }
    }
</style>
""", unsafe_allow_html=True)


# ============================================================================
# API Functions
# ============================================================================

def check_api() -> bool:
    """Check if API is available"""
    try:
        response = requests.get(f"{API_BASE}/api/v1/cfd/health", timeout=2)
        return response.status_code == 200
    except:
        return False


def get_system_info() -> Dict[str, Any]:
    """Get system information"""
    try:
        response = requests.get(f"{API_BASE}/api/v1/cfd/system/info", timeout=5)
        if response.status_code == 200:
            return response.json()
        return {}
    except:
        return {}


def get_cases() -> List[Dict[str, Any]]:
    """Get list of cases"""
    try:
        response = requests.get(f"{API_BASE}/api/v1/cfd/cases", timeout=5)
        if response.status_code == 200:
            return response.json().get("cases", [])
        return []
    except:
        return []


def get_case_info(case_name: str) -> Optional[Dict[str, Any]]:
    """Get case information"""
    try:
        response = requests.get(f"{API_BASE}/api/v1/cfd/cases/{case_name}", timeout=5)
        if response.status_code == 200:
            return response.json()
        return None
    except:
        return None


def run_case(case_name: str, solver: str = "simpleFoam", check_mesh: bool = True) -> Dict[str, Any]:
    """Run a case"""
    try:
        response = requests.post(
            f"{API_BASE}/api/v1/cfd/cases/{case_name}/run",
            json={"case_name": case_name, "solver": solver, "check_mesh": check_mesh},
            timeout=10,
        )
        if response.status_code == 200:
            return response.json()
        return {"success": False, "message": f"Request failed: {response.status_code}"}
    except Exception as e:
        return {"success": False, "message": str(e)}


def run_workflow(case_name: str, solver: str = "simpleFoam") -> Dict[str, Any]:
    """Run complete workflow"""
    try:
        response = requests.post(
            f"{API_BASE}/api/v1/cfd/cases/{case_name}/workflow",
            params={"solver": solver},
            timeout=10,
        )
        if response.status_code == 200:
            return response.json()
        return {"success": False, "error": f"Request failed: {response.status_code}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_mesh_quality(case_name: str) -> Optional[Dict[str, Any]]:
    """Get mesh quality"""
    try:
        response = requests.get(
            f"{API_BASE}/api/v1/cfd/cases/{case_name}/mesh/quality",
            timeout=30,
        )
        if response.status_code == 200:
            return response.json()
        return None
    except:
        return None


def get_solver_output(case_name: str, solver: str = "simpleFoam") -> Optional[str]:
    """Get solver log output"""
    try:
        # Get last N lines of solver log
        docker_cmd = f"tail -50 /workspace/cases/{case_name}/log.{solver}"
        response = requests.post(
            f"{API_BASE}/api/v1/cfd/cases/{case_name}/run",
            json={"case_name": case_name, "solver": solver, "check_mesh": False},
            timeout=5,
        )
        return None  # Would need custom endpoint
    except:
        return None


# ============================================================================
# UI Components
# ============================================================================

def render_header():
    """Render the app header"""
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title("🧪 CFD Workbench")
        st.markdown("**工业级 CFD 仿真工作台** - Powered by OpenFOAM + OpenViking")
    with col2:
        st.markdown("")
        st.markdown("")
        if check_api():
            st.success("🟢 系统在线")
        else:
            st.error("🔴 系统离线")


def render_sidebar():
    """Render the sidebar with system status"""
    with st.sidebar:
        st.header("⚙️ 系统设置")

        # API URL setting
        api_url = st.text_input(
            "API 地址",
            value=API_BASE,
            help="CFD API 服务器地址"
        )
        if api_url != API_BASE:
            st.session_state["API_BASE"] = api_url
            st.rerun()

        st.divider()

        # System status
        st.subheader("📊 系统状态")
        if check_api():
            st.success("✅ API 在线")
            info = get_system_info()
            if info:
                docker_status = "✅" if info.get("docker_available") else "❌"
                st.write(f"Docker: {docker_status}")
                st.write(f"OpenFOAM: {info.get('openfoam_version', 'v10')}")
                st.write(f"工作区: {info.get('workspace', 'N/A')}")
        else:
            st.error("❌ API 离线")
            st.info("请确保 API 服务已启动")

        st.divider()

        # Quick settings
        st.subheader("⚡ 快速设置")
        auto_refresh = st.checkbox("自动刷新", value=False)
        show_advanced = st.checkbox("显示高级选项", value=False)

        return auto_refresh, show_advanced


def render_case_list(cases: List[Dict[str, Any]], key_prefix: str = ""):
    """Render the case list with details"""
    if not cases:
        st.warning("没有找到案例")
        st.code("""
# 在容器中创建案例
docker exec -it cfd-openfoam bash
cp -r /opt/openfoam10/tutorials/incompressible/simpleFoam/pitzDaily /workspace/cases/
        """, language="bash")
        return None

    # Case selector
    case_names = [c["name"] for c in cases]
    selected_case = st.selectbox(
        "选择案例",
        case_names,
        key=f"{key_prefix}case_selector"
    )

    # Case details
    case_data = next((c for c in cases if c["name"] == selected_case), None)
    if case_data:
        with st.expander(f"📁 {selected_case} 详情", expanded=True):
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("网格", "✅" if case_data.get("has_mesh") else "❌")
            with col2:
                st.metric("系统文件", "✅" if case_data.get("has_system") else "❌")
            with col3:
                st.metric("日志", len(case_data.get("log_files", [])))

            if case_data.get("log_files"):
                st.write("**日志文件**:")
                for log in case_data.get("log_files", []):
                    st.write(f"  - {log}")

    return selected_case


def render_solver_settings(show_advanced: bool = False) -> Dict[str, Any]:
    """Render solver settings panel"""
    settings = {}

    col1, col2 = st.columns(2)

    with col1:
        settings["solver"] = st.selectbox(
            "求解器",
            ["simpleFoam", "pimpleFoam", "rhoSimpleFoam", "buoyantSimpleFoam"],
            help="选择 OpenFOAM 求解器"
        )

    with col2:
        settings["check_mesh"] = st.checkbox(
            "运行前检查网格",
            value=True,
            help="运行前先检查网格质量"
        )

    if show_advanced:
        st.divider()
        st.subheader("🔧 高级设置")

        col_a, col_b = st.columns(2)
        with col_a:
            settings["end_time"] = st.number_input(
                "结束时间/迭代次数",
                min_value=1,
                max_value=10000,
                value=1000,
                help="稳态为迭代次数，瞬态为物理时间(s)"
            )
        with col_b:
            settings["write_interval"] = st.number_input(
                "输出间隔",
                min_value=1,
                max_value=1000,
                value=100,
                help="结果输出间隔"
            )

        settings["turbulence_model"] = st.selectbox(
            "湍流模型",
            ["kEpsilon", "kOmegaSST", "SpalartAllmaras", "laminar", "Smagorinsky"],
            help="选择湍流模型"
        )

        if settings["solver"] == "pimpleFoam":
            col_c, col_d = st.columns(2)
            with col_c:
                settings["delta_t"] = st.number_input(
                    "时间步长 (Δt)",
                    min_value=0.0001,
                    max_value=1.0,
                    value=0.001,
                    format="%.4f",
                    help="瞬态时间步长"
                )
            with col_d:
                settings["adjust_time_step"] = st.checkbox(
                    "自适应时间步",
                    value=False,
                    help="根据库朗数自动调整时间步"
                )

    return settings


def render_progress_bar(placeholder, status: str = "running", progress: float = 0.0, message: str = ""):
    """Render a progress indicator"""
    if status == "running":
        return placeholder.progress(progress, text=message or "运行中...")
    elif status == "success":
        placeholder.success(message or "✅ 完成")
    elif status == "error":
        placeholder.error(message or "❌ 失败")
    else:
        placeholder.info(message or "⏳ 等待中")


def render_residuals_chart(residuals: Dict[str, float], title: str = "最终残差"):
    """Render residuals as a bar chart"""
    if not residuals:
        return

    # Filter numeric residuals
    numeric_residuals = {k: v for k, v in residuals.items() if isinstance(v, (int, float))}

    if not numeric_residuals:
        return

    # Create bar chart
    fig = go.Figure(data=[
        go.Bar(
            x=list(numeric_residuals.keys()),
            y=list(numeric_residuals.values()),
            marker_color=["green" if v < 1e-3 else "orange" if v < 1e-1 else "red"
                        for v in numeric_residuals.values()]
        )
    ])

    fig.update_layout(
        title=title,
        xaxis_title="变量",
        yaxis_title="残差 (对数)",
        yaxis_type="log",
        height=300,
        margin=dict(l=20, r=20, t=40, b=20),
    )

    st.plotly_chart(fig, use_container_width=True)


def render_mesh_quality_metrics(quality: Dict[str, Any]):
    """Render mesh quality metrics"""
    if not quality:
        st.warning("无法获取网格质量信息")
        return

    st.success("✅ 网格质量检查完成")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("最大纵横比", f"{quality.get('max_aspect_ratio', 'N/A')}")
    with col2:
        st.metric("最大偏斜度", f"{quality.get('max_skewness', 'N/A')}")
    with col3:
        st.metric("非正交性", f"{quality.get('max_non_orthogonality', 'N/A')}°")
    with col4:
        mesh_ok = quality.get("mesh_ok", False)
        st.metric("网格状态", "✅ 合格" if mesh_ok else "❌ 不合格")


def render_workflow_steps(steps: Dict[str, Any]):
    """Render workflow step results"""
    if not steps:
        return

    st.subheader("📋 运行详情")

    for step_name, step_data in steps.items():
        success = step_data.get("success", False)
        duration = step_data.get("duration", 0)
        status_icon = "✅" if success else "❌"
        st.write(f"{status_icon} **{step_name}**: {duration:.2f}s")


# ============================================================================
# Main Tabs
# ============================================================================

def tab_case_management():
    """Case management tab"""
    st.header("📂 案例管理")

    cases = get_cases()
    selected_case = render_case_list(cases, key_prefix="mgmt_")

    if selected_case:
        st.divider()
        st.subheader("📤 上传新案例")

        uploaded_file = st.file_uploader(
            "拖拽或点击上传案例文件 (.zip)",
            type=["zip"],
            help="上传包含完整 OpenFOAM 案例的 ZIP 文件"
        )

        col1, col2 = st.columns([1, 3])
        with col1:
            if st.button("📤 上传案例", use_container_width=True):
                if uploaded_file:
                    st.info("案例上传功能开发中...")
                else:
                    st.warning("请先选择要上传的文件")

        with col2:
            st.write("或")

            if st.button("📥 从模板创建", use_container_width=True):
                st.info("模板功能开发中...")


def tab_simulation():
    """Simulation tab with real-time progress"""
    st.header("▶️ 运行仿真")

    cases = get_cases()
    selected_case = render_case_list(cases, key_prefix="sim_")

    if not selected_case:
        st.info("请先添加案例")
        return

    # Solver settings
    settings = render_solver_settings(show_advanced=False)

    st.divider()

    # Action buttons
    col1, col2, col3 = st.columns(3)

    progress_placeholder = st.empty()

    with col1:
        if st.button("▶️ 运行完整工作流", type="primary", use_container_width=True):
            progress_placeholder = st.empty()
            with progress_placeholder.container():
                render_progress_bar(
                    progress_placeholder,
                    status="running",
                    progress=0.1,
                    message=f"正在启动 {settings['solver']}..."
                )

                result = run_workflow(selected_case, settings["solver"])

                if result.get("success"):
                    render_progress_bar(
                        progress_placeholder,
                        status="success",
                        message=f"✅ 案例 {selected_case} 运行成功!"
                    )

                    # Show results
                    render_workflow_steps(result.get("steps", {}))

                    solver_results = result.get("solver_results", {})
                    if solver_results:
                        st.subheader("📊 求解器结果")
                        render_residuals_chart(
                            solver_results.get("final_residuals", {}),
                            title="最终残差"
                        )
                else:
                    render_progress_bar(
                        progress_placeholder,
                        status="error",
                        message=f"❌ 运行失败: {result.get('error', 'Unknown error')}"
                    )

    with col2:
        if st.button("🔍 检查网格质量", use_container_width=True):
            with st.spinner("检查中..."):
                quality = get_mesh_quality(selected_case)
                if quality and "quality" in quality:
                    render_mesh_quality_metrics(quality["quality"])
                else:
                    st.warning("无法获取网格质量信息")

    with col3:
        if st.button("📄 查看日志", use_container_width=True):
            case_info = get_case_info(selected_case)
            if case_info and case_info.get("log_files"):
                st.subheader("📄 日志文件列表")
                for log in case_info.get("log_files", []):
                    st.write(f"- {log}")


def tab_results():
    """Results viewing tab"""
    st.header("📊 结果查看")

    cases = get_cases()
    selected_case = render_case_list(cases, key_prefix="result_")

    if not selected_case:
        st.info("没有可用案例")
        return

    # Get case info
    case_info = get_case_info(selected_case)

    if not case_info:
        st.error("无法获取案例信息")
        return

    # Case status cards
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("网格", "✅" if case_info.get("has_mesh") else "❌")
    with col2:
        st.metric("系统文件", "✅" if case_info.get("has_system") else "❌")
    with col3:
        st.metric("日志文件", len(case_info.get("log_files", [])))

    st.divider()

    # Results visualization section
    st.subheader("📈 结果可视化")

    col_viz1, col_viz2 = st.columns(2)

    with col_viz1:
        viz_type = st.selectbox(
            "可视化类型",
            ["残差曲线", "速度场", "压力场", "湍流动能"],
            help="选择要查看的结果类型"
        )

    with col_viz2:
        time_step = st.selectbox(
            "时间步",
            ["最终", "100", "200", "287"],
            help="选择要查看的时间步"
        )

    # Placeholder for actual visualization
    if case_info.get("has_mesh"):
        st.info(f"ParaView 可视化集成开发中... (当前选择: {viz_type}, {time_step})")

        # Show demo residual chart
        demo_residuals = {
            "Ux": 1.19e-5,
            "Uy": 6.50e-5,
            "p": 1.07e-4,
            "epsilon": 9.10e-6,
            "k": 1.33e-5
        }
        st.subheader("📊 残差分布 (示例)")
        render_residuals_chart(demo_residuals, title="pitzDaily 最终残差")

    st.divider()

    # Quick actions
    st.subheader("⚡ 快速操作")
    col_r1, col_r2, col_r3 = st.columns(3)

    with col_r1:
        if st.button("▶️ 重新运行", use_container_width=True):
            settings = {"solver": "simpleFoam"}
            with st.spinner("运行中..."):
                result = run_workflow(selected_case, settings["solver"])
                if result.get("success"):
                    st.success("运行完成!")
                    st.rerun()
                else:
                    st.error(f"运行失败: {result.get('error')}")

    with col_r2:
        if st.button("🔄 刷新状态", use_container_width=True):
            st.rerun()

    with col_r3:
        if st.button("📥 导出结果", use_container_width=True):
            st.info("结果导出功能开发中...")


def tab_settings():
    """Settings tab"""
    st.header("⚙️ 设置")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("🔧 API 配置")
        api_url = st.text_input("API 地址", value=API_BASE)
        if st.button("保存", use_container_width=True):
            st.session_state["API_BASE"] = api_url
            st.success("API 地址已更新")

    with col2:
        st.subheader("📊 显示设置")
        theme = st.selectbox("主题", ["浅色", "深色", "自动"])
        auto_refresh = st.checkbox("自动刷新页面")
        if auto_refresh:
            refresh_interval = st.slider("刷新间隔 (秒)", 5, 60, 10)

    st.divider()

    # About section
    st.subheader("ℹ️ 关于")
    st.markdown("""
    **CFD Workbench** v0.2.0

    基于 OpenFOAM v10 + OpenViking 的工业级 CFD 仿真自动化平台。

    **功能特性**:
    - 多种湍流模型支持 (kEpsilon, kOmegaSST, SpalartAllmaras, LES)
    - Docker 容器化部署
    - 完整 REST API
    - 实时进度跟踪
    - 结果可视化
    """)


# ============================================================================
# Main App
# ============================================================================

def main():
    """Main application entry point"""

    # Initialize session state
    if "API_BASE" not in st.session_state:
        st.session_state["API_BASE"] = API_BASE

    # Render header
    render_header()

    # Render sidebar and get settings
    auto_refresh, show_advanced = render_sidebar()

    # Main content tabs
    tab1, tab2, tab3, tab4 = st.tabs([
        "📂 案例管理",
        "▶️ 运行仿真",
        "📊 结果查看",
        "⚙️ 设置"
    ])

    with tab1:
        tab_case_management()

    with tab2:
        tab_simulation()

    with tab3:
        tab_results()

    with tab4:
        tab_settings()

    # Footer
    st.divider()
    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        st.markdown("**CFD Workbench** v0.2.0")
    with col_f2:
        st.markdown("OpenFOAM v10 + OpenViking")
    with col_f3:
        st.markdown("工业级 CFD 仿真自动化")

    # Auto-refresh if enabled
    if auto_refresh:
        time.sleep(refresh_interval if 'refresh_interval' in dir() else 10)
        st.rerun()


if __name__ == "__main__":
    main()
