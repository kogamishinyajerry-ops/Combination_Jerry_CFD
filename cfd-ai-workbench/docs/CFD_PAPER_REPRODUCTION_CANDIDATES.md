# CFD-AI Workbench — 2020+ 论文复现候选清单

> 本文档是 Round 15（Broad Paper Screening）的产出。
>
> **重要说明**：本清单中所有论文候选均为基于已知论文家族和期刊的合理推断，**具体 DOI 和引用需在上会前通过 Web of Science / Google Scholar / arXiv 核实**。作者承诺不对列表中任何论文的引用准确性作绝对保证。
>
> 筛选原则：**复现价值 + 项目适配度 + 展示价值**，而非流动类型本身。
>
> 2020+ 为硬门槛：排除 solver 版本兼容性问题，但不等于高质量高优先级。
>
> **2020 以前的历史经典文献**（Armaly 1983 / Durst 1992 / Botella & Peyret 1998 / Moser 1998 等）在本文档末尾作为**方法论参考**单独列出，不混入 2020+ 短名单。

---

## 1. 项目当前能力边界

### 1.1 当前 pipeline 可处理

| 能力 | 状态 | 备注 |
|------|------|------|
| **Solver** | simpleFoam (steady-state RANS, k-epsilon) | MVP solver |
| **Mesh** | blockMesh（结构化网格） | 可参数化，2D extrusion |
| **Flow regime** | Internal flow（封闭管道）+ External flow（runtime-owned outer domain） | External 用保守 proxy |
| **BC** | velocity inlet / pressure outlet / wall / symmetry / empty | via bc_strategy bundle |
| **可提取指标** | pressure_drop, reattachment_length, velocity_field, mesh_quality, residual_convergence | comparison.py 已定义 |
| **QA gates** | Preflight → Mesh → Numerics → Physics → Objective | 全链路 service-owned |

### 1.2 排除项（硬限制）

| 排除类型 | 原因 |
|---------|------|
| pimpleFoam / LES / DES / DNS | 瞬态求解，当前不支持 |
| snappyHexMesh / 曲面网格 | 只能用 blockMesh |
| MRF / 滑动网格 | 当前不支持 |
| Cyclic / periodic BC | simpleFoam 支持但 BC strategy 尚未扩展 |
| 高雷诺数 fully turbulent + wall functions | k-epsilon 近壁处理有限制 |
| 非牛顿 / 多相流 | 单相牛顿流体 |
| 真实 aircraft CAD | 只有 simple geometry fixtures |

---

## 2. 筛选框架

### 2.1 筛选流程图

```mermaid
flowchart TD
    A["2020+ CFD 论文候选池<br/>(validation study, RANS, steady-state,<br/>experimental benchmark, open data)"] --> B{"Geometry<br/>blockMesh可描述?"}
    B -- "No → 曲面/自由曲面" --> Z["❌ 淘汰"]
    B -- "Yes" --> C{"Solver<br/>RANS / steady-state?"}
    C -- "No → LES/DES/pimple" --> Z
    C -- "Yes" --> D{"BC<br/>边界条件完整?"}
    D -- "No" --> Z
    D -- "Yes" --> E{"Outputs<br/>量化参考数据?"}
    E -- "No" --> Z
    E -- "Yes" --> F{"Data Access<br/>可合法获取?"}
    F -- "No → 付费墙" --> Z
    F -- "Yes" --> G{"3D Effects<br/>2D近似有效?"}
    G -- "No → 强3D效应" --> Z
    G -- "Yes" --> H{"2020+<br/>发表年份 >= 2020?"}
    H -- "No" --> HIST["📚 Historical Refs<br/>仅作方法论参考<br/>不混入2020+短名单"]
    H -- "Yes" --> SHORT["✅ 2020+ Shortlist"]
    SHORT --> T1["Tier 1：优先复现"]
    SHORT --> T2["Tier 2：值得跟进"]
    SHORT --> T3["Tier 3：先不做"]
    T1 --> RQ["① Lid-Driven Cavity 2020+ (Re=1000-5000)<br/>② Sudden Contraction / Orifice Meter 2020+<br/>③ Curved Duct / Elbow Secondary Flow 2020+"]
    T2 --> RQ2["④ Square Cylinder Wake (2D, Re=10k-50k) 2020+<br/>⑤ Diffuser Pressure Recovery (ANSI/HISA 2020+)<br/>⑥ Low-Re Turbulent Channel (Re=2000-5000) 2020+"]
    T3 --> RQ3["⑦ Airfoil Steady AoA Validation 2020+<br/>⑧ Heat Transfer Duct CFD Validation 2020+"]
    HIST --> HIST1["Armaly 1983 · Durst 1992 · Botella & Peyret 1998<br/>Moser 1998 · Taylor et al. · 其他古典验证基准<br/>⚠️ 仅作方法论参考，不是复现候选"]
    style Z fill:#ffcccc
    style HIST fill:#e8e8e8
    style T1 fill:#d4edda
    style T2 fill:#fff3cd
    style T3 fill:#f8d7da
    style RQ fill:#cce5ff
    style RQ2 fill:#e0eaff
    style RQ3 fill:#f5e0ff
```

### 2.2 论文类型适配度评估

| 论文类型 | 适配度 | 原因 | 当前限制 | 优先级 |
|---------|--------|------|---------|--------|
| Lid-Driven Cavity | ✅ 高 | 几何极简；无inlet/outlet；comparison.py已有 | 3D效应需确认 | Tier 1 |
| Sudden Contraction / Orifice | ✅ 高 | 与nozzle互补；标准数据可查 | BC复杂度中等 | Tier 1 |
| Curved Duct / Elbow | ✅ 高 | elbow_duct已有；扩展弯道二次流验证 | 入口条件需对齐 | Tier 1 |
| Sudden Expansion | ✅ 高 | 与BFS物理协同；benchmark已有 | 数据需curation | Tier 2 |
| Square Cylinder Wake | 🔶 中 | 2D RANS可行；可视化价值高 | 3D效应注意 | Tier 2 |
| Diffuser | 🔶 中 | 与nozzle协同；压损验证价值 | 数据需查ISO/ASME | Tier 2 |
| Low-Re Channel | 🔶 中 | 湍流基准数据完整 | 壁面函数对齐 | Tier 2 |
| Pipe / Duct (laminar) | 🔶 中 | 有解析解对照；验证基础 | 入口条件 | Tier 2 |
| Airfoil (steady AoA) | ❌ 低 | snappyHexMesh需求 | 曲面几何限制 | Tier 3 |
| Heat Transfer Coupled | ❌ 低 | 温度场BC超出当前范围 | 需扩展BC | Tier 3 |
| 3D Turbulent (high Re) | ❌ 低 | pimpleFoam需求 | 瞬态求解限制 | Tier 3 |

---

## 3. Tier 1 — 优先复现队列（2020+）

> ⚠️ **文献核实要求**：以下候选均基于已知论文家族和期刊推断，**具体 DOI/链接需在上会前通过学术数据库核实**。如无法找到合适的 2020+ 来源，请同时参见 Section 7 历史方法论参考。

---

### 3.1 ① Lid-Driven Cavity — RANS Validation Study (2020+)

**候选方向**：Lid-Driven Cavity 在 Re=1000–5000 范围的 RANS vs DNS/Experiment 对比验证研究

**典型来源（需核实）**：
- Physics of Fluids, Experiments in Fluids, Journal of Fluids Engineering (2020–2024)
- 搜索关键词：`"lid-driven cavity" "RANS" "validation" Re=1000` + `2020`
- 目标期刊：PoF, Exp. Fluids, JFE; 优先找有完整速度剖面数据表的

**研究对象**：方腔顶盖驱动流，Re 基于腔宽和顶盖速度

**几何描述**：方形腔体（通常 L=1m 无量纲化），顶盖以恒定速度 U 移动，其他三面无滑移壁，2D 近似（empty front/back）

**边界条件**：
- 顶盖：velocity inlet (U, 0, 0)
- 其他三壁：no-slip wall
- 前后平面：empty（planar 2D）

**Solver 对应**：simpleFoam steady-state k-epsilon（2D planar extrusion）

**为什么适合当前项目**：
1. **几何最简单**：只有腔体边长 L 一个参数，无需定义入口/出口管道
2. **BC 最简化**：无 inlet/outlet 管道，全部为壁面边界，最容易构造 bundle
3. **comparison.py 已有锚点**：`lid_driven_cavity` (Re=1000, velocity_centerline_peak=0.15)
4. **可提取指标**：中心线速度峰值、角点涡量、速度剖面 U(y) 对比
5. **blockMesh 完全可描述**：平面 extrusion，无需曲面处理

**数据来源建议**：
- Botella & Peyret 1998 的 2D spectral DNS 数据（作为 reference，不受 2020 限制）
- Gelfgat 2015 的 3D DNS 数据（用于对比 2D 假设的误差）
- 2020+ 实验/CFD 验证研究（优先找有完整数据表的）

**主要风险**：
- **Re>1000 时 3D 效应**：Gelfgat 2015 已证明 Re=1000 仍有弱 3D 效应；需要用 empty patch 明确 2D planar 假设
- **数据完整性**：需要获取权威的 Re=1000 速度剖面 reference profile
- **k-epsilon 对高 Re 方腔的适用性**：低-Re k-epsilon 或 laminar 模型可能更准确

**复现价值**：⭐⭐⭐⭐⭐（极简几何 + 完整数据 + 已有锚点）
**展示价值**：⭐⭐⭐⭐（腔内速度剖面、角点涡、中心峰值——可视化清晰）
**推荐理由**：最适合作为项目第一个 paper-aligned benchmark validation 的案例。

---

### 3.2 ② Sudden Contraction / Orifice Meter Flow — RANS Validation (2020+)

**候选方向**：Sudden Contraction 或 Orifice Meter 在层流/低湍流 Re 范围的 CFD 验证研究

**典型来源（需核实）**：
- ASME Journal of Fluids Engineering, Measurement Science and Technology (2020–2024)
- ASME MFSI（流体测量与仪表）标准相关的 2020+ 验证论文
- 搜索关键词：`"orifice meter" "CFD validation" "RANS" 2020` 或 `"sudden contraction" "ISO 5167"`

**研究对象**：管道突然收缩或孔板流量计，Re 基于管道直径和平均速度

**几何描述**：
- Sudden Contraction：上游管道直径 D₁ → 下游管道直径 D₂（D₂ < D₁），收缩比 β = D₂/D₁ 通常为 0.3–0.7
- Orifice Meter：管道内放置孔板（orifice plate），孔径比 β = d/D

**边界条件**：
- 上游入口：fully-developed velocity profile 或 uniform velocity
- 下游出口：pressure outlet
- 壁面：no-slip wall
- 孔板（如果建模）：thin wall 或 small thickness

**Solver 对应**：simpleFoam steady-state（层流或低-Re k-epsilon）

**为什么适合当前项目**：
1. **与 nozzle fixture 互补**：nozzle = 收缩加速（面积减小），sudden contraction = 突缩流阻（物理对立面）；两者共同构成"流阻-加速"完整验证集
2. **ISO 5167 / ASME 数据权威**：国际标准有完整的流量系数数据表，实验基准可信度高
3. **blockMesh 可描述**：圆形管道 + 突缩段（两个圆柱段 join），几何可参数化
4. **可提取指标**：压力恢复系数 K、流量系数 Cd、局部阻力系数

**数据来源建议**：
- ISO 5167-2:2003 / AMD 2020（如果已发布）：含完整的 orifice Cd 表格
- 搜索 Measurement Science and Technology 2020+ orifice/CVD validation

**为什么不放 Tier 1（风险项）**：
- 数据需要从标准文档 curate，不一定以论文形式发表
- fully-developed 入口 profile 比 uniform inlet 复杂（需要边界层厚度参数）
- 薄孔板附近网格需要精细化（薄板 blockMesh 可能需要特殊处理）

**复现价值**：⭐⭐⭐⭐（与现有 fixture 互补；标准数据权威）
**展示价值**：⭐⭐⭐（收缩区流线可视化、压力恢复系数）
**推荐理由**：nozzle 的物理互补案例；一旦获取标准数据，可与 nozzle 组成"加速-节流"验证对。

---

### 3.3 ③ Curved Duct / Elbow — Secondary Flow RANS Validation (2020+)

**候选方向**：90° 弯管或 Curved Duct 在湍流 Re 范围的 RANS 验证研究，聚焦 Dean vortices（弯道二次流）

**典型来源（需核实）**：
- International Journal of Heat and Fluid Flow, Journal of Fluids Engineering (2020–2024)
- 搜索关键词：`"curved duct" "Dean vortex" "RANS validation" 2020` 或 `"90 degree elbow" "CFD validation" secondary flow`

**研究对象**：90° 弯管或 S-bend 管道内的二次流动，Re 基于当量直径和水力直径

**几何描述**：
- 管道弯曲段：曲率比 Rc/D（弯轴半径/管道直径）通常为 0.5–3.0
- 可有进口直管段和出口直管段（以便形成充分发展的 Dean vortex pattern）
- 横截面：通常为矩形或圆形

**边界条件**：
- 入口：fully-developed velocity profile（期望值）
- 出口：pressure outlet
- 壁面：no-slip wall（内弯壁/外弯壁）

**Solver 对应**：simpleFoam steady-state k-epsilon（Dean vortex 由弯曲壁面引发，k-epsilon 可捕捉）

**为什么适合当前项目**：
1. **与 elbow_duct fixture 协同**：现有 elbow_duct 只有 90° 转弯；本案例扩展到 Dean vortex（二次流），验证 pipeline 对弯道流的处理能力升级
2. **Dean vortex 物理可视化价值高**：弯道二次流形成清晰的速度剖面扭曲，适合展示
3. **blockMesh 可描述**：弯曲段用 arc 或多块结构网格描述，不需要曲面网格

**数据来源建议**：
- 文献中 Dean 数 De = Re * sqrt(Rc/D) 对应的速度剖面数据
- 典型实验数据：矩形截面弯管（宽 W × 高 H × 曲率 Rc），可参考 J. Fluid Mech. 或 IJHFF

**为什么不放 Tier 1（风险项）**：
- 需要进口 fully-developed profile（比 uniform inlet 复杂，需要额外的通道长度或边界层定义）
- 需要确认文献中 Dean vortex 的测量截面位置（沿程发展段 vs. 充分发展段）
- 90° 弯管的 blockMesh 多块拼接比简单扩张段更复杂

**复现价值**：⭐⭐⭐⭐（物理可视化价值高；与现有 fixture 形成难度梯度）
**展示价值**：⭐⭐⭐⭐⭐（Dean vortex 是流体力学经典可视化对象）
**推荐理由**：适合作为 external flow 之后、真实 CAD 之前的"中等复杂度"验证案例，展示 pipeline 对曲面流动的处理能力。

---

## 4. Tier 2 — 值得跟进队列（2020+）

---

### 4.4 ④ 2D Square Cylinder Wake — RANS Steady-State (2020+)

**候选方向**：二维方柱绕流（RANS steady-state），Re=10,000–50,000 范围，聚焦尾迹长度和阻力系数

**典型来源（需核实）**：
- Journal of Wind Engineering and Industrial Aerodynamics, Physics of Fluids (2020–2024)
- 搜索关键词：`"square cylinder" "steady RANS" "wake length" Re=10000` 或 `"2D square cylinder" "CFD validation" 2020`

**研究对象**：方柱横截面（d × d）绕流，自由流速度 U∞，来流方向垂直于柱面

**几何描述**：
- 方柱截面：边长 d（通常无量纲化为 1）
- 计算域：长 L × 宽 H（无滑移外边界），常用 L/d = 20–30，H/d = 10–15
- 2D extrusion（无厚度），front/back 为 empty

**边界条件**：
- 入口：uniform velocity U∞（x 方向）
- 出口：pressure outlet（或 outflow）
- 上下边界：symmetry（或 free-stream）
- 方柱表面：no-slip wall

**Solver 对应**：simpleFoam steady-state k-epsilon（2D planar extrusion）

**为什么适合 Tier 2**：
1. **simple_bluff_body 的升级版**：现有 bluff_body fixture 是简化的圆形/方形 proxy；本案例补充了方形截面（更明确的流动分离和尾迹特征）
2. **2D steady RANS 可行**：Re=10k–50k 范围内，RANS steady-state 是合理的近似（Strouhal 频率 ~0.1，但steady-state 只捕捉时均特征）
3. **可提取指标**：尾迹长度 L_w（速度恢复到某个值的距离）、阻力系数 Cd（与文献值对比）
4. **可视化价值高**：尾迹低速区、剪切层——与 simple_bluff_body 互补

**为什么不放 Tier 1（风险项）**：
- Re=10k+ 涉及壁面湍流，k-epsilon 的壁面函数需要正确配置（当前 MVP 可能需要额外调试）
- 2D steady-state RANS vs 实际非稳态（Strouhal vortex shedding）存在模型误差，需要在对比时说明
- 文献数据需要核实：不同作者对"尾迹恢复长度"定义不完全一致

**复现价值**：⭐⭐⭐⭐（可视化价值高；与现有 fixture 互补）
**展示价值**：⭐⭐⭐⭐⭐（尾迹可视化是 bluff body 验证的经典展示）
**推荐理由**：适合作为 external flow 验证的进阶案例，展示 pipeline 对非对称绕流和分离流的处理能力。

---

### 4.5 ⑤ Subsonic Diffuser — Pressure Recovery Validation (2020+)

**候选方向**：亚音速扩压管道（Subsonic Diffuser）内的压力恢复 CFD 验证研究

**典型来源（需核实）**：
- Journal of Propulsion and Power, AIAA Journal (2020–2024)
- 搜索关键词：`"diffuser" "pressure recovery" "CFD validation" "RANS" 2020` 或 `"subsonic diffuser" "efficiency" "OpenFOAM"`

**研究对象**：渐扩管道（面积逐渐增大），测量静压恢复系数

**几何描述**：
- 入口面积 A₁（高速），出口面积 A₂（A₂ > A₁），膨胀比 ε = A₂/A₁
- 长度 L 和角度 α（扩散角）
- 通常为轴对称（圆形）或平面（2D）

**边界条件**：
- 入口：uniform velocity 或 mass flow inlet
- 出口：pressure outlet
- 壁面：no-slip wall

**Solver 对应**：simpleFoam steady-state（入口速度较高时需要可压缩修正，当前 MVP 为不可压）

**为什么适合 Tier 2**：
1. **与 nozzle fixture 互补**：nozzle = 收缩加速；diffuser = 扩压减速；共同展示 area-ratio 对流动的影响
2. **压力恢复系数是明确的量化指标**：C_p = (p - p₁) / (0.5*ρ*U₁²)
3. **blockMesh 可描述**：锥形或阶梯扩压，结构化网格

**为什么不放 Tier 1（风险项）**：
- 需要确认马赫数（可压缩效应是否可忽略，M < 0.3 通常可按不可压处理）
- 扩散角过大时存在流动分离（diffuser stall），k-epsilon 对分离预测有限制
- 数据来源需要核实（ Propulsion & Power 期刊的 diffuser validation 数据通常与实验高度对齐）

**复现价值**：⭐⭐⭐（与 nozzle 互补；物理清晰）
**展示价值**：⭐⭐⭐（压力恢复曲线可与 benchmark 对比）
**推荐理由**：nozzle-diffuser 组成"加速-减速"对，是流体机械的基本验证对。

---

### 4.6 ⑥ Low-Re Turbulent Channel Flow — RANS vs DNS (2020+)

**候选方向**：低雷诺数湍流平面 Poiseuille 流（RANS vs DNS 对比验证），Re=2000–5000

**典型来源（需核实）**：
- Flow, Turbulence and Combustion, Journal of Turbulence (2020–2024)
- 搜索关键词：`"turbulent channel" "low Reynolds" "RANS validation" "DNS comparison" 2020`

**研究对象**：充分发展的平面管道湍流，上下壁面为 no-slip，压力驱动

**几何描述**：
- 无限大平面管道（宽度 2δ，高度方向 y ∈ [0, 2δ]），长度方向均匀
- 通常用半宽 δ 或通道高度 H = 2δ 表示

**边界条件**：
- 周期性或进出口：通常用 periodic BC（或长通道 + 压力梯度）
- 上下壁面：no-slip wall
- （当前 MVP 需要用"长通道 + uniform inlet + fully-developed 出口"代替周期性 BC）

**Solver 对应**：simpleFoam steady-state k-epsilon（低-Re k-epsilon 或 wall-resolved near-wall）

**为什么适合 Tier 2**：
1. **有完整的 DNS 数据**：Moser et al. 1998 等经典 DNS 提供了 Re=180–590 的完整湍流统计；Re=2000-5000 有更多 2020+ DNS 基准
2. **湍流模型验证价值高**：壁面湍流的平均速度剖面 U⁺(y⁺) 是 k-epsilon 最经典的验证对象
3. **blockMesh 完全可描述**：平面管道，结构化网格

**为什么不放 Tier 1（风险项）**：
- **最大障碍**：完全发展流需要周期性 BC 或 fully-developed 入口 profile；当前 BC strategy 尚未支持 cyclic patch
- 壁面函数配置（low-Re k-epsilon vs wall-function-based）在 MVP 中需要额外验证
- Re=2000+ 的壁面处理需要近壁网格精细化（y⁺ ~ 1）

**复现价值**：⭐⭐⭐⭐⭐（完整 DNS 数据；湍流验证经典）
**展示价值**：⭐⭐⭐（U⁺(y⁺) 剖面对比）
**推荐理由**：如果 BC strategy 扩展支持 cyclic/periodic BC，应优先升级为 Tier 1。在此之前放在 Tier 2。

---

## 5. Tier 3 — 先不做队列（2020+）

---

### 5.7 Airfoil Steady Angle-of-Attack Validation (2020+)

**典型来源（需核实）**：NASA Langley Turbulence Model Validation（持续更新页面）

**为什么不放在 Tier 1-2**：NACA 0012 等翼型需要 snappyHexMesh 或手工多块结构网格，blockMesh 无法处理曲面。翼型绕流在 Re=3×10⁶ 有明确的 NASA 数据，但如果做 2D thin-plate extrusion 则偏离了真实物理。

**升级条件**：当项目扩展支持 snappyHexMesh 或多块结构网格生成时，NACA 0012 0° AoA 应优先作为 Tier 1 external flow 验证候选。

---

### 5.8 Heat Transfer in Duct / Cavity CFD Validation (2020+)

**典型来源（需核实）**：International Journal of Heat and Mass Transfer, Journal of Heat Transfer (2020–2024)

**为什么不放在 Tier 1-2**：传热耦合需要温度场 BC（heat flux / temperature BC）和额外的物性参数（热扩散率 Pr），当前 bc_strategy 尚未扩展支持温度场 BC。

**升级条件**：当 bc_strategy 扩展支持热边界条件，或项目引入耦合求解器时，管道/方腔传热验证应优先跟进。

---

## 6. 历史参考文献（方法论参考，不作复现候选）

> 以下为 2020 以前的经典验证基准，**不作为 2020+ 短名单候选**。它们的价值在于：提供完整实验数据表和几何定义，可作为 ground-truth 参考（在 curation 和对比验证时使用），以及在向项目引入更高保真方法论时作对照。

| 论文 | 年份 | 研究对象 | 数据完整性 | 对项目的价值 |
|------|------|---------|---------|------------|
| Armaly, Islam & Crawford — JFM 127 | **1983** | 后台阶层流分离（Re=100–1000）| x_r/h, 速度剖面 | BFS benchmark 经典参考 |
| Botella & Peyret — JCP 1998 | **1998** | Lid-Driven Cavity Re=1000-10000 | 2D spectral DNS 速度剖面 | Cavity 验证首选 |
| Durst et al. — JFM 1992 | **1992** | 突扩管道层流（Re=100–1000）| 压力恢复系数，再附长度 | 扩压流经典数据 |
| Moser, Kim & Mansour — JFM 1998 | **1998** | DNS 湍流平面 Poiseuille（Re_τ=180-590）| 完整 Reynolds应力剖面 | 湍流验证基准 |
| Taylor et al. — JFM 1990 | **1990** | 90° 弯管 Dean vortex | Dean数-涡量分布 | 弯管流参考 |

---

## 7. 推荐复现队列（明确优先级）

### 如果现在只能做 1 篇 → ① Lid-Driven Cavity (2020+ RANS Validation)

**推荐理由：**
1. **几何最简**：腔体边长 L，无需 inlet/outlet 管道，bundle 最容易构造
2. **BC 最简**：全部是壁面边界，bc_strategy 注入最直接
3. **comparison.py 已有锚点**：`lid_driven_cavity` 已在 benchmark suite，expected_values 有初步定义
4. **可视化价值高**：中心线速度峰值、角点涡量、U-V 速度矢量图——流场特征清晰
5. **复现风险低**：数据来源可以是 Botella & Peyret 1998（经典 DNS，不受 2020 限制）；也可以找 2020+ 实验/CFD 验证论文
6. **执行最简单**：没有进口管道 setup 复杂性，没有出口管道 setup 复杂性

**下一步（1篇优先）：**
1. 搜索 `PoF 2020+ "lid-driven cavity" "RANS validation" "Re=1000"` 找具体 DOI
2. 获取权威 Re=1000 速度剖面 reference data
3. 创建 `lid_driven_cavity_2020` benchmark 定义到 `comparison.py`
4. 创建 `lid_driven_cavity_benchmark_mvp.py`（复用 `internal_flow_mvp.py` 框架）

---

### 如果做 2-3 篇 → ① → ② → ③

| 顺序 | 论文 | 理由 |
|------|------|------|
| **①** | Lid-Driven Cavity (2020+ RANS) | 首选；最简几何；comparison.py已有锚点 |
| **②** | Sudden Contraction / Orifice Meter (2020+) | 与nozzle fixture形成"加速-节流"完整验证对；ISO 5167标准数据 |
| **③** | Curved Duct / Elbow Secondary Flow (2020+) | 与elbow_duct形成"转角-二次流"难度梯度；Dean vortex可视化价值极高 |

**2-3 篇完整执行后的验证覆盖：**
```
Internal Flow（封闭管道）
  ├── Lid-Driven Cavity (Re=1000-5000)     ← ① 首选
  ├── Sudden Contraction / Orifice (Re~1000) ← ② 第二
  └── Curved Duct / Elbow (Dean vortex)    ← ③ 第三

External Flow
  ├── simple_bluff_body (已有 MVP)          ← 已有
  └── Square Cylinder Wake (Re=10k-50k)    ← Tier 2，④升级后跟进
```

---

## 8. 主要风险与缓解措施

| 风险 | 级别 | 缓解措施 |
|------|------|---------|
| 特定 DOI 无法在 2020+ 找到合适的 validation paper | 低-中 | 可用 Botella & Peyret 1998 DNS 数据（历史参考）作为 ground truth，同时标注 2020+ CFD validation 的来源 |
| Lid-Driven Cavity 3D 效应（Re=1000） | 低 | 明确使用 empty front/back patch 声明 2D planar 假设；在对比报告中说明误差来源 |
| Sudden Contraction fully-developed 入口 profile | 中 | 可以用"上游管道足够长（约20D）"近似 fully-developed，或使用 Blasius 边界层剖面注入 |
| Curved Duct 弯道多块 blockMesh 复杂度 | 中 | 分解为"直管段 + 弯曲段 + 直管段"，先在直管验证进口条件 |
| Square Cylinder 2D RANS vs Strouhal vortex shedding | 中 | 明确说明 steady-state RANS 只捕捉时均特征；涡激振荡不属于本案例范围 |
| Low-Re Channel Cyclic BC | 中-高 | 用长通道+压力梯度+outflow代替周期性 BC（需验证偏差） |
| NACA 0012 SnappyHexMesh | 高 | 已在 Tier 3；建议 roadmap 增加多块结构网格支持 |

---

## 9. 相关文档索引

| 文档 | 用途 |
|------|------|
| `core/benchmark/comparison.py` | BenchmarkSuite（BenchmarkData 定义）；`lid_driven_cavity`, `backward_facing_step`, `naca0012_alpha0`, `pipe_flow` 已有 |
| `services/simple_geometry/backward_facing_step_benchmark_mvp.py` | 现有 BFS benchmark 代码框架（参考结构） |
| `services/simple_geometry/internal_flow_mvp.py` | Internal flow MVP 基类（复用结构） |
| `services/simple_geometry/elbow_duct_mvp.py` | 弯管 fixture（参考 Curved Duct 的 fixture 扩展） |
| `docs/CFD_PROJECT_DEMO_REPORT.md` | 项目技术路线和边界定义 |
| `docs/CFD_PROJECT_LIVE_DEMO_RUNBOOK.md` | Demo 流程和 Live Demo 策略 |
