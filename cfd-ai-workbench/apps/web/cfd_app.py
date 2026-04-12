"""
CFD Workbench - Streamlit Web UI

Simple web interface for CFD simulation.
"""

import streamlit as st
import requests
import time
import json
from pathlib import Path

# Configuration
API_BASE = "http://localhost:8000"

# Page config
st.set_page_config(
    page_title="CFD Workbench",
    page_icon="🔬",
    layout="wide",
)


def check_api():
    """Check if API is available"""
    try:
        response = requests.get(f"{API_BASE}/api/v1/cfd/health", timeout=2)
        return response.status_code == 200
    except:
        return False


def get_cases():
    """Get list of cases"""
    try:
        response = requests.get(f"{API_BASE}/api/v1/cfd/cases", timeout=5)
        if response.status_code == 200:
            return response.json().get("cases", [])
        return []
    except:
        return []


def get_case_info(case_name):
    """Get case information"""
    try:
        response = requests.get(f"{API_BASE}/api/v1/cfd/cases/{case_name}", timeout=5)
        if response.status_code == 200:
            return response.json()
        return None
    except:
        return None


def run_case(case_name, solver="simpleFoam"):
    """Run a case"""
    try:
        response = requests.post(
            f"{API_BASE}/api/v1/cfd/cases/{case_name}/run",
            json={"case_name": case_name, "solver": solver, "check_mesh": True},
            timeout=300,
        )
        if response.status_code == 200:
            return response.json()
        return {"success": False, "message": "Request failed"}
    except Exception as e:
        return {"success": False, "message": str(e)}


def run_workflow(case_name, solver="simpleFoam"):
    """Run complete workflow"""
    try:
        response = requests.post(
            f"{API_BASE}/api/v1/cfd/cases/{case_name}/workflow",
            params={"solver": solver},
            timeout=300,
        )
        if response.status_code == 200:
            return response.json()
        return {"success": False}
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_mesh_quality(case_name):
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


# Main UI
st.title("🧪 CFD Workbench")
st.markdown("**工业级 CFD 仿真工作台** - Powered by OpenFOAM + OpenViking")

# System status
st.sidebar.header("系统状态")
if check_api():
    st.sidebar.success("✅ API 在线")
    info_response = requests.get(f"{API_BASE}/api/v1/cfd/system/info", timeout=5)
    if info_response.status_code == 200:
        info = info_response.json()
        st.sidebar.info(f"Docker: {'✅' if info.get('docker_available') else '❌'}")
        st.sidebar.info(f"OpenFOAM: v10")
else:
    st.sidebar.error("❌ API 离线")
    st.info("请先启动 API 服务: `uvicorn apps.api.main:app`")
    st.stop()

# Main content
tab1, tab2, tab3 = st.tabs(["📋 案例管理", "▶️ 运行仿真", "📊 结果查看"])

with tab1:
    st.header("案例列表")

    cases = get_cases()

    if not cases:
        st.warning("没有找到案例。请先在 OpenFOAM 容器中创建案例。")
        st.code("""
# 在容器中创建案例
docker exec -it cfd-openfoam bash
cp -r /opt/openfoam10/tutorials/incompressible/simpleFoam/pitzDaily /workspace/cases/
        """)
    else:
        for case in cases:
            with st.expander(f"📁 {case['name']}"):
                col1, col2 = st.columns(2)
                with col1:
                    st.write(f"**网格**: {'✅' if case.get('has_mesh') else '❌'}")
                    st.write(f"**系统文件**: {'✅' if case.get('has_system') else '❌'}")
                with col2:
                    st.write(f"**日志文件**: {len(case.get('log_files', []))}")
                    if case.get('log_files'):
                        for log in case.get('log_files', []):
                            st.write(f"  - {log}")

with tab2:
    st.header("运行仿真")

    case_names = [c["name"] for c in cases]
    if case_names:
        selected_case = st.selectbox("选择案例", case_names)

        solver = st.selectbox(
            "求解器",
            ["simpleFoam", "pimpleFoam", "rhoSimpleFoam", "buoyantSimpleFoam"],
        )

        col1, col2 = st.columns(2)

        with col1:
            if st.button("▶️ 运行完整工作流", type="primary", use_container_width=True):
                with st.spinner("运行中..."):
                    result = run_workflow(selected_case, solver)

                    if result.get("success"):
                        st.success(f"✅ 案例 {selected_case} 运行成功!")

                        # Show results
                        if "steps" in result:
                            st.subheader("运行详情")
                            for step, step_result in result["steps"].items():
                                st.write(f"**{step}**: {'✅ 成功' if step_result.get('success') else '❌ 失败'} ({step_result.get('duration', 0):.2f}s)")

                        # Show solver results
                        if "solver_results" in result:
                            solver_results = result["solver_results"]
                            st.subheader("求解器结果")
                            st.write(f"状态: {solver_results.get('completion_status', 'N/A')}")
                            st.write(f"最终残差: {solver_results.get('final_residuals', {})}")

                            residuals = solver_results.get("final_residuals", {})
                            if residuals:
                                st.bar_chart(residuals)
                    else:
                        st.error(f"❌ 运行失败: {result.get('error', 'Unknown error')}")

        with col2:
            if st.button("🔍 检查网格质量", use_container_width=True):
                with st.spinner("检查中..."):
                    quality = get_mesh_quality(selected_case)

                    if quality and "quality" in quality:
                        q = quality["quality"]
                        st.success("网格质量检查完成")

                        col_a, col_b, col_c = st.columns(3)
                        with col_a:
                            st.metric("最大纵横比", f"{q.get('max_aspect_ratio', 'N/A')}")
                        with col_b:
                            st.metric("最大偏斜度", f"{q.get('max_skewness', 'N/A')}")
                        with col_c:
                            st.metric("非正交性", f"{q.get('max_non_orthogonality', 'N/A')}°")

                        if q.get("mesh_ok"):
                            st.success("✅ 网格质量合格")
                    else:
                        st.warning("无法获取网格质量信息")
    else:
        st.info("请先添加案例")

with tab3:
    st.header("结果查看")

    if case_names:
        selected_case = st.selectbox("选择案例", case_names, key="result_case")

        # Get case info
        case_info = get_case_info(selected_case)

        if case_info and case_info.get("exists"):
            st.subheader("案例信息")
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("网格", "✅" if case_info.get("has_mesh") else "❌")
            with col2:
                st.metric("系统文件", "✅" if case_info.get("has_system") else "❌")
            with col3:
                st.metric("日志文件", len(case_info.get("log_files", [])))

            # Log files
            if case_info.get("log_files"):
                st.subheader("日志文件")
                for log in case_info.get("log_files", []):
                    st.write(f"📄 {log}")

            st.subheader("快速操作")
            col_r1, col_r2 = st.columns(2)
            with col_r1:
                if st.button("▶️ 重新运行", use_container_width=True):
                    run_case(selected_case, solver)
                    st.rerun()
            with col_r2:
                if st.button("🔄 刷新状态", use_container_width=True):
                    st.rerun()
        else:
            st.warning("案例不存在")
    else:
        st.info("没有可用案例")

# Footer
st.markdown("---")
st.markdown(
    "**CFD Workbench** | "
    "基于 OpenFOAM v10 + OpenViking | "
    "工业级 CFD 仿真自动化"
)
