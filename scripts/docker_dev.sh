#!/bin/bash
# CFD AI Workbench - Docker 开发环境启动脚本

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 项目根目录
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

echo -e "${GREEN}========================================"
echo "CFD AI Workbench - Docker 环境"
echo "========================================${NC}"
echo ""

# 检查 Docker
if ! command -v docker &> /dev/null; then
    echo -e "${RED}❌ Docker 未安装${NC}"
    echo "请先安装 Docker Desktop:"
    echo "  https://www.docker.com/products/docker-desktop/"
    exit 1
fi

# 检查 Docker Compose
if ! docker compose version &> /dev/null; then
    echo -e "${RED}❌ Docker Compose 未安装${NC}"
    exit 1
fi

# 显示菜单
show_menu() {
    echo -e "${GREEN}可用命令:${NC}"
    echo "  1) start    - 启动所有服务"
    echo "  2) stop     - 停止所有服务"
    echo "  3) restart  - 重启服务"
    echo "  4) status   - 查看服务状态"
    echo "  5) logs     - 查看日志"
    echo "  6) shell    - 进入 OpenFOAM 容器"
    echo "  7) build    - 重新构建镜像"
    echo "  8) clean    - 清理所有容器和卷"
    echo "  9) test     - 运行集成测试"
    echo "  0) exit     - 退出"
    echo ""
}

# 启动服务
start_services() {
    echo -e "${GREEN}启动服务...${NC}"
    cd "$PROJECT_ROOT/docker"
    docker compose up -d

    echo ""
    echo -e "${GREEN}服务已启动！${NC}"
    echo ""
    docker compose ps
}

# 停止服务
stop_services() {
    echo -e "${YELLOW}停止服务...${NC}"
    cd "$PROJECT_ROOT/docker"
    docker compose down
    echo -e "${GREEN}服务已停止${NC}"
}

# 重启服务
restart_services() {
    echo -e "${YELLOW}重启服务...${NC}"
    stop_services
    sleep 2
    start_services
}

# 查看状态
show_status() {
    echo -e "${GREEN}服务状态:${NC}"
    echo ""
    cd "$PROJECT_ROOT/docker"
    docker compose ps
    echo ""

    echo -e "${GREEN}容器资源使用:${NC}"
    docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}"
}

# 查看日志
show_logs() {
    cd "$PROJECT_ROOT/docker"

    echo -e "${GREEN}可用服务:${NC}"
    echo "  1) openfoam"
    echo "  2) postgres"
    echo "  3) redis"
    echo "  4) minio"
    echo "  5) all"
    echo ""
    read -p "选择要查看的服务 (默认: all): " service

    case $service in
        1) docker compose logs -f openfoam ;;
        2) docker compose logs -f postgres ;;
        3) docker compose logs -f redis ;;
        4) docker compose logs -f minio ;;
        5) docker compose logs -f ;;
        *) docker compose logs -f ;;
    esac
}

# 进入容器
enter_shell() {
    echo -e "${GREEN}进入 OpenFOAM 容器...${NC}"
    cd "$PROJECT_ROOT/docker"
    docker compose exec openfoam bash
}

# 构建镜像
build_images() {
    echo -e "${YELLOW}构建镜像...${NC}"
    cd "$PROJECT_ROOT/docker"
    docker compose build --no-cache
    echo -e "${GREEN}镜像构建完成${NC}"
}

# 清理
clean_all() {
    echo -e "${RED}⚠️  警告: 这将删除所有容器、卷和镜像！${NC}"
    read -p "确定要继续吗? (yes/no): " confirm

    if [ "$confirm" = "yes" ]; then
        cd "$PROJECT_ROOT/docker"
        docker compose down -v
        docker system prune -a
        echo -e "${GREEN}清理完成${NC}"
    else
        echo "已取消"
    fi
}

# 运行测试
run_tests() {
    echo -e "${GREEN}运行集成测试...${NC}"
    cd "$PROJECT_ROOT/docker"

    # 检查服务是否运行
    if ! docker compose ps | grep -q "openfoam.*Up"; then
        echo "服务未运行，先启动服务..."
        docker compose up -d
        sleep 10
    fi

    # 运行测试
    docker compose exec openfoam bash -c "
        cd /home/ofuser/workbench
        pytest tests/integration/ -v
    "
}

# 主循环
if [ $# -eq 0 ]; then
    # 交互模式
    while true; do
        show_menu
        read -p "选择操作 (0-9): " choice

        case $choice in
            1) start_services ;;
            2) stop_services ;;
            3) restart_services ;;
            4) show_status ;;
            5) show_logs ;;
            6) enter_shell ;;
            7) build_images ;;
            8) clean_all ;;
            9) run_tests ;;
            0) echo "再见！"; exit 0 ;;
            *) echo -e "${RED}无效选择${NC}" ;;
        esac

        echo ""
        read -p "按 Enter 继续..."
        clear
    done
else
    # 命令行模式
    case $1 in
        start) start_services ;;
        stop) stop_services ;;
        restart) restart_services ;;
        status) show_status ;;
        logs) show_logs ;;
        shell) enter_shell ;;
        build) build_images ;;
        clean) clean_all ;;
        test) run_tests ;;
        *)
            echo "用法: $0 {start|stop|restart|status|logs|shell|build|clean|test}"
            exit 1
            ;;
    esac
fi
