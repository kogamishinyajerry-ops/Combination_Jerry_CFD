# CFD AI Workbench - 基于 OpenFOAM v10 的开发环境
# Apple Silicon Mac + Docker Desktop

FROM openfoam/openfoam10-paraview510

# 设置工作目录
WORKDIR /workspace

# 创建项目目录结构
RUN mkdir -p /workspace/cases /workspace/projects /workspace/artifacts

# 设置环境变量
ENV WM_PROJECT_VERSION=10
ENV FOAM_RUN=/workspace/cases
ENV PYTHONUNBUFFERED=1

# 默认命令：显示欢迎信息后进入 bash
CMD ["/bin/sh", "-c", "/entry.sh"]
