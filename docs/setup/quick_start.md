# 🚀 工业级 CFD 软件 - 快速开始

## 当前状态

✅ 你已完成：
1. OpenViking 配置（本地知识库）
2. CFD 项目分析（44,664行代码，8个Step完成）
3. 工业级路线图制定（6个月计划）
4. Docker 环境配置准备

## 📋 立即开始的5个步骤

### Step 1: 安装 Docker Desktop（10分钟）

```bash
# 下载地址
https://desktop.docker.com/main/main/arm64/Docker.dmg

# 或使用 Homebrew Cask
brew install --cask docker
```

**重要配置**：
- 启用 Rosetta: Settings → General → Use Rosetta for x86/amd64 emulation
- 资源配置: 4+ CPUs, 8+ GB 内存

### Step 2: 验证环境（5分钟）

```bash
# 运行检查脚本
cd ~/Documents/Combination_Jerry_CFD
./scripts/install/docker_check.sh
```

### Step 3: 启动开发环境（5分钟）

```bash
# 启动所有服务
cd ~/Documents/Combination_Jerry_CFD
./scripts/docker_dev.sh start

# 查看状态
./scripts/docker_dev.sh status
```

### Step 4: 进入 OpenFOAM 容器（2分钟）

```bash
# 进入容器
./scripts/docker_dev.sh shell

# 在容器内验证
simpleFoam -version
ls /data/cases
```

### Step 5: 运行第一个测试（10分钟）

```bash
# 在容器内
cd /home/ofuser/workbench
pytest tests/integration/test_real_openfoam.py -v
```

## 🎯 Week 1 目标

**目标**：第一个真实 Case 成功运行

- [ ] Docker 环境就绪
- [ ] OpenFOAM 容器验证
- [ ] 第一个集成测试通过
- [ ] 失败模式文档建立

## 📚 关键文档

| 文档 | 路径 | 用途 |
|------|------|------|
| 工业级路线图 | `INDUSTRIAL_UPGRADE_ROADMAP.md` | 6个月计划 |
| Docker 安装 | `docs/setup/docker_install.md` | 安装指南 |
| 快速开始 | `docs/setup/quick_start.md` | 本文档 |
| Docker Compose | `docker/docker-compose.yml` | 服务配置 |

## 🛠️ 常用命令

```bash
# Docker 环境
./scripts/docker_dev.sh start     # 启动服务
./scripts/docker_dev.sh stop      # 停止服务
./scripts/docker_dev.sh status    # 查看状态
./scripts/docker_dev.sh logs      # 查看日志
./scripts/docker_dev.sh shell     # 进入容器

# 开发
./scripts/docker_dev.sh test      # 运行测试
./scripts/docker_dev.sh build     # 重新构建
./scripts/docker_dev.sh clean     # 清理环境
```

## 🔍 故障排除

### Docker 无法启动
```bash
# 检查 Docker Desktop 是否运行
docker info

# 启动 Docker Desktop
open -a Docker
```

### 容器启动失败
```bash
# 查看日志
./scripts/docker_dev.sh logs

# 重新构建
./scripts/docker_dev.sh build
```

### 权限问题
```bash
# 修复文件权限
sudo chown -R $USER ~/Documents/Combination_Jerry_CFD
```

## 📞 下一步

1. **完成 Docker 安装** → 告诉我"安装完成"
2. **运行检查脚本** → 分享结果
3. **启动开发环境** → 开始第一个测试

---

**准备好了吗？让我们开始吧！** 🚀
