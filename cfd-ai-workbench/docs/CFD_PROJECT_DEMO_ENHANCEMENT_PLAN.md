# CFD Project Demo Enhancement Plan

> 目标：把当前 Demo 从“证据充分、可以上会”提升到“视觉冲击强、物理逻辑清楚、现场监视感强”。  
> 当前触发原因：  
> 1. 现有云图清晰度和信息密度不足  
> 2. 需要一个“6 算例同步监视”的动态展示墙  
> 3. 需要把“物理检查为什么允许交付、而不是继续计算”讲成可见的决策逻辑

---

## 1. 当前问题诊断

| 问题 | 现象 | 第一判断 | 物理/展示风险 |
|---|---|---|---|
| 云图不够清晰 | 现有速度切片和 ParaView 图能说明“有结果”，但不够震撼 | 不一定先怪网格，优先怀疑切片策略、色标、导出分辨率、视角和变量选择 | 观众会把“图不清晰”误读成“解不可靠” |
| 缺少 6 算例同步监视 | 当前 live demo 更像“逐段展示证据”，不是“系统在指挥多算例” | 需要一个统一监视墙，把 6 个 case 的状态、残差、QA gate、物理检查并排展示 | 系统能力显得偏静态，不够像真正 orchestrated runtime |
| 物理检查没有成为交付理由 | 当前讲了 checkMesh、残差、速度场，但没有把“为什么在这里停下并交付”做成决策面板 | 需要把 numerics/physics gate 的 verdict 变成一个显式“交付判据板” | 观众会觉得系统只是“跑到结束”，而不是“基于物理判据决定停止” |

---

## 2. 物理-代码增强映射

| 增强目标 | 对应代码/资产层 | 对应物理/治理功能 | 当前状态 |
|---|---|---|---|
| 高分辨结果图 | `scripts/generate_demo_visual_assets.py` + ParaView render path | 更清楚地展示尾迹、主流区、剪切层、内部速度分布 | 需要增强 |
| 6-case 监视墙 | 新增 demo monitor script / HTML panel | 展示多算例 orchestration、求解推进、QA 状态同步可见 | 未开始 |
| 物理检查判据板 | numerics/physics validation artifacts + demo layer | 解释为什么当前结果可交付、为什么不继续计算 | 未开始 |
| live demo 叙事收口 | `CFD_PROJECT_DEMO_20MIN.html` + `CFD_PROJECT_LIVE_DEMO_RUNBOOK.md` | 把“结果、过程、判据、边界”按强叙事顺序讲清楚 | 需要更新 |

---

## 3. 关键判断：云图不清晰，不要先把锅甩给网格

### 3.1 更可能的原因

1. 当前切片面选得太保守，没切到最有信息量的位置  
2. 色标范围过宽，导致主特征被压扁  
3. 导出分辨率不足，或者 PNG 压缩过强  
4. 使用了“能证明有结果”的变量，但不是“最能打动观众”的变量  
5. 外流案例没有叠加流线、涡量、尾迹长度等更有视觉辨识度的辅助层

### 3.2 什么时候才该怀疑网格不够细

只有在以下情况同时出现时，才优先把原因归到网格：

- 更换更高分辨率导出后，图像仍然存在明显块状或锯齿感
- 改善视角、切片面、色标后，尾迹/边界层/速度梯度仍然无法辨认
- `checkMesh` 虽然通过，但局部特征区域分辨率明显不足
- 当前 blockMesh proxy 的细分无法支撑演示目标中的物理结构

### 3.3 Demo 视角下的正确顺序

1. 先升级可视化表达  
2. 再决定是否需要局部或全局加密网格  
3. 如果加密网格，就把这件事讲成“为了展示更清楚的物理特征”，而不是“之前结果不可信”

---

## 4. 6 算例同步监视图：建议做成真正的“监视墙”

### 4.1 推荐形态

做一个 **6-tile live monitor wall**，每个 tile 对应一个 fixture：

- `straight_pipe`
- `elbow_duct`
- `nozzle`
- `backward_facing_step`
- `simple_bluff_body`
- `simple_airfoil_extrusion`

每个 tile 至少展示：

- fixture 名称
- flow regime（internal / external）
- 当前阶段（bundle / case generation / blockMesh / checkMesh / simpleFoam / QA / done）
- solver 进度或时间
- 残差 sparkline
- mesh check badge
- numerics verdict
- physics verdict
- 最终 delivery verdict

### 4.2 必须讲清楚的真实性边界

如果当前 baseline 实际上仍是串行执行，就不要把它讲成“6 个 solver 真并行”。

更稳妥的口径：

- “6 算例同步监视墙”
- “multi-case orchestration wall”
- “统一监控 6 个算例的推进状态和 QA verdict”

这样观众看到的是“同屏监视、多案例编排”，而不是你在暗示不存在的 HPC 并行。

### 4.3 最推荐的视觉布局

```mermaid
flowchart TD
    A["Baseline orchestrator"] --> B["Case 1 tile"]
    A --> C["Case 2 tile"]
    A --> D["Case 3 tile"]
    A --> E["Case 4 tile"]
    A --> F["Case 5 tile"]
    A --> G["Case 6 tile"]

    B --> H["Stage badge"]
    B --> I["Residual sparkline"]
    B --> J["Physics verdict"]

    C --> H2["Stage badge"]
    C --> I2["Residual sparkline"]
    C --> J2["Physics verdict"]

    D --> H3["Stage badge"]
    D --> I3["Residual sparkline"]
    D --> J3["Physics verdict"]

    E --> H4["Stage badge"]
    E --> I4["Residual sparkline"]
    E --> J4["Physics verdict"]

    F --> H5["Stage badge"]
    F --> I5["Residual sparkline"]
    F --> J5["Physics verdict"]

    G --> H6["Stage badge"]
    G --> I6["Residual sparkline"]
    G --> J6["Physics verdict"]

    A --> Z["Global board: 6/6 delivery decision"]
```

### 4.4 Live demo 中怎么用

这张监视墙要在 live demo 一开始就出现，然后在 30-60 秒内让观众看到：

- 6 个 tile 一起推进
- 某些 case 先完成 mesh
- 某些 case 进入 solver
- 最后全部进入 QA 和 delivery verdict

观众会立刻把项目感知成“在调度一组仿真任务的系统”，而不只是“跑一条脚本”

---

## 5. 物理检查机制：要做成“为什么现在交付”的决策板

### 5.1 现在缺的不是检查本身，而是“交付解释层”

当前系统已经有：

- mesh validation
- numerics validation
- physics validation
- objective validation

但在 Demo 里，这些还是散在证据点里，没被组织成一个明确的交付结论。

### 5.2 建议新增一个“Delivery Decision Panel”

针对代表案例，做一个决策板：

| 检查层 | 代表指标 | 当前值/状态 | 结论 |
|---|---|---|---|
| Mesh | `Mesh OK`, max aspect ratio, non-orthogonality | OK | 允许进入求解 |
| Numerics | all fields converged, final residual threshold | Passed | 允许结束数值推进 |
| Physics | mass balance / non-physical markers / residual quality | Passed | 结果物理上可接受 |
| Objective | MVP target satisfied | Passed | 允许作为 demo result 交付 |

### 5.3 必须说出的句子

> “我们不是因为求解器停了就交付，而是因为 mesh、numerics、physics、objective 四层判据都允许交付，所以在这里收口，而不是继续盲算。”

### 5.4 现有代码里已经可直接借用的物理判据

目前 numerics/physics 层已经有可以讲的硬逻辑：

- numerics thresholds：
  - `max_final_residual = 1e-4`
  - `warn_final_residual = 1e-3`
  - `all_fields_converged`
  - `convergence_hint`
- physics checks：
  - mass balance
  - force coefficient sanity
  - non-physical markers
  - turbulence sanity
  - velocity magnitude sanity
  - boundary consistency
  - residual quality

这意味着“物理检查机制”不是要新发明，而是要把已有判据做成可视化、可解释的交付面板。

---

## 6. 新版 20 分钟汇报结构建议

| 阶段 | 时长 | 重点 |
|---|---|---|
| 问题与路线 | 4 分钟 | 为什么立项、三层架构、为什么从 simple geometry 起步 |
| 6 算例监视墙 | 4 分钟 | 统一展示 6 case orchestration，不再只给单条 terminal |
| 单案例物理证据 | 4 分钟 | 高分辨云图 + residual + checkMesh + field result |
| 交付决策板 | 3 分钟 | 为什么停在这里并交付，而不是继续计算 |
| 治理边界 | 3 分钟 | advisory-only、operator approval、workflow |
| 资源与下一步 | 2 分钟 | 立项后扩展方向 |

---

## 7. 推荐开发任务分配

### 7.1 GPT-5.4：主实现

负责：

- 6-case synchronous monitoring wall
- delivery decision panel
- 高分辨可视化资产增强

建议 ownership：

- `scripts/`
- `docs/CFD_PROJECT_DEMO_20MIN.html`
- `docs/CFD_PROJECT_LIVE_DEMO_RUNBOOK.md`
- 新增 `docs/demo_assets/generated/monitor_*`

### 7.2 MiniMax-2.7：叙事包装

负责：

- slide 文案重排
- 把监视墙、交付判据板接进 20 分钟讲稿
- 让话术更像“系统在做决策”，不是“我们在解释结果”

### 7.3 Opus 4.6：物理诚实性审阅

负责：

- 审查“同步监视”是否有误导
- 审查“交付判据”是否过度承诺
- 审查“云图增强”是否被讲成了物理真实性提升，而不是展示增强

---

## 8. 发给 GPT-5.4 的主任务提示词

```text
继续在 /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench 上工作。

当前项目现阶段的目标不是新增底层治理功能，而是把项目 Demo 提升到“更震撼、更可见、更能解释为什么当前结果可交付”的状态。

你现在是一名有 10 年经验的 CFD 软件架构师。
这轮不要继续陷入测试覆盖率或底层收口。重点是 Demo 强化。

本轮必须优先处理 3 个问题：
1. 现有云图清晰度不足，需要提高结果图的信息密度和展示冲击力
2. 需要一个 6 算例同步监视图，展示 multi-case orchestration
3. 需要一个“物理检查为何允许交付”的决策板，而不是只展示 residual/checkMesh 证据点

先阅读：
1. /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/CFD_PROJECT_DEMO_20MIN.html
2. /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/CFD_PROJECT_LIVE_DEMO_RUNBOOK.md
3. /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/CFD_PROJECT_DEMO_ASSETS.md
4. /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/scripts/generate_demo_visual_assets.py
5. /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/services/numerics_validation/schemas.py
6. /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/services/numerics_validation/service.py
7. /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/services/physics_validation/service.py

在开始实现前，你必须先输出：

1. 一个 Markdown 表格：
- 左列：拟增强资产
- 右列：对应的物理/治理问题
- 第三列：生成方式
- 第四列：是否可用于 live demo

2. 一个 Mermaid 图：
展示 6-case monitoring wall 如何从 baseline run / logs / reports 聚合到 live monitor dashboard 和 delivery decision board

3. 对每个关键资产写“物理必要性说明”：
- 为什么高清云图不是纯美化
- 为什么 6-case 监视墙能更好证明系统能力
- 为什么 delivery decision panel 是必须的

本轮必须完成：
1. 产出一个 6-case monitoring wall（HTML 或等价可展示资产）
2. 产出一个 delivery decision panel（至少针对代表案例）
3. 升级现有高分辨结果图，优先改善外流尾迹和内部速度分布可读性
4. 更新：
   - /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/CFD_PROJECT_DEMO_20MIN.html
   - /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/CFD_PROJECT_LIVE_DEMO_RUNBOOK.md
   - /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/CFD_PROJECT_DEMO_ASSETS.md

本轮明确不做：
1. 不把串行 baseline 伪装成 HPC 并行
2. 不把展示增强讲成物理真实性已经大幅提升
3. 不新增复杂 fixture
4. 不继续做底层治理硬化

最终输出必须严格包含：
1. 增强资产规划表
2. Mermaid 数据流图
3. 物理必要性说明
4. Files changed
5. What was enhanced
6. What is now stronger in the demo
7. Remaining honesty boundaries
8. Next recommended task
```

---

## 9. 发给 MiniMax-2.7 的包装提示词

```text
继续在 /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench 上工作。

这轮你的任务不是新增功能，而是把 Demo 叙事重新包装成“系统正在同时监视多算例，并基于物理检查决定是否交付”的风格。

先阅读：
1. /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/CFD_PROJECT_DEMO_SLIDES.md
2. /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/CFD_PROJECT_DEMO_20MIN.html
3. /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/CFD_PROJECT_LIVE_DEMO_RUNBOOK.md
4. /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/CFD_PROJECT_DEMO_ENHANCEMENT_PLAN.md

本轮唯一目标：
重写 live demo 叙事顺序和口播重点，让观众先看到 6-case monitor，再看到 delivery decision，而不是只看到单案例证据。

最终输出必须包含：
1. 新版页面/段落顺序
2. 哪几句必须说
3. 哪几句必须避免
4. Files changed
5. What was repackaged
```

---

## 10. 最重要的原则

这轮增强必须同时满足两件事：

1. **更强的视觉冲击**
2. **更诚实的物理叙事**

最忌讳的做法是：

- 把“展示更漂亮”讲成“结果更真实”
- 把“统一监视 6 个 case”讲成“6 个 solver 真并行”
- 把“当前判据允许收口”讲成“系统已经具备工业级交付能力”

正确叙事应该是：

> 我们已经有一条能同时监视多算例、能给出物理检查结论、能解释为什么当前结果允许交付的系统级闭环。下一步是在这个可信闭环上提升物理复杂度和展示保真度。
