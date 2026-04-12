# OpenViking 驱动开发 - Phase 1.2

## 开发目标

实现 OpenFOAM Docker Adapter，将 OpenFOAM 求解器集成到 CFD-AI Workbench 架构中。

## 架构决策

### 1. Adapter 模式选择

采用 **Adapter Pattern**，原因：
- 解耦核心逻辑与 OpenFOAM 实现
- 便于后续支持其他求解器（ANSYS Fluent, COMSOL等）
- 测试时可使用 Mock Adapter

### 2. Docker vs 直接安装

**选择: Docker 容器**
- ✅ 环境隔离，版本一致
- ✅ 跨平台支持（Mac/Linux/Windows）
- ✅ 易于部署和扩展
- ⚠️ 性能略低（约10-15%），但可接受

### 3. Python API 设计

```python
class OpenFOAMAdapter:
    """OpenFOAM Docker Adapter"""

    def __init__(self, container_name: str = "cfd-openfoam"):
        self.container = container_name

    def run_blockMesh(self, case_path: str) -> BlockMeshResult
    def run_snappyHexMesh(self, case_path: str, config: dict) -> SnappyResult
    def run_solver(self, case_path: str, solver: str) -> SolverResult
    def parse_log(self, log_path: str) -> LogData
```

## 实现计划

### Phase 1: 基础功能
- [ ] `adapters/openfoam/__init__.py`
- [ ] `adapters/openfoam/docker_client.py` - Docker 交互
- [ ] `adapters/openfoam/mesh_ops.py` - 网格操作
- [ ] `adapters/openfoam/solver_ops.py` - 求解器操作

### Phase 2: 高级功能
- [ ] 日志解析
- [ ] 进度监控
- [ ] 错误分类
- [ ] 结果提取

## 技术细节

### Docker 卷挂载
```
宿主机路径 → 容器内路径
~/OpenFOAM/cases → /workspace/cases
```

### OpenFOAM 环境变量
```bash
source /opt/openfoam10/etc/bashrc
```

### 关键命令
```bash
blockMesh          # 基础网格生成
snappyHexMesh      # 复杂几何网格
simpleFoam         # 稳态不可压求解器
pimpleFoam        # 瞬态求解器
checkMesh          # 网格质量检查
```

## 决策记录

| 日期 | 决策 | 理由 |
|------|------|------|
| 2026-03-23 | Docker Adapter 模式 | 解耦、跨平台、易测试 |
| 2026-03-23 | v10 版本 | 稳定、包含 ParaView |
