# CFD-AI Workbench — 会前 Q&A 与备用页清单

> 本文档是 Round 13（Presentation Polish）的唯一产出。
> 目标：帮助讲者应对立项汇报中的追问，提供标准回答和备用页支撑。
> 前置材料：`CFD_PROJECT_DEMO_SLIDES.md`（10页讲稿）、`CFD_PROJECT_DEMO_REPORT.md`（完整报告）、`CFD_PROJECT_DEMO_ASSETS.md`（资产层）
> 状态：**已通过 Opus 4.6 最终审阅，可正式上会。**

---

## 1. 问题预判与建议回答

### Q1｜为什么是 simple geometry 而不是真实 aircraft CAD？

**为什么会被问：** 评审看到所有 fixture 都是简单几何，会质疑项目能否处理真实工业场景。

**建议回答（口播版，30 秒）：**
> "Simple geometry 是 MVP 起点，不是项目终点。我们选择它有五个理由：一，先在低风险场景验证三层架构的核心逻辑（bundle contract → runtime → QA → intervention），如果核心逻辑在简单几何上不成立，在复杂几何上必然失败；二，优先验证 producer/consumer bundle contract 的完整性；三，simple geometry 允许独立验证 runtime planning、mesh generation、QA gate 和 intervention chain，不受几何复杂度干扰；四，物理保真度渐进提升——先 internal-flow（4个），再 external-flow（2个），最后才扩展到真实 aircraft CAD；五，6/6 green 的 baseline 比'复杂 CAD 只跑过一次'对立项阶段更有说服力。"

**备用页支撑：** DEMO_SLIDES.md 第 3 页（"为什么从 simple geometry 起步"bullet）；DEMO_REPORT.md §3.2（5点完整论证）

---

### Q2｜6/6 green 代表什么物理精度？

**为什么会被问：** 评审可能把"全部通过"误解为"高精度物理验证通过"。

**建议回答（口播版，20 秒）：**
> "6/6 green 是 smoke-and-contract 测试，不是高保真物理验证。它证明的是：bundle contract 能稳定执行、runtime harness 能生成真实可运行的 OpenFOAM case、solver 能推进并收敛、QA gate 能识别失败。这个阶段不验证湍流模型保真度、网格收敛性或气动精度——那些是后续里程碑里的升级方向。"

**备用页支撑：** DEMO_ASSETS.md §4.3（"What the Baseline IS NOT"表格）；DEMO_REPORT.md §8（当前边界）

---

### Q3｜external-flow 为什么只有 2 个 fixture？

**为什么会被问：** 评审关心外流场覆盖度，可能认为 fixture 数量不足。

**建议回答（口播版，15 秒）：**
> "External-flow 目前有 2 个 fixture（simple_bluff_body 和 simple_airfoil_extrusion），覆盖钝体绕流和翼型绕流两类代表性场景。外流场的 outer-domain 由 runtime harness 持有，采用保守 proxy mesh policy，这符合 MVP 的保真度定位。后续扩展沿用同一 bundle contract，fixture 数量按需增加。"

**备用页支撑：** DEMO_SLIDES.md 第 4 页（fixture 结果表）；DEMO_REPORT.md §7.2（fixture 列表）

---

### Q4｜LLM 在系统里到底做什么？会不会改 solver 配置？

**为什么会被问：** 评审对"AI 控制 CFD"有本能警觉，需要明确边界。

**建议回答（口播版，30 秒）：**
> "LLM 只在 advisory 层工作，具体做四件事：一，失败归因（分析 QA gate 失败原因是 geometry、mesh、numerics 还是 physics）；二，policy 决策（判断是升级、operator 指导还是仅监控）；三，recovery playbook 生成（从批准清单里选建议，不执行）；四，operator approval 前的辅助说明。整个过程 advisory-only——operator 看 LLM 的分析，自己做决策，LLM 不改 solver 配置，不 bypass QA gate，不执行任何操作。"

**备用页支撑：** DEMO_ASSETS.md §6（Intervention 治理链图）；DEMO_ASSETS.md §8.7（QA State Machine Mermaid）

---

### Q5｜如果 QA gate fail 了，系统怎么处理？

**为什么会被问：** 评审关心 failure handling，想知道治理链是否真实可用。

**建议回答（口播版，25 秒）：**
> "QA gate 失败时，系统进入干预链：gate 报告 needs_review → intervention service 生成结构化失败归因报告 → policy service 判断类型（escalate / operator guidance / monitor-only）→ recovery selector 从批准清单选建议 → operator 在 API 上做人工审批并记录 provenance。整个链路是 advisory-only，operator 始终持有执行决策权。这次 baseline 6/6 green 所以干预链没有触发——系统设计是'按需触发'，不是'每次都触发'。"

**备用页支撑：** DEMO_ASSETS.md §6（治理链完整 Mermaid）；DEMO_ASSETS.md §8.8（Operator Identity Seam 图）

---

### Q6｜operator identity 怎么保证是真的？不是伪造的？

**为什么会被问：** 评审注意到治理链需要身份信息，可能质疑 provenance 可信度。

**建议回答（口播版，15 秒）：**
> "Operator identity 用于 audit provenance，不做 authN/authZ。系统信任 upstream gateway 设置的头信息——部署时保证只有经过身份验证的流量才能到达 API。HANDOFF 文档有完整的 identity seam 说明，包括 gateway_headers 和 request_state_json 两种模式。这个 seam 解决的是'决策能追溯到人'，不是'防止未授权访问'。"

**不需要备用页**，口播即可。如需深度解释：DEMO_ASSETS.md §8.8；HANDOFF.md §Operator Identity Provider Deployment

---

### Q7｜为什么不直接用商业 CFD 软件？自研的价值在哪里？

**为什么会被问：** 评审质疑"为什么不买成熟的"。

**建议回答（口播版，20 秒）：**
> "本项目不替代求解器——OpenFOAM 就是我们的求解器。项目解决的是三类行业痛点：一，几何理解到仿真输入的断层（CAD/STL geometry 不能稳定转化为可运行 CFD input）；二，自动化链条没有治理（能跑但不能解释失败、不能追溯责任）；三，LLM 被误放在执行路径（引入不可审计的 physics-critical 风险）。这三个问题商业 CFD 软件不解决，我们的价值在 harness 层和 governance 层。"

**不需要备用页**，口播即可。

---

### Q8｜为什么没有用更复杂的湍流模型？

**为什么会被问：** 评审关心物理保真度，看到 simpleFoam + kEpsilon 可能觉得太基础。

**建议回答（口播版，15 秒）：**
> "MVP 阶段使用 steady-state solvers 和基础湍流模型，目标不是高保真气动分析，而是验证闭环可运行性。复杂湍流模型（LES、DES 等）和网格收敛研究是后续里程碑中的扩展方向——在核心逻辑（bundle contract → runtime → QA → governance）验证完毕之前，引入物理复杂度只会掩盖问题。"

**不需要备用页**，口播即可。已在 DEMO_REPORT.md §8 和 DEMO_SLIDES.md 第 8 页明确说明。

---

### Q9｜干预链路这次为什么没有触发？是否只是演示用的桩代码？

**为什么会被问：** 评审看到 6/6 green，可能会质疑 intervention chain 是空壳。

**建议回答（口播版，25 秒）：**
> "干预链是'按需触发'，不是'每次都触发'——这正是设计意图。所有 6 个 fixture QA gate 全通过，意味着没有 needs_review 节点，干预链自然不需要激活。如果任何一个 fixture 失败（比如 mesh 质量不达标或 solver 不收敛），干预链会立即激活：QA gate 报告 needs_review → 生成失败归因 artifact → policy 判断升级类型 → 给出 recovery 建议 → operator 人工审批。这不是桩代码，是真实的governed trigger。"

**需要精炼口播段落**（见本文档 §3）

---

### Q10｜3-4 个人 3 个月能完成什么？资源投入够吗？

**为什么会被问：** 评审关心立项后的投入产出比。

**建议回答（口播版，20 秒）：**
> "近期（M1-M3）3-4 人主要做三件事：一，把已有的 6-fixture baseline 固化成 CI 标准；二，把 Demo 材料工程化为可重复展示的产品；三，引入 2-3 个有业务代表性的新 fixture。这些不是构建新系统，是把已验证的闭环工程化、产品化。中期（M4-M6）需要 CFD 领域专业知识介入，建议与航空 CFD 工程师协作。"

**备用页支撑：** DEMO_REPORT.md §9.1（资源需求概算表格）；DEMO_SLIDES.md 第 9 页（里程碑规划）

---

## 2. 需要备用页支撑的问题索引

| 问题 | 需要备用页 | 所在文档 / 页码 |
|------|-----------|--------------|
| Q1：为什么 simple geometry | ✅ | DEMO_SLIDES.md 第 3 页；DEMO_REPORT.md §3.2 |
| Q2：6/6 green 精度含义 | ✅ | DEMO_ASSETS.md §4.3（IS NOT 表）；DEMO_REPORT.md §8 |
| Q4：LLM 职责边界 | ✅ | DEMO_ASSETS.md §6；§8.7 |
| Q5：failure handling | ✅ | DEMO_ASSETS.md §6；§8.8 |
| Q9：干预链按需触发 | ✅ | DEMO_ASSETS.md §8.7（QA State Machine） |
| Q10：资源投入 | ✅ | DEMO_REPORT.md §9.1；DEMO_SLIDES.md 第 9 页 |

**不需要备用页的问题：** Q3、Q6、Q7、Q8 — 口播即可。

---

## 3. 标准口播段落（可直接背诵或改写）

### 3.1 "干预链为何没触发"标准回答

> "这次 baseline 6/6 green，所以干预链没有触发——这是正常的。干预链的设计是'按需触发'，不是'每次都执行'。当 QA gate 报告 needs_review 时，干预链才会激活：生成失败归因、policy 判断类型、recovery 给出建议、operator 人工审批。这就像飞机的安全气囊——平时不用是正常的，用的时候必须有明确的激活条件。"

### 3.2 "为什么从 simple geometry 起步"精炼口播版（30 秒）

> "选择 simple geometry 不是因为做不了复杂 CAD，而是遵循安全工程原则：先在低风险场景验证核心逻辑，再渐进增加复杂度。具体说——先验证 bundle contract 能稳定交付，先验证 runtime 能正确执行 QA gate，先验证干预链能正确归因。这三件事在 simple geometry 上验证完毕，再扩展到复杂几何，失败成本更低，调试效率更高。Simple geometry 是 MVP 的起点，不是项目的终点。"

### 3.3 "6/6 green 不是高精度验证"标准回答

> "6/6 green 代表的是 smoke-and-contract 测试通过——证明闭环可以跑通、solver 可以收敛、QA 可以识别问题。这不是物理精度验证，不证明湍流模型保真、网格收敛或气动准确性。那些验证需要独立的网格敏感性研究和实验对比，是后续里程碑里的目标。当前阶段的价值在于：证明了从几何输入到仿真闭环这条链路是成立的。"

### 3.4 "AI 不在执行路径"标准回答

> "我们的 AI 在 advisory 层，不在执行层。具体说：LLM 做四件事——失败归因、policy 决策、recovery 建议、operator 辅助说明。它输出的都是文字建议，不是可执行代码。它不改 blockMeshDict，不改 fvSchemes，不改任何 solver 配置。所有执行决策由 operator 人工做出，AI 只提供分析和建议。这和我们不用 AI 控制飞机是一样的道理——AI 给飞行员提供信息，不替代飞行员操作。"

---

## 4. QA Gate 通过标准备用页草稿

> 此页为第 5 页（单案例物理闭环证据）的补充页。如评审追问"mesh 质量到底够不够"或"什么是 QA gate 的通过标准"，可切换至此页。

**标题：** QA Gate 通过标准 — MVP 级别定义

| QA Gate | 通过标准（MVP） | 当前 Baseline 结果 | 更高级别要求（后续里程碑） |
|---------|--------------|-----------------|----------------------|
| **Preflight** | case 文件存在、关键字典非空、边界条件 patch 名称一致 | 6/6 ✅ | — |
| **Mesh** | max aspect ratio < 1000；max non-orthogonality < 70°；无 open cells | 6/6 ✅ | max aspect ratio < 100；非正交 < 55°；y+ 合理性检查 |
| **Numerics** | 求解器返回 exit code 0；残差文件存在 | 6/6 ✅ | 监控残差下降趋势；检查柯朗数稳定性 |
| **Physics** | 速度场无全局反向；压力场无明显异常点 | 6/6 ✅ | 与实验值或参考解对比；湍流强度合理性 |
| **Objective** | 业务自定义目标（如压降、升力系数）有明确记录 | QA 主链已 service-owned 收束 | 引入物理目标函数和误差容忍 |

**标准口播：**
> "MVP 阶段的通过标准是结构合法性，不是物理精度。例如 mesh gate 检查 aspect ratio 和非正交性，不检查 y+ 值；physics gate 检查速度场有没有明显反向，不对比实验数据。这些更高级的检查是后续里程碑的升级方向，不是当前 MVP 的缺失。"

---

## 5. 快速跳转参考

| 评审可能追问的点 | 跳转至 |
|----------------|-------|
| "这不是真实 CAD" | DEMO_SLIDES.md 第 3 页（simple geometry 论证bullet）|
| "6/6 green 精度够吗" | DEMO_ASSETS.md §4.3（IS NOT 表）|
| "AI 会不会改 solver" | DEMO_ASSETS.md §6（治理链图）|
| "干预链是空壳吗" | DEMO_ASSETS.md §8.7（QA State Machine）|
| "external-flow 覆盖够吗" | DEMO_SLIDES.md 第 4 页（fixture 表，标注 runtime_harness）|
| "3 个月能做什么" | DEMO_REPORT.md §9.1（资源表格）|
| "精度怎么看" | DEMO_ASSETS.md §8.3/8.4/8.5（checkMesh + 残差 + 速度场）|
| "谁来承担责任" | DEMO_ASSETS.md §6（治理链 + operator identity seam）|

---

## 6. Q&A 环节时长建议

| 场景 | 建议时长 | 重点问题 |
|------|---------|---------|
| 立项汇报（有时间 Q&A） | 20-25 分钟 | Q1、Q2、Q4、Q10 |
| 阶段审查（5 分钟 Q&A） | 5 分钟 | Q1、Q2、Q9 |
| 快速 demo（无正式 Q&A） | 0 分钟 | 准备 3 个关键回答备用 |