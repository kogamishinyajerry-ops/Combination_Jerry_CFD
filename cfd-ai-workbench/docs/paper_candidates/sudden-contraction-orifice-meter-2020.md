# Sudden Contraction / Orifice Meter — RANS Validation (2020+)

> **paper_id**: `sudden-contraction-orifice-meter-2020`
> **tier**: Tier 1
> **priority**: 2
> **project_role**: benchmark case
> **data_status**: ⚠️ 部分完整 — 具体 2020+ DOI 待查；ISO 5167 可作为 reference 数据

---

## 基本信息

| 字段 | 内容 |
|------|------|
| **Title** | Sudden Contraction / Orifice Meter Flow RANS Validation (Re ~ 1000) |
| **Year** | 2020+（具体 DOI 待核实）|
| **Search keywords** | `"orifice meter" "CFD validation" "ISO 5167" 2020` |
| **Target journals** | Measurement Science and Technology, ASME JFE, Experiments in Fluids |
| **Geometry family** | sudden_contraction_orifice |
| **Flow regime** | internal |
| **Steady/Unsteady** | steady-state |
| **Dimensionality** | 2D axisymmetric（平面近似）|
| **Existing benchmark anchor** | 无（需新建）|
| **Existing fixture alignment** | `services/simple_geometry/nozzle_mvp.py`（参考结构）|

---

## 几何参数

| 参数 | 值 | 单位 | 说明 |
|------|---|------|------|
| `upstream_diameter_D1` | TBD | m | 上游管道直径 |
| `downstream_diameter_D2` | TBD | m | 下游管道直径；D2 < D1 |
| `contraction_ratio_beta` | D2/D1 | — | 通常 0.3–0.7 |
| `orifice_diameter_d` | beta × D | m | 孔板孔径（仅 Orifice Meter）|
| `upstream_length_L1` | ≥ 10 × D1 | m | 充分发展所需上游长度 |
| `downstream_length_L2` | ≥ 5 × D2 | m | 下游长度 |

---

## 边界条件

| 边界 | 类型 | 说明 |
|------|------|------|
| **入口** | velocity_inlet 或 **fully_developed_profile** | ⚠️ **复杂点**：推荐 Blasius 边界层剖面注入 |
| **出口** | pressure_outlet | 零表压或指定背压 |
| **管壁** | no_slip_wall | 无滑移 |
| **孔板**（Orifice Meter）| no_slip_wall | 薄板开孔；blockMesh 建模需特殊处理 |

> ⚠️ **主要复杂性**：入口 BC 是 fully-developed profile，比 uniform inlet 复杂。两种处理方式：① 上游管道加长到 20D+（自然发展）；② 直接注入 Blasius 速度剖面。

---

## 关键无量纲数

| 无量纲数 | 值 | 定义 |
|---------|---|------|
| **Re** | ~1000–10000 | Re = U_mean × D_h / nu |
| **Beta ratio** | d/D | 直径比（Orifice Meter 主参数）|
| **Cd（流量系数）** | TBD | 实测 vs 理论流量比 |
| **K（局部阻力系数）** | TBD | K = Δp / (0.5ρU²) |

---

## 可提取指标

| 指标 | 期望值 | 数据来源 | Tolerance |
|------|--------|---------|-----------|
| **discharge_coefficient_Cd** | ISO 5167-2 表格 | ISO 标准 | 5% |
| **pressure_recovery_K** | Darcy-Weisbach | 直接测量 | 10% |
| **velocity_near_contraction** | 收缩平面速度分布 | PIV/LDV 数据 | 定性+定量 |

---

## 与现有 Fixture 的关系

| 现有 Fixture | 物理对比 |
|-------------|---------|
| `nozzle_mvp.py` | Nozzle = 收缩**加速**；本文 = 收缩**阻流** |
| `straight_pipe_mvp.py` | 共同验证管道流的基本建模能力 |

---

## Notes for Codex

1. **与 Nozzle 互补**：Nozzle 讲面积减小→加速；本文讲面积减小→阻力。两者共同构成"面积变化对流动的影响"完整图景。
2. **主要指标 Cd**：ISO 5167 是权威标准，有完整 Cd 表格。即使找不到具体 2020+ 论文，ISO 5167 本身即可作为 validation reference。
3. **入口 BC 是主要难点**：fully-developed profile 比 uniform inlet 复杂。优先尝试方案①（加长上游管道）。
4. **孔板薄板建模**：在 blockMesh 中，孔板是一个开孔的薄壁区域。薄几何建模在 blockMesh 中比较 tricky，需要特殊处理。
5. **收敛区网格**：收缩台阶角落存在流动分离，需要在该区域加密网格。

---

## 后续动作

- [ ] 搜索具体 2020+ DOI：`"orifice meter" "CFD validation" "ISO 5167" 2020` in Measurement Science and Technology
- [ ] 获取 ISO 5167-2 Cd 参考数据表格（或 2020+ 修订版）
- [ ] 确定入口 BC 策略（加长管道 vs. Blasius 注入）
- [ ] 在 `comparison.py` 中新建 `sudden_contraction` benchmark 定义
- [ ] 确认 blockMesh 中孔板薄壁的建模方案
- [ ] 创建 `sudden_contraction_benchmark_mvp.py`
