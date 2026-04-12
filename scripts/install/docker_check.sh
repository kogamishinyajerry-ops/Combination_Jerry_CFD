#!/bin/bash
# Docker 环境检查脚本
# 用于验证 Docker 安装和 OpenFOAM 容器运行

set -e

echo "==================================="
echo "Docker 环境检查"
echo "==================================="
echo ""

# 检查 Docker 是否安装
echo "1. 检查 Docker 安装..."
if command -v docker &> /dev/null; then
    echo "✅ Docker 已安装: $(docker --version)"
else
    echo "❌ Docker 未安装"
    echo ""
    echo "请先安装 Docker Desktop:"
    echo "  1. 访问 https://www.docker.com/products/docker-desktop/"
    echo "  2. 下载 Apple Silicon 版本"
    echo "  3. 安装并启动 Docker Desktop"
    exit 1
fi

# 检查 Docker 是否运行
echo ""
echo "2. 检查 Docker 运行状态..."
if docker info &> /dev/null; then
    echo "✅ Docker 正在运行"
else
    echo "❌ Docker 未运行"
    echo "请启动 Docker Desktop 应用"
    exit 1
fi

# 检查系统架构
echo ""
echo "3. 系统信息..."
ARCH=$(uname -m)
echo "架构: $ARCH"
if [ "$ARCH" = "arm64" ]; then
    echo "⚠️  Apple Silicon 检测到"
    echo "   x86 容器将使用 Rosetta 模拟"
    echo "   请在 Docker Desktop 设置中启用 Rosetta"
fi

# 测试基础容器
echo ""
echo "4. 测试基础容器..."
if docker run --rm hello-world &> /dev/null; then
    echo "✅ 基础容器运行正常"
else
    echo "❌ 容器运行失败"
    exit 1
fi

# 检查 OpenFOAM 镜像
echo ""
echo "5. 检查 OpenFOAM 镜像..."
OPENFOAM_VERSION="v2312"
if docker images | grep -q "openfoam/openfoam-run-$OPENFOAM_VERSION"; then
    echo "✅ OpenFOAM $OPENFOAM_VERSION 镜像已存在"
else
    echo "⚠️  OpenFOAM 镜像不存在，开始拉取..."
    echo "   这可能需要几分钟..."
    if docker pull openfoam/openfoam-run-$OPENFOAM_VERSION; then
        echo "✅ OpenFOAM 镜像拉取成功"
    else
        echo "❌ OpenFOAM 镜像拉取失败"
        exit 1
    fi
fi

# 测试 OpenFOAM 容器
echo ""
echo "6. 测试 OpenFOAM 容器..."
if docker run --rm openfoam/openfoam-run-$OPENFOAM_VERSION simpleFoam -help | head -1; then
    echo "✅ OpenFOAM 容器运行正常"
else
    echo "❌ OpenFOAM 容器运行失败"
    exit 1
fi

# 检查 Docker 资源配置
echo ""
echo "7. Docker 资源配置..."
MEMORY=$(docker system info | grep "Total Memory" | awk '{print $3}')
CPUS=$(docker system info | grep "CPUs" | awk '{print $2}')
echo "内存: $MEMORY"
echo "CPU: $CPUS"

# 给出建议
echo ""
echo "==================================="
echo "✅ 所有检查通过！"
echo "==================================="
echo ""
echo "建议配置:"
echo "  - 内存: ≥8GB (当前: $MEMORY)"
echo "  - CPU: ≥4核 (当前: $CPUS)"
echo ""
echo "下一步:"
echo "  1. 创建项目专用 Docker 镜像"
echo "  2. 配置数据卷"
echo "  3. 运行集成测试"
echo ""
