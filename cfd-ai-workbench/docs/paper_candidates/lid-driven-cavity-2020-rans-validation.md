# Lid-Driven Cavity — RANS Validation Study (Re=1000-5000)

> **paper_id**: `lid-driven-cavity-2020-rans-validation`
> **tier**: Tier 1
> **priority**: 1（首选）
> **project_role**: benchmark case
> **data_status**: ⚠️ 部分完整 — 2020+ DOI 待查；使用 Botella & Peyret 1998 作为 reference 数据

---

## 基本信息

| 字段 | 内容 |
|------|------|
| **Title** | Lid-Driven Cavity RANS Validation Study (Re=1000-5000) |
| **Year** | 2020+（具体 DOI 待核实）|
| **Search keywords** | `"lid-driven cavity" "RANS" "validation" Re=1000 2020` |
| **Target journals** | Physics of Fluids, Experiments in Fluids, Journal of Fluids Engineering |
| **Geometry family** | cavity |
| **Flow regime** | internal |
| **Steady/Unsteady** | steady-state |
| **Dimensionality** | 2D planar（empty front/back）|
| **Existing benchmark anchor** | `lid_driven_cavity`（已定义于 `comparison.py`）|
| **Existing fixture alignment** | `services/simple_geometry/internal_flow_mvp.py`（可复用基类）|

---

## 几何参数（key_geometry_parameters）

| 参数 | 值 | 单位 | 说明 |
|------|---|------|------|
| `cavity_length_L` | 1.0（或物理尺度）| m（归一化或物理）| 方腔边长；无量纲版本 L=1 |
| `cavity_width_W` | = L | m | 方腔宽度；与 L 相等 |
| `cavity_height_H` | = L（或 1 cell 厚）| m | 若 2D extrusion，H = 薄层厚度 |

**几何注释**：方腔是最简单的封闭流道，只有腔体尺寸一个主要参数。无入口管道、无出口管道、无曲面——blockMesh 完全可描述。

---

## 边界条件（boundary_conditions）

| 边界 | 类型 | 值 | 说明 |
|------|------|---|------|
| **顶盖（lid）** | velocity_inlet | `U_lid`（x方向），`v=0, w=0` | 驱动速度；定义 Re = U_lid × L / nu |
| **底壁/侧壁** | no_slip_wall | — | 静止无滑移壁面 |
| **前后平面** | **empty** | — | 关键：enforce 2D planar 假设；不是 symmetry |

> ⚠️ **注意**：前后平面用 `empty`，不是 `symmetry`。`symmetry` 用于自由流边界，`empty` 用于 2D 平板 extrusion 的第三维。

---

## 关键无量纲数

| 无量纲数 | 值 | 定义 | 说明 |
|---------|---|------|------|
| **Re** | 1000–5000 | Re = U_lid × L / nu | Re=1000 最常用；k-epsilon 可用 |
| **Pr** | 空气 ~0.71，水 ~7.1 | 仅热耦合时需要 | 当前 MVP 不涉及传热 |

---

## Solver 兼容性

| 项目 | 兼容情况 |
|------|---------|
| **Solver** | ✅ simpleFoam（steady-state）|
| **Turbulence model** | ✅ k-epsilon（标准或 low-Re）；Re=1000 也可尝试 laminar |
| **Blocks** | 无阻碍 |

> 💡 **Re=1000 是层流/湍流边界**：Re=1000 开始出现湍流，但 k-epsilon 在此 Re 下表现一般。推荐先用 laminar 跑 baseline，再用 low-Re k-epsilon 做对比。

---

## 可提取指标（measurable_outputs）

| 指标 | 期望值 | 数据来源 | Tolerance |
|------|--------|---------|-----------|
| **velocity_centerline_peak** | u/U_lid ≈ 0.15（Re=1000）| Botella & Peyret 1998 spectral DNS | 5% |
| **velocity_profile_Ux** | 全中心线速度剖面 U/U_lid vs y/L | Botella & Peyret 1998 | 5% |
| **corner_vorticity** | 定性：角涡存在和强度 | Gelfgat 2015 | 定性 |

---

## 复现风险评估

| 风险项 | 级别 | 缓解 |
|--------|------|------|
| 具体 2020+ DOI 尚未找到 | 低-中 | 期间可用 Botella & Peyret 1998 作为 ground truth |
| Re=1000 的 3D 效应 | 低 | 明确使用 empty front/back 声明 2D planar 假设 |
| k-epsilon 在 Re=1000 的准确性 | 低 | 先 laminar baseline，再上 k-epsilon |

---

## 复现价值

| 维度 | 评分 |
|------|------|
| **复现价值** | ⭐⭐⭐⭐⭐ |
| **展示价值** | ⭐⭐⭐⭐ |
| **与现有 fixture 协同** | ⭐⭐⭐⭐⭐（复用 internal_flow_mvp.py 基类）|
| **数据完整性** | ⭐⭐⭐⭐（有 Botella & Peyret 1998 参考）|

---

## Notes for Codex（执行提示）

1. **这是封闭腔体**——不需要 inlet/outlet BC，只需要 moving wall BC。这大大简化了 bundle 生成。
2. **顶盖是 uniform velocity BC**（x 方向），不是压力入口。
3. **前后平面用 `empty`**：不是 `symmetry`，不要搞混。
4. **Re=1000 是首选**：先 laminar，再 k-epsilon。
5. **主要对比指标**：`velocity_centerline_peak ≈ 0.15`（与 Botella & Peyret 1998 对比）。
6. **不要用周期性 BC**：这不是周期域。

---

## Notes for Learning Loop（学习闭环）

1. **首要知识点**：封闭腔体流是最简单的内部流基准——比任何管道、台阶、弯管都简单。
2. **核心验证信号**：中心线速度峰值（单一标量，无歧义）。
3. **次要特征**：角涡（辅助验证湍流模型对二次流的预测能力）。
4. **k-epsilon 的局限性**：Re=1000 开始出现湍流，但层流底层仍然存在；标准 k-epsilon 可能会过度预测混合。

---

## 后续动作

- [ ] 搜索具体 2020+ DOI：`"lid-driven cavity" "RANS" "validation" Re=1000 2020` in PoF / Exp. Fluids / JFE
- [ ] 获取权威 Re=1000 速度剖面 reference data（或沿用 Botella & Peyret 1998）
- [ ] 确认 `comparison.py` 中 `lid_driven_cavity` 的 `expected_values` 已填充
- [ ] 创建 `lid_driven_cavity_benchmark_mvp.py`（复用 `internal_flow_mvp.py` 框架）
- [ ] 运行第一次 benchmark replay
- [ ] 生成 `bfs_benchmark_comparison_report.json`
