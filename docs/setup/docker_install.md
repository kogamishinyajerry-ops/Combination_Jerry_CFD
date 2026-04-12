# Docker Desktop 安装指南 - Apple Silicon Mac

## 为什么需要 Docker？

OpenFOAM 运行在 Linux 环境中。Docker 允许我们在 Mac 上运行 Linux 容器，提供：
- 隔离的 OpenFOAM 环境
- 一致的开发和生产环境
- 易于部署和扩展

## 安装步骤

### 1. 下载 Docker Desktop

访问 Docker 官网下载 Apple Silicon 版本：
https://www.docker.com/products/docker-desktop/

或直接下载：
https://desktop.docker.com/main/main/arm64/Docker.dmg

### 2. 安装

```bash
# 1. 打开下载的 Docker.dmg 文件
# 2. 将 Docker 拖到 Applications 文件夹
# 3. 从 Launchpad 启动 Docker

# 或使用命令行（高级）
hdiutil attach ~/Downloads/Docker.dmg
cp -r /Volumes/Docker/Docker.app /Applications
hdiutil detach /Volumes/Docker
open /Applications/Docker.app
```

### 3. 首次启动配置

首次启动时，Docker 会要求：
1. 授权（输入密码）
2. 选择使用场景（建议选择"软件开发"）
3. 启用 Kubernetes（可选，暂时不需要）

### 4. 验证安装

```bash
# 检查 Docker 版本
docker --version

# 检查 Docker 是否运行
docker info

# 运行测试容器
docker run --rm hello-world
```

## 针对 Apple Silicon 的特殊配置

### 启用 Rosetta for x86 容器

OpenFOAM 官方镜像主要为 x86 架构构建。需要启用 Rosetta：

```bash
# 打开 Docker Desktop
# Settings → General → 选择 "Use Rosetta for x86/amd64 emulation on Apple Silicon"
```

### 配置资源限制

```bash
# Docker Desktop → Settings → Resources
# 推荐配置：
# - CPUs: 4+
# - Memory: 8GB+
# - Disk: 50GB+
```

## OpenFOAM Docker 镜像

### 使用官方镜像

```bash
# OpenFOAM v2312 (x86，会使用 Rosetta 模拟)
docker pull openfoam/openfoam-run-v2312

# OpenFOAM v2406
docker pull openfoam/openfoam-run-v2406
```

### 验证 OpenFOAM

```bash
# 运行 OpenFOAM 容器
docker run --rm openfoam/openfoam-run-v2312

# 在容器内检查 OpenFOAM
docker run --rm -it openfoam/openfoam-run-v2312 bash
simpleFoam --help
exit
```

## 性能考虑

在 Apple Silicon 上运行 x86 容器会有性能损失（约20-30%）。
如果性能是关键，考虑：

1. **原生 ARM64 Linux VM**（需要更多配置）
2. **远程 Linux 服务器**（最佳性能）
3. **等待 OpenFOAM ARM64 支持**（正在开发中）

## 下一步

安装完成后，我们将：
1. 创建 CFD 项目专用的 Docker 镜像
2. 配置数据卷用于 case 交换
3. 集成到项目的工作流中

---

## 故障排除

### Docker 启动失败
```bash
# 完全卸载并重装
# /Applications/Docker.app → 完全退出
rm -rf ~/Library/Containers/com.docker.docker
rm -rf ~/.docker
# 重新安装
```

### 权限问题
```bash
# 确保用户在 docker 组中
sudo dseditgroup -o edit -a $USER -t user docker
```

### 网络问题
```bash
# Docker Desktop → Settings → Network
# 确保网络模式正确
```

---

**安装完成后，请运行以下命令验证：**
```bash
docker --version
docker run --rm hello-world
docker run --rm openfoam/openfoam-run-v2312 simpleFoam --version
```
