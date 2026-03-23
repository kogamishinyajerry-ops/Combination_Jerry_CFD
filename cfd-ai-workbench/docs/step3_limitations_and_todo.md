# Step 3 已知限制与 TODO

## v1 已知限制

### Geometry Healer

| Action | v1 限制 | v2 计划 |
|--------|--------|--------|
| `heal_shapes` | 仅分析模式，不执行实际修复 | 完整 ShapeFix_Shape 集成 |
| `sew_faces` | 仅分析模式 | 实际面缝合操作 |
| `remove_duplicates` | 仅基于体积/位置的简单检测 | 拓扑相似度分析 |
| `tolerance_repair` | 仅分析模式 | 容差重新计算 |
| `small_feature_cleanup` | 仅分析模式 | 实际特征移除 |

### Domain Builder

| 模式 | v1 限制 | v2 计划 |
|------|--------|--------|
| `external_flow` | 简单包围盒膨胀 | 智能边界检测，复杂包络 |
| `internal_flow` | 简化腔体检测 | 完整拓扑腔体提取 |
| 边界分类 | 保守的默认假设 | 基于几何分析的智能分类 |

### 其他限制

1. **OpenCASCADE 依赖**: 需要 `pythonocc-core`，某些平台安装困难
2. **大文件处理**: 未优化大 CAD 文件的内存使用
3. **并行处理**: 未利用多核 CPU 进行几何操作
4. **错误恢复**: 失败后难以恢复到中间状态
5. **几何验证**: 依赖 OCCT 的 BRepCheck，可能漏掉某些问题

## TODO - v2/v3

### 短期 (v2)

- [ ] 实现实际的几何修复操作（非分析模式）
- [ ] 改进内部流腔体检测算法
- [ ] 添加更多边界类型检测（periodic, cyclic 等）
- [ ] 支持用户指定 inlet/outlet 位置
- [ ] 添加几何可视化（生成预览图）
- [ ] 支持批量 healing/domain 操作

### 中期 (v3)

- [ ] 添加基于 AI 的边界类型预测
- [ ] 支持多区域内部流（复杂装配）
- [ ] 添加几何简化选项（减少面数）
- [ ] 支持局部 healing（仅修复问题区域）
- [ ] 添加 healing/domain 操作的回滚功能

### 长期

- [ ] WebAssembly 版本 OCCT 用于浏览器端可视化
- [ ] 分布式几何处理（大模型）
- [ ] 自动生成 CFD 设置建议
- [ ] 与 CAD 软件直接集成插件

## 测试覆盖

### 当前状态

| 模块 | 单元测试 | 集成测试 | E2E 测试 |
|------|---------|---------|---------|
| geometry_healer | ✅ | ⚠️ 部分覆盖 | ❌ |
| domain_builder | ✅ | ⚠️ 部分覆盖 | ❌ |
| adapters/occ | ⚠️ 基础覆盖 | ❌ | ❌ |
| API routes | ✅ Mock测试 | ❌ | ❌ |

### 需要补充的测试

```bash
# 单元测试
pytest tests/geometry_healer/test_service.py -v
pytest tests/domain_builder/test_service.py -v

# 集成测试（需要真实 CAD 文件）
pytest tests/integration/test_healing_workflow.py -v
pytest tests/integration/test_domain_workflow.py -v

# API 测试
pytest tests/test_api/test_healing.py -v
pytest tests/test_api/test_domain.py -v
```

## 性能指标

### 目标

| 操作 | 输入规模 | 目标时间 |
|------|---------|---------|
| Quality Check | 10K faces | < 30s |
| Healing | 10K faces | < 60s |
| Domain Build (external) | 10K faces | < 45s |
| Domain Build (internal) | 10K faces | < 90s |

### 当前 v1 性能

| 操作 | 输入规模 | 实际时间 |
|------|---------|---------|
| Quality Check | 1K faces | ~5s |
| Healing (分析模式) | 1K faces | ~10s |
| Domain Build (external) | 1K faces | ~15s |
| Domain Build (internal) | 1K faces | ~20s |

## 兼容性

### 支持的 CAD 格式

- **STEP (.step, .stp)**: ✅ 完全支持
- **IGES (.iges, .igs)**: ✅ 基本支持
- **BREP (.brep)**: ✅ 完全支持
- **SAT/ACIS**: ❌ 计划中
- ** Parasolid**: ❌ 计划中

### Python 版本

- **最低**: Python 3.11
- **推荐**: Python 3.12
- **测试**: 3.11, 3.12

### 操作系统

- **Linux**: ✅ 完全支持（推荐）
- **Windows**: ✅ 支持
- **macOS**: ⚠️ 有限支持（OCCT 安装可能有问题）

## 错误处理

### 结构化错误返回

所有 adapter 层操作返回 `HealingResult` 或 `DomainResult`，包含：

- `success`: bool
- `error_type`: 枚举类型（如 `DomainBuildError`）
- `error_details`: 详细错误信息
- `before_metrics`/`after_metrics`: 操作前后的指标

### 失败重试策略

```python
# 临时失败 - 自动重试
if error_type in [TimeoutError, ConnectionError]:
    retry(max_attempts=3, backoff=exponential)

# 永久失败 - 返回结构化错误
if error_type in [InvalidGeometry, UnsupportedFormat]:
    return Result(success=False, error_type=..., error_details=...)
```
