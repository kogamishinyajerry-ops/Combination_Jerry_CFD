# CFD Paper Reproduction Candidate Index

> **Document Purpose**: Master index of all normalized paper candidates for CFD-AI Workbench reproduction, learning, and knowledge入库.
> **Scope**: 2020+ publications with explicit CFD RANS validation data, compatible with simpleFoam + blockMesh constraints.
> **Last Updated**: 2026-03-30

## Navigation Role

This document is research and candidate memory, not the whole strategy by itself.

Use it together with:

- [`PROJECT_STATUS_BOARD.md`](./PROJECT_STATUS_BOARD.md) for what the project is actually prioritizing now
- [`PAPER_REPRODUCTION_PROGRAM.md`](./PAPER_REPRODUCTION_PROGRAM.md) for the formal reproduction lifecycle
- [`DEFINITION_OF_DONE.md`](./DEFINITION_OF_DONE.md) for when a candidate really becomes a blueprint, a runnable case, a validation package, or a learned case
- [`EXTERNAL_MEMORY_SYSTEM.md`](./EXTERNAL_MEMORY_SYSTEM.md) for where normalized paper knowledge sits in the broader memory model

---

## Tier 1 — Ready for Reproduction（优先复现）

### 1. Lid-Driven Cavity RANS Validation（Re=1000）

| 属性 | 值 |
|------|---|
| **Paper ID** | `lid-driven-cavity-2020-rans-validation` |
| **Priority** | 1（首选）|
| **Geometry Family** | cavity |
| **Dimensionality** | 2D planar（empty front/back）|
| **Flow Regime** | internal, steady-state |
| **Reproduction Risk** | 低 |
| **Validation Value** | 5/5 |
| **Normalization Status** | ✅ Markdown + JSON 均已完成 |
| **Primary Metric** | `velocity_centerline_peak`（u/U_lid ≈ 0.15，Botella & Peyret 1998）|
| **Existing Fixture** | `internal_flow_mvp.py` orchestration can be reused partially; dedicated cavity specialization is still needed |
| **DOI Status** | ⚠️ 2020+ DOI 待查（可用 Botella & Peyret 1998 作为 ground truth）|
| **Blueprint Status** | ✅ `docs/LID_DRIVEN_CAVITY_CASE_BLUEPRINT.md` |

**核心优势**：
- 封闭腔体，无 inlet/outlet BC 复杂性
- 单一标量验证指标（中心线速度峰值），无歧义
- 几何简单（单一矩形块），blockMesh 完全可描述
- Re=1000 为 laminar/turbulent 边界，k-epsilon 和 laminar 均可对比

**文件路径**：
- Markdown: `docs/paper_candidates/lid-driven-cavity-2020-rans-validation.md`
- JSON: `docs/paper_candidates/json/lid-driven-cavity-2020-rans-validation.json`

---

### 2. Sudden Contraction / Orifice Meter（Re~1000）

| 属性 | 值 |
|------|---|
| **Paper ID** | `sudden-contraction-orifice-meter-2020` |
| **Priority** | 2 |
| **Geometry Family** | sudden_contraction_orifice |
| **Dimensionality** | 2D axisymmetric（平面近似）|
| **Flow Regime** | internal, steady-state |
| **Reproduction Risk** | 中 |
| **Validation Value** | 4/5 |
| **Normalization Status** | ✅ Markdown + JSON 均已完成 |
| **Primary Metric** | `discharge_coefficient_Cd`（ISO 5167-2 参考数据）|
| **Existing Fixture** | `nozzle_mvp.py` |
| **DOI Status** | ⚠️ 2020+ DOI 待查（可用 ISO 5167-2 作为 validation reference）|

**核心优势**：
- 面积收缩阻流与 nozzle（面积收缩加速）形成互补，完整理解面积比效应
- Cd 是 ISO 标准量，有权威参考数据表
- 收缩台阶角落存在流动分离，考验网格收敛性

**主要复杂性**：
- 入口 BC fully-developed profile（比 uniform inlet 复杂）
- 薄孔板几何在 blockMesh 中建模需要特殊处理

**文件路径**：
- Markdown: `docs/paper_candidates/sudden-contraction-orifice-meter-2020.md`
- JSON: `docs/paper_candidates/json/sudden-contraction-orifice-meter-2020.json`

---

### 3. Curved Duct / 90° Elbow Secondary Flow（Dean Vortex）

| 属性 | 值 |
|------|---|
| **Paper ID** | `curved-duct-elbow-secondary-flow-2020` |
| **Priority** | 3（进阶首选）|
| **Geometry Family** | curved_duct_elbow |
| **Dimensionality** | **3D（完全 3D — 不可用 2D 近似）** |
| **Flow Regime** | internal, steady-state |
| **Reproduction Risk** | 高（medium-high）|
| **Validation Value** | 4/5 |
| **Normalization Status** | ✅ Markdown + JSON 均已完成 |
| **Primary Metric** | `secondary_flow_velocity_contour`（Dean 涡旋对，定性）+ `pressure_drop_across_bend`（定量）|
| **Existing Fixture** | `elbow_duct_mvp.py` |
| **DOI Status** | ⚠️ 2020+ DOI 待查（可用 Taylor et al. JFM 1990 作为方法论参考）|

**核心优势**：
- Dean 涡旋是曲管流动的标志性物理，与现有 elbow_duct_mvp 形成物理深度扩展
- 多块结构网格弯曲几何建模，是 CFD 从业者的重要技能
- 验证指标：截面速度矢量（定性）+ 压力损失系数 K（定量）

**主要复杂性**（Tier 1 最高）：
- 完全 3D 案例，网格量远大于 2D
- 弯曲段需要多块网格逼近（4-16 个块）或 `arc` 关键字
- 入口 fully-developed BC 需要 20D+ 直管段

**与 elbow_duct_mvp.py 的关系**：现有 fixture 是简单 90° 弯管；本文在同样几何基础上增加 Dean vortex 物理（De > ~11.6 时显著）

**文件路径**：
- Markdown: `docs/paper_candidates/curved-duct-elbow-secondary-flow-2020.md`
- JSON: `docs/paper_candidates/json/curved-duct-elbow-secondary-flow-2020.json`

---

## Tier 2 — Follow-up（后续跟进）

> 复现完 Tier 1 后考虑

| Paper ID | 名称 | 优先级 | 几何Family | 状态 |
|----------|------|--------|------------|------|
| `square-cylinder-wake-2020` | Square Cylinder Wake（方柱尾迹）| 4 | square_cylinder_wake | 候选，待规范化 |
| `subsonic-diffuser-2020` | Subsonic Diffuser（亚音速扩压管）| 5 | diffuser | 候选，待规范化 |
| `low-re-turbulent-channel-2020` | Low-Re Turbulent Channel（低雷诺数湍流通道）| 6 | channel | 候选，待规范化 |

---

## Tier 3 — Deferred（暂缓）

> 当前项目阶段暂不处理

| Paper ID | 名称 | 优先级 | 原因 |
|----------|------|--------|------|
| `airfoil-steady-AoA-2020` | Airfoil Steady AoA（翼型定常攻角）| 7 | 需要 snappyHexMesh，远超 simpleFoam + blockMesh 范围 |
| `heat-transfer-coupled-2020` | Heat Transfer Coupled（传热耦合）| 8 | 需要耦合 scalar 方程，simpleFoam 热力学配置复杂 |

---

## Historical References（历史参考，不计入 2020+ 筛选）

> 以下文献作为**方法论参考**，不作为 2020+ 筛选目标：

| 文献 | 用途 | 说明 |
|------|------|------|
| Armaly et al. 1983 | Backward-Facing Step 实验基准 | 3D BFS 分离气泡，Re = 100–10000 |
| Durst et al. 1992 | BFS 层流/湍流过渡 | Re = 200–8000 |
| Botella & Peyret 1998 | Lid-Driven Cavity 光谱 DNS | Re=1000–5000 速度剖面基准数据 |
| Taylor et al. JFM 1990 | Curved Duct Dean Vortex | Dean 不稳定性阈值 De_crit ≈ 11.6 |
| Moser et al. 1998 | 湍流通道 DNS | 低雷诺数湍流建模验证 |

---

## Reproduction Readiness Checklist

| Case | Normalized | Fixture Alignment | DOI Verified | BC Strategy | Mesh Strategy | Ready? |
|------|-----------|-------------------|--------------|-------------|---------------|--------|
| Lid-Driven Cavity | ✅ | 🟡 internal-flow orchestration only | ⚠️ | 🟡 moving-lid + closed-cavity mapping | ✅ | 🟡 blueprint ready |
| Sudden Contraction | ✅ | ✅ nozzle_mvp.py | ⚠️ | ⚠️ fully-developed | ⚠️ thin plate | 🟡 |
| Curved Duct Dean | ✅ | ✅ elbow_duct_mvp.py | ⚠️ | ⚠️ fully-developed | ⚠️ multi-block 3D | 🟡 |
| Square Cylinder | ⏳ | ⏳ | ⏳ | ⏳ | ⏳ | ❌ |
| Subsonic Diffuser | ⏳ | ⏳ | ⏳ | ⏳ | ⏳ | ❌ |
| Low-Re Channel | ⏳ | ⏳ | ⏳ | ⏳ | ⏳ | ❌ |

**图例**：
- ✅ = 已完成/已确认
- 🟡 = 部分完成，待确认
- ⏳ = 待处理
- ❌ = 尚未开始

---

## Index File Structure

```
docs/paper_candidates/
├── json/
│   ├── lid-driven-cavity-2020-rans-validation.json   ✅
│   ├── sudden-contraction-orifice-meter-2020.json   ✅
│   └── curved-duct-elbow-secondary-flow-2020.json   ✅
├── lid-driven-cavity-2020-rans-validation.md        ✅
├── sudden-contraction-orifice-meter-2020.md          ✅
├── curved-duct-elbow-secondary-flow-2020.md         ✅
└── paper_candidate_manifest.json                     ✅ (machine-readable manifest)
```

---

## How to Use This Index

### For Reproduction（复现）
1. Start with **Lid-Driven Cavity**（Priority 1）— lowest risk, highest learning value
2. Progress to **Sudden Contraction**（Priority 2）— adds BC complexity
3. Then **Curved Duct**（Priority 3）— adds 3D geometry complexity

### For Knowledge入库
- Each normalized Markdown file contains `notes_for_codex`（execution hints）and `notes_for_learning_loop`（learning points）
- Each normalized JSON file contains machine-consumable `blockmesh_parameters` for code generation

### For Codex/GPT-5.4 Integration
- Use JSON files for programmatic consumption（slugs, geometry_family, boundary_conditions, measurable_outputs）
- Use Markdown files for human review and learning
- Key fields for Codex: `notes_for_codex`, `blockmesh_parameters`, `boundary_conditions`, `solver_compatibility`
