#!/bin/bash
# CFD Workbench Demo - 启动脚本

set -e

echo "========================================"
echo "🧪 CFD Workbench Demo 启动"
echo "========================================"
echo ""

# 颜色
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# 检查 Docker
echo -e "${YELLOW}1. 检查 Docker 环境...${NC}"
if ! docker info > /dev/null 2>&1; then
    echo -e "${RED}❌ Docker 未运行${NC}"
    echo "请启动 Docker Desktop"
    exit 1
fi
echo -e "${GREEN}✅ Docker 运行正常${NC}"

# 检查 OpenFOAM 容器
echo ""
echo -e "${YELLOW}2. 检查 OpenFOAM 容器...${NC}"
if docker ps | grep -q cfd-openfoam; then
    echo -e "${GREEN}✅ OpenFOAM 容器运行中${NC}"
else
    echo -e "${YELLOW}启动 OpenFOAM 容器...${NC}"
    cd "$(dirname "$0")"
    docker compose -f docker/docker-compose.yml up -d openfoam
    sleep 3
    echo -e "${GREEN}✅ OpenFOAM 容器已启动${NC}"
fi

# 检查/创建 pitzDaily 案例
echo ""
echo -e "${YELLOW}3. 检查测试案例...${NC}"
WORKSPACE=$(docker inspect cfd-openfoam --format='{{range .Mounts}}{{if eq .Destination "/workspace/cases"}}{{.Source}}{{end}}{{end}}')
if [ -z "$WORKSPACE" ]; then
    WORKSPACE="$HOME/Documents/Combination_Jerry_CFD/docker/workspace/cases"
fi

if [ -d "$WORKSPACE/pitzDaily" ]; then
    echo -e "${GREEN}✅ pitzDaily 案例已存在${NC}"
else
    echo -e "${YELLOW}复制 pitzDaily 案例...${NC}"
    docker exec cfd-openfoam sh -c 'cp -r /opt/openfoam10/tutorials/incompressible/simpleFoam/pitzDaily /workspace/cases/'
    echo -e "${GREEN}✅ 案例已复制${NC}"
fi

# 安装依赖
echo ""
echo -e "${YELLOW}4. 检查 Python 依赖...${NC}"
if command -v uv > /dev/null; then
    echo -e "${GREEN}✅ uv 已安装${NC}"
else
    echo -e "${YELLOW}安装 uv...${NC}"
    curl -LsSf https://astral.sh/uv/install.sh | sh
    source $HOME/.local/bin/env
fi

# 激活虚拟环境并安装依赖
echo ""
echo -e "${YELLOW}5. 设置 Python 环境...${NC}"
cd "$(dirname "$0")/cfd-ai-workbench"
source $HOME/.local/bin/env
source $HOME/.openviking/venv/bin/activate
export PYTHONPATH=$PWD:$PYTHONPATH

# 安装额外依赖
pip install streamlit requests fastapi uvicorn -q

# 启动 API
echo ""
echo -e "${YELLOW}6. 启动 API 服务...${NC}"
echo -e "${GREEN}API 地址: http://localhost:8000${NC}"
echo -e "${GREEN}API 文档: http://localhost:8000/docs${NC}"
nohup uvicorn apps.api.main:app --host 0.0.0.0 --port 8000 > /tmp/cfd-api.log 2>&1 &
API_PID=$!
echo "API PID: $API_PID"

# 等待 API 启动
sleep 3

# 检查 API
if curl -s http://localhost:8000/api/v1/cfd/health > /dev/null 2>&1; then
    echo -e "${GREEN}✅ API 服务已启动${NC}"
else
    echo -e "${RED}❌ API 服务启动失败${NC}"
    echo "查看日志: tail -f /tmp/cfd-api.log"
fi

# 启动 Web UI
echo ""
echo -e "${YELLOW}7. 启动 Web UI...${NC}"
echo -e "${GREEN}Web UI 地址: http://localhost:8501${NC}"
nohup streamlit run apps/web/cfd_app.py --server.port 8501 --server.address 0.0.0.0 > /tmp/cfd-web.log 2>&1 &
WEB_PID=$!
echo "Web UI PID: $WEB_PID"

echo ""
echo "========================================"
echo -e "${GREEN}🎉 CFD Workbench Demo 启动完成！"
echo "========================================"
echo ""
echo "访问地址:"
echo "  🌐 Web UI:  http://localhost:8501"
echo "  📖 API:     http://localhost:8000"
echo "  📚 Docs:    http://localhost:8000/docs"
echo ""
echo "测试案例: pitzDaily"
echo ""
echo "停止服务:"
echo "  kill $API_PID $WEB_PID"
echo ""

# 保存 PIDs
echo "$API_PID" > /tmp/cfd-api.pid
echo "$WEB_PID" > /tmp/cfd-web.pid
