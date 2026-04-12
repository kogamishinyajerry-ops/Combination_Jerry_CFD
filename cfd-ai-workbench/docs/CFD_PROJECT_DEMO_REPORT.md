# CFD Automation Project Demo Report

## 1. 项目背景与立项目的

### 1.1 项目背景

当前航空与通用 CFD 工程流程普遍存在三个问题：

1. 几何输入与求解运行之间存在明显断层，CAD/STL 几何理解无法稳定转化为可运行的仿真输入。
2. CFD 运行流程虽可自动化，但质量门控、失败归因、人工接管路径通常是零散的，缺乏可审计治理链。
3. AI/LLM 在仿真流程中的位置常被误设为“直接改求解器”，这会引入 physics-critical 风险。

本项目的立项目标，不是构建一个“AI 自动完成全部 CFD 求解”的黑盒系统，而是构建一条**可解释、可审计、可渐进扩展的智能仿真闭环**：

`Geometry Intelligence SDK -> Runtime Harness -> LLM Intervention Layer`

### 1.2 立项目的

本项目旨在证明以下命题成立：

- 上游几何智能可以通过标准化 artifact bundle 向下游稳定交付。
- 下游 runtime harness 可以基于这些 bundle 自动完成 intake、planning、case generation、求解与 QA。
- 当自动化链条遇到失败或不确定性时，系统可以通过 advisory-only intervention 层给出归因、升级与人工指导，而不是直接越权执行。
- 一套跨仓、可重放的 baseline 可以作为立项阶段的可靠 Demo 证据，而不是停留在 PPT 架构图层面。

### 1.3 当前阶段定位

当前项目已不再是纯概念验证，而是进入了**“可汇报 Demo 闭环已跑通，正在向工程化和可展示化收敛”**的阶段。

---

## 2. 当前问题与行业痛点

### 2.1 几何到求解的断层

真实工程中，几何理解与仿真执行常由不同工具链和不同团队分离，导致：

- 边界角色解释不一致
- 网格与初场先验难以复用
- 下游 runtime 只能依赖人工经验做 case setup

### 2.2 自动化链条缺少治理

传统自动化脚本可以“跑起来”，但难以回答：

- 当前 case 为什么失败
- 是 geometry、mesh、numerics 还是 physics 问题
- 是否需要人工升级
- 谁接受了人工指导，依据是什么

### 2.3 AI 使用边界不清

如果把 LLM 直接放入 physics-critical mutation 路径，会带来：

- 求解配置不可审计
- QA gate 可能被文本逻辑绕过
- 失败责任无法追溯

因此，本项目明确将 LLM 放在**解释与治理层**，而不是放在**执行与物理控制层**。

---

## 3. 技术路线总览

### 3.1 总体路线

项目采用三层技术路线：

1. **Geometry Intelligence SDK**
   - 负责几何语义理解、修复意图、mesh/BC hints、initial priors 输出
2. **Runtime Harness**
   - 负责 intake、planning、case generation、solver run、QA 与 canonical artifact persistence
3. **LLM Intervention Layer**
   - 负责 failure attribution、policy、recovery guidance、operator approval 与 workflow read model

### 3.2 MVP 路线选择 — 为什么从 Simple Geometry 起步

项目没有直接从复杂 aircraft CAD 起步，而是选择了 simple-geometry MVP。这不是能力限制，而是**经过验证的安全工程路径**：

**1. 低风险验证核心假设**
在引入几何复杂度之前，先验证三层架构的核心逻辑（bundle contract → runtime harness → QA chain）是否稳定。如果核心逻辑在简单几何上不成立，在复杂几何上必然失败。

**2. 优先验证 Producer/Consumer Contract**
Bundle contract（5个结构化 artifacts）是整个系统的核心依赖。先在 simple geometry 上验证 contract 的完整性和可执行性，比直接上复杂 CAD 效率更高。

**3. runtime/QA/intervention 的独立验证**
Simple geometry fixture 允许独立验证 runtime planning、mesh generation、QA gate 和 intervention chain，而不受几何复杂度的干扰。

**4. 物理保真度渐进提升**
先 internal-flow（4个fixture，证明封闭流道处理能力），再 external-flow（2个fixture，证明外流场 outer-domain policy），最后才扩展到真实 aircraft CAD。这是一个从已知到未知、从简单到复杂的自然阶梯。

**5. 汇报证据更清晰**
Simple geometry baseline 的 6/6 green 结果，比"复杂 CAD 只跑过一次"的案例，对立项阶段的评审更有说服力。

简言之：simple geometry 是 MVP，不是目标。项目的目标始终是从几何理解到治理闭环的完整链路，simple geometry 是这条链路最清晰的可验证起点。

### 3.3 当前已证明的技术路径

目前已经真实跑通：

`simple geometry fixture -> canonical bundle export -> geometry intake -> case planning -> case generation -> mesh -> solver -> QA -> intervention/workflow read model`

---

## 4. 系统架构设计

### 4.1 架构分层

```mermaid
flowchart LR
    A["Geometry Intelligence SDK<br/>(aircraft-cad-report)"] --> A1["geometry_semantics"]
    A --> A2["repair_plan"]
    A --> A3["mesh_strategy"]
    A --> A4["bc_strategy"]
    A --> A5["initial_field_priors"]

    A1 --> B["Runtime Harness<br/>(cfd-ai-workbench)"]
    A2 --> B
    A3 --> B
    A4 --> B
    A5 --> B

    B --> C["Geometry Intake"]
    C --> D["Case Planning"]
    D --> E["Case Generation / blockMesh / OpenFOAM case"]
    E --> F["Solver Run"]

    F --> G["QA Chain"]
    G --> G1["Preflight"]
    G --> G2["Mesh Validation"]
    G --> G3["Numerics Validation"]
    G --> G4["Physics Validation"]
    G --> G5["Objective Validation"]

    G --> H["LLM Intervention Layer"]
    H --> H1["Failure Attribution"]
    H --> H2["Policy Decision"]
    H --> H3["Recovery Playbook"]
    H --> H4["Operator Approval"]
    H --> H5["Workflow API"]

    F --> I["Demo Reports"]
    G --> I
    H --> I

    I --> J["6-fixture Mixed-flow Baseline"]
```

### 4.2 核心架构边界

#### 上游 `aircraft-cad-report` 负责

- geometry semantics
- repair plan
- mesh strategy hints
- BC strategy hints
- initial field priors
- canonical geometry bundle export

#### 下游 `cfd-ai-workbench` 负责

- intake validation
- runtime planning
- canonical case generation
- OpenFOAM execution
- QA chain
- artifact persistence
- intervention governance chain

#### 关键边界约束

- external-flow 的 outer-domain patch 仍由 runtime harness 持有
- upstream bundle 不直接定义 runtime-owned 外域边界
- intervention 层只做 advisory artifacts，不直接执行 recovery

---

## 5. 物理-代码映射（汇报摘要版）

> 完整技术映射表见附录 `docs/CODE_PHYSICS_MAPPING.md`（如需开发细节查阅），以下为汇报场景摘要。

| 系统层 | CFD 仿真功能 | Demo 证据 |
|---|---|---|
| Geometry Intelligence SDK（`aircraft-cad-report`） | 几何语义理解 + 5-artifact bundle 导出 | bundle 五件套可稳定导出 |
| Runtime Harness — Intake | bundle 校验、放行前检查 | `geometry_intake_report.json` |
| Runtime Harness — Case Planning | 几何语义 → runtime planning | `case_generation_report.json` 可追溯 |
| Runtime Harness — Case Generation | OpenFOAM case 写出（blockMeshDict + 场文件 + 控制文件） | `openfoam_case/` 真实生成 |
| Runtime Harness — QA Chain | preflight → mesh → numerics → physics → objective | 6 fixture 全部 green |
| Runtime Harness — Solver | blockMesh + simpleFoam（Docker real execution） | 6/6 green，~51s |
| LLM Intervention Layer | 失败归因 → policy → recovery → approval → read API | 治理链完整，advisory-only |

---

## 6. 已完成能力

### 6.1 Producer/Consumer Contract 已稳定

当前跨仓 contract 已被收敛为 5 个 producer-authored artifacts：

- `geometry_semantics.json`
- `repair_plan.json`
- `mesh_strategy.json`
- `bc_strategy.json`
- `initial_field_priors.json`

下游则生成：

- `geometry_intake_report.json`

### 6.2 QA 主链已成体系

当前 runner-side QA chain 已实现 service-owned pattern：

1. preflight
2. mesh validation
3. numerics validation
4. physics validation
5. objective validation

这意味着当前 runtime 已经不是“脚本跑一下”，而是具备了明确的阶段门控与 artifact lineage。

### 6.3 Intervention Governance Chain 已成链

当前 intervention/operator workflow 已形成完整链条：

1. intervention artifacts
2. policy decision
3. recovery playbook selection
4. operator approval
5. workflow API

需要强调的是：

- 当前 intervention 是 **advisory-only**
- 不执行 recovery
- 不直接修改 physics-critical configuration
- 不 bypass QA gates

### 6.4 Operator-facing Provenance 与 Read Model 已具备

当前系统已具备：

- structured operator provenance
- trusted request context identity seam
- deployment-configured provider mode
- workflow visibility shaping: `full` / `redacted`
- read-audit breadcrumb

这使项目不只是“能跑仿真”，也具备了面向真实团队协作的治理雏形。

---

## 7. Demo 案例展示

### 7.1 Demo 总体结论

截至当前版本，项目已形成一个**6-fixture mixed-flow MVP baseline**，并完成真实 Docker-backed replay：

- internal-flow: 4 个
- external-flow: 2 个
- baseline 结果：`6/6 passed`

统一证据报告：

- `workspace/simple_geometry_regression/<run_label>/simple_geometry_regression_report.json`
  （`<run_label>` 为 regression lane 的执行标签，如 `<YYYYMMDD>_baseline`）

### 7.2 已真实跑通的案例

| Fixture | 流动类型 | 物理特征 | 当前结果 | Demo 价值 |
|---|---|---|---|---|
| `straight_pipe` | internal flow | 最基础管道内流 | green | 证明最小闭环成立 |
| `elbow_duct` | internal flow | 弯头转向 | green | 证明 duct turning 语义可消费 |
| `nozzle` | internal flow | 收缩加速 | green | 证明面积变化类流道可运行 |
| `backward_facing_step` | internal flow | 分离流特征 | green | 证明更复杂 internal-flow 仍可控 |
| `simple_bluff_body` | external flow | 钝体绕流/尾迹 | green | 证明外流场 outer-domain 可由 runtime 持有 |
| `simple_airfoil_extrusion` | external flow | 翼型绕流 | green | 证明外流路径已具备 aerodynamics bridge |

### 7.3 单案例仿真闭环

```mermaid
flowchart TD
    A["Simple geometry input"] --> B["Canonical geometry bundle export"]
    B --> B1["geometry_semantics"]
    B --> B2["repair_plan"]
    B --> B3["mesh_strategy"]
    B --> B4["bc_strategy"]
    B --> B5["initial_field_priors"]

    B1 --> C["Geometry Intake"]
    B2 --> C
    B3 --> D["Case Planning"]
    B4 --> D
    B5 --> D

    C --> D
    D --> E["Case Generation"]
    E --> F["blockMesh / runtime mesh"]
    F --> G["Solver run"]
    G --> H["QA chain"]

    H --> H1["preflight"]
    H --> H2["mesh validation"]
    H --> H3["numerics validation"]
    H --> H4["physics validation"]
    H --> H5["objective validation"]

    H --> I["Intervention artifacts"]
    I --> J["Policy / recovery guidance"]
    J --> K["Operator approval"]
    K --> L["Read-only workflow API / operator-facing view"]
```

### 7.4 建议展示顺序 / Demo 讲解脚本

建议汇报时按以下顺序演示：

1. 先讲三层架构，而不是先讲代码。
2. 展示 canonical bundle 五件套，说明上游不是“直接改 OpenFOAM”，而是输出结构化理解。
3. 展示 runtime harness 如何把 bundle 转成 case generation、求解与 QA。
4. 展示 6-fixture mixed-flow baseline，强调不是单案例 luck run，而是可重放 baseline。
5. 展示 intervention/operator workflow，强调系统不仅能跑，也能解释失败、支撑人工接管。
6. 最后明确当前仍是 advisory-only，不是自动执行系统。

---

## 8. 当前边界与风险

### 8.1 当前边界

- 当前 baseline 是 **replayable smoke-and-contract target**
- 不是高保真工业级数值准确性验证
- 外流场当前仍采用保守 proxy mesh / runtime-owned outer-domain policy
- intervention 只做解释、归因、指导与升级

### 8.2 当前风险

- external-flow 目前仍是 MVP 级绕流路径，不代表高精度气动分析能力
- simple-geometry 成功并不自动等于复杂 aircraft CAD 已可直接落地
- intervention workflow 已具备治理链，但尚未接真实 auth / permission platform
- 当前 Demo 非常适合立项与阶段汇报，但还不应被误解为“自动无人值守工业级 CFD 平台”

---

## 9. 资源需求与里程碑规划

### 9.1 资源需求概算

项目已具备立项条件，进入下一阶段所需投入如下：

| 阶段 | 时间范围 | 建议人员配置 | 核心产出目标 |
|------|---------|------------|------------|
| **近期（M1-M3）** | 0-3 个月 | 3-4 人 | 固化6-fixture baseline为CI标准；完成对外Demo展示包；引入2-3个有业务代表性的新fixture |
| **中期（M4-M6）** | 3-6 个月 | 4-5 人 | 完成external-flow proxy mesh升级；集成真实几何CAD导入路径；完善operator-facing治理界面 |
| **长期（M7-M12）** | 6-12 个月 | 5-6 人 | 从simple geometry向真实aircraft CAD扩展；深化geometry priors与runtime planning耦合 |

**资源约束说明：**
- 近期以固化已有闭环为主，不引入新的物理复杂度；主要投入为工程化与演示包装
- 中期需要CFD领域专业知识介入（边界条件验证、物理场合理性判断），建议与航空CFD工程师协作
- 长期涉及真实CAD处理时，需要额外的几何处理算力和验证周期

### 9.2 近期规划（M1-M3）

1. 稳定并持续维护 6-fixture mixed-flow baseline
2. 将当前 Demo 报告与可视化输出整理成固定展示包
3. 逐步把 baseline 结果沉淀为对外一致的 Demo narrative

### 9.3 中期规划（M4-M6）

1. 引入更高价值但仍可控的 simple geometry / low-complexity aerodynamics fixture
2. 加强 external-flow runtime policy 与可视化展示
3. 强化 intervention workflow 的团队协作与审计可见性

### 9.4 长期规划（M7-M12）

1. 从 simple-geometry MVP 向复杂 aircraft CAD 扩展
2. 将几何智能 priors 与 runtime planning 更深度耦合
3. 在保持物理边界不失控的前提下，扩展更强的 operator-in-the-loop 智能仿真闭环

---

## 10. 结论

本项目当前最重要的阶段性成果，不是“代码量增长”，而是已经形成了一条可以被清楚讲述、真实演示、跨仓重放的智能 CFD 闭环：

- 上游能够输出结构化几何 intelligence bundle
- 下游能够完成 runtime harness 主链
- QA chain 已形成明确门控
- intervention/operator workflow 已形成治理链
- 6-fixture mixed-flow baseline 已作为真实 Demo 证据跑通

因此，项目已经具备了立项展示的核心条件：

1. 有明确问题定义
2. 有清晰技术路线
3. 有已跑通案例
4. 有治理边界说明
5. 有下一步扩展路径

这正是当前最适合对外/对上汇报的状态。
