# CFD-AI Workbench — Live Demo Runbook

> 目标：让现场 Demo 看起来“系统能力强、证据链清晰、重点过程可见”，而不是把所有步骤一闪而过。  
> 适用场景：20 分钟立项汇报中的 6-8 分钟 live demo 段落。  
> 核心策略：**先展示监视墙与结果锚点，再拆物理证据和交付判据，最后回到治理闭环。**

---

## 1. Demo 总原则

### 1.1 不做“全流程裸跑”

不要从空白终端开始逐行跑完所有命令，然后让观众看 50 秒日志滚动。

那样会出现三个问题：
- 观众不知道重点在哪
- 关键证据会被日志冲掉
- 一旦现场卡顿，整场节奏会塌

### 1.2 正确节奏：监视墙 → 结果锚点 → 物理证据 → 交付判据 → contract → 治理边界

建议用下面这个顺序：

1. 先给观众看 6-case monitoring wall，让系统像“指挥台”而不是单条日志
2. 再给观众看 “6/6 green” 结果锚点
3. 再证明这不是脚本成功，而是 CFD 物理闭环成功
4. 再用 delivery decision panel 解释为什么当前结果允许交付
5. 再解释 producer → runtime contract 为什么让双仓协作可扩展
6. 最后强调 intervention / advisory-only 治理边界

### 1.3 新的保守 interactive live demo MVP

如果现场更适合“逐步点击、逐步展开、逐步看产物”的演示方式，当前推荐优先打开：

- `docs/CFD_INTERACTIVE_DEMO_MVP.html`
- 或启动 API 后访问：`http://127.0.0.1:8000/interactive-demo`

这条路径只做一件事：

- 固定一个主案例：`backward_facing_step`
- 固定一条真实链路：预览 → bundle → planning → mesh → solver → QA → delivery → governance
- 每一步都显式展示真实后端产物、真实日志或真实判据

必须保持一个新的角色分离：

- **Demo Case**：`backward_facing_step`
- **Benchmark Case**：`backward_facing_step_benchmark`

新的 benchmark case 是 paper-aligned validation anchor，不替换 interactive demo 主案例。

它的定位必须保持诚实：

- **单案例全链路操作式 live demo MVP**
- 不是 6-case selector
- 不是正式生产调度平台
- 不是任意 CAD 上传系统
- 不是 HPC 并行系统

这一页现在已经收口成更适合中文汇报环境的“仿真控制台”形态：

- 左侧主窗最大，承担几何理解、网格证据、残差回放和流场主图
- 中间只保留步骤推进，不再让页面像开发者后台
- 右侧只保留凝练监控、诚实边界和最近日志
- 原始 JSON、路径和日志默认折叠，只在需要时展开 Debug details

---

## 2. 建议的 8 分钟 Live Demo 结构

| 阶段 | 时长 | 屏幕上展示什么 | 这一段必须回答什么 |
|------|------|----------------|----------------------|
| A. Monitor Wall | 1.5 分钟 | `CFD_PROJECT_DEMO_MONITOR.html` | 这是一套统一监视 6 个算例的系统，不是单条终端日志 |
| B. Baseline 锚点 | 1 分钟 | `terminal_baseline_real.png` 或现场 baseline 输出 | 当前已经形成 6/6 replayable baseline |
| C. Demo-grade 物理证据 | 2 分钟 | checkMesh / residual / internal structure / mesh structure / external wake | 这些 green 是真 CFD 结果，不是脚本层 success |
| D. Delivery Decision | 1.5 分钟 | `delivery_decision_panel.png` | 当前为什么允许交付，而不是继续盲算 |
| E. Contract | 1 分钟 | OpenFOAM case tree + contract 页 | 双仓靠 canonical contract 对接，不是硬拼 |
| F. 治理闭环 | 1 分钟 | intervention/governance 页 | AI 在治理层，不在执行层 |

可选支线：

- `CFD_PROJECT_CASE_GALLERY.html`
- 只在还有 30-45 秒、且需要补“6 个案例完整性”时打开
- 默认不要让 supporting gallery 抢掉主线节奏

### 2.1 如果改用 interactive MVP，建议的 6 分钟路径

| 阶段 | 时长 | 屏幕上展示什么 | 这一段必须回答什么 |
|------|------|----------------|----------------------|
| A. Interactive opener | 1 分钟 | `http://127.0.0.1:8000/interactive-demo` | 这不是假动画，而是一条可逐步展开的真实 BFS 后端链路 |
| B. Geometry → Bundle → Planning | 1.5 分钟 | 页面 Step 1-4 | 上游 bundle 与 runtime planning 是否真实发生 |
| C. Mesh + Solver | 1.5 分钟 | 页面 Step 5-6 | 网格是否真实可运行、solver 是否真实推进 |
| D. QA + Delivery | 1.5 分钟 | 页面 Step 7-8 | 为什么现在允许交付，而不是继续盲算 |
| E. Governance boundary | 0.5 分钟 | 页面 Step 9 | 为什么本次没有触发 intervention，以及 advisory-only 边界 |

这条路径更适合“操作式 live demo”；原有 `monitor wall -> baseline -> evidence -> decision` 更适合“汇报式 live demo”。

当前页面内的视觉重点应固定为：

1. 先让左侧主窗占住观众视线
2. 在几何预处理阶段直接展示标注后的 inlet / outlet / walls / flow direction / domain extent
3. 在求解阶段让残差回放先进入主窗，再切换流场主图
4. 底部交付物只讲“系统交付了什么”，不要把源码文本当主视觉

---

## 3. 推荐现场展示顺序

```mermaid
flowchart LR
    A["先展示监视墙<br/>6-case orchestration view"] --> B["再展示结果锚点<br/>6/6 green"]
    B --> C["再展示物理证据<br/>mesh / residual / field"]
    C --> D["再展示交付判据<br/>delivery decision board"]
    D --> E["再解释contract<br/>bundle → runtime"]
    E --> F["最后讲治理边界<br/>advisory-only"]
```

---

## 4. 详细展示脚本

## 4.1 第一段：先给“监视墙”

### 屏幕内容

优先展示：
- `docs/CFD_PROJECT_DEMO_MONITOR.html`

### 停留时间

至少停 **20 秒**，先让观众看懂“6 个 tile + 统一指挥台”。

### 你要讲的话

> “我先不给大家看单条日志，而是直接给大家看系统视角。这里是 6 个算例的统一监视墙：每个 case 的流型、阶段、残差 sparkline、mesh/numerics/physics verdict 和最终 delivery verdict 都在同一屏上。”

### 必须补的诚实边界

> “这里强调的是 synchronized monitoring 和 multi-case orchestration，不是说当前 baseline 已经是 HPC 真并行。”

---

## 4.2 第二段：再给“结果锚点”

### 屏幕内容

优先展示：
- `docs/demo_assets/manual/terminal_baseline_real.png`

可选现场命令：

```bash
cd /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench
.venv/bin/python scripts/run_simple_geometry_baseline.py \
  --output-root workspace/simple_geometry_regression/live_demo_<timestamp>
```

### 停留时间

至少停 **12-15 秒**，不要一闪而过。

### 你要讲的话

> “我先不给大家看流程细节，先给最强证据。当前系统已经形成 6-fixture mixed-flow baseline，真实 replay 是 6/6 green。它不是某一个案例侥幸跑通，而是一条可以重复执行的系统级 baseline。”

### 补一句角色分离

> “这一页锚定的是 contract-stable baseline。后面的物理证据页会切到单独的 `demo_grade_v1` replay，让台阶、尾迹和网格结构更容易看清，但不会替代 baseline 的正式职责。”

> “另外我们现在还有一个单独的 `backward_facing_step_benchmark` validation anchor。它是为 paper-aligned benchmark 对照准备的，不参与 live demo 主舞台，也不替换当前主讲案例。”

### 要点

- 指给观众看：
  - `internal-flow 4/4 passed`
  - `external-flow 2/2 passed`
  - `6/6 passed`
- 停下来，确认观众真正看到这些字

---

## 4.3 可选支线：Supporting Gallery（只在有时间时打开）

这不是 live demo 主线的必经页，只在需要补“6-case 不是两个亮点案例”的完整性说明时再打开。

### 证据来源切换说明

- `Page 4`：继续使用 baseline 锚点
- `Page 5`：切到 `workspace/simple_geometry_regression/demo_mesh/20260330_demo_grade_v1_full_rerun2/simple_geometry_regression_report.json`
- 讲法固定为：
  - `baseline for regression`
  - `demo-grade replay for stage visibility`

### 屏幕内容

- `docs/CFD_PROJECT_CASE_GALLERY.html`

### 你要讲的话

> “主舞台我只深讲两个案例，但 baseline 的完整性来自 6 个案例共同成立。这里四个 supporting cases 各自补齐了稳定直管、转弯流、收缩加速和更接近航空语义的外流支撑。”

### 必须强调

> “这四个 supporting cases 不抢主讲深度，它们的价值是把 baseline 变成完整证据面，而不是两个漂亮样例。”

如果时间紧，这一页可以跳过，直接进入下面的主线物理证据页。

---

## 4.4 第四段：证明这是真 CFD，不是脚本成功

### 屏幕内容

按顺序展示：
1. `docs/demo_assets/generated/checkmesh_quality_summary.png`
2. `docs/demo_assets/generated/residual_convergence.png`
3. `docs/demo_assets/generated/internal_flow_feature_panel.png`
4. `docs/demo_assets/generated/mesh_structure_panel.png`
5. `docs/demo_assets/generated/external_flow_wake_panel.png`

### 每张图建议停留

- `checkMesh`：10 秒
- `residual`：12 秒
- `ParaView`：15 秒
- `velocity slice`：10 秒

### 你要讲的话

**讲 checkMesh 时：**
> “这一步回答的是：是不是只是生成了文件。这里的 `checkMesh` 来自 demo-grade replay，说明展示级加密后的网格依然是可运行的，不是形式存在。”

**讲 residual 时：**
> “这一步回答的是：solver 有没有真正推进。残差曲线来自 demo-grade replay，说明不是脚本层面的 success，而是形成了数值收敛历史。”

**讲 corrected internal-flow panel 时：**
> “这一步回答的是：观众能不能一眼看懂台阶流结构。我们现在直接展示完整台阶、台阶后低速/回流区和下游再发展，而不是给大家看一堆条带式采样。”

**讲 mesh structure panel 时：**
> “这一步回答的是：网格到底长什么样。`checkMesh` 说明它可运行，但这张图把 structured mesh 和 step 局部真正展示出来，让观众知道我们不是只在念日志指标。”

**讲 enhanced external wake panel 时：**
> “这一步回答的是：external-flow 分支是不是也有可见的物理结构。这里依然是展示增强，不是高保真宣传。”

### 演示重点

- 讲 corrected internal-flow 图时一定要先指出台阶位置，再讲回流区
- 讲 mesh structure 图时要明确说“这是网格证据，不是网格收敛结论”
- 讲 enhanced external wake 图时一定要停住，不要快速切过
- 用手指出：
  - 前缘低速区 / front-face zone
  - 尾迹低速区
  - 剪切层

---

## 4.5 第五段：展示“为什么现在允许交付”

### 屏幕内容

优先展示：
- `docs/demo_assets/generated/delivery_decision_panel.png`

### 停留时间

15 秒

### 你要讲的话

> “这里我强调的不是 solver 已经停了，而是为什么现在可以收口。mesh、numerics、physics、objective 四层判据一起构成当前 Demo 的交付理由。”

### 一定要说的句子

> “不是因为求解器停了就交付，而是因为 mesh、numerics、physics、objective 四层判据允许交付，所以在这里收口。”

### 诚实边界

> “这里的 objective gate 指当前 MVP demo delivery objective，不等同于后续工程 KPI 验证或认证级 objective validation。”

---

## 4.6 第六段：展示“系统真的生成了 OpenFOAM case”

### 屏幕内容

优先展示：
- `docs/demo_assets/manual/case_tree_terminal_real.png`
- 或 `docs/demo_assets/manual/checkmesh_terminal.png`

可选现场命令：

```bash
find workspace/projects/project_007001/case_007001/artifacts/case_generation/openfoam_case -maxdepth 2 -type f | sort | head -22
```

### 停留时间

10-12 秒

### 你要讲的话

> “这里不是概念层 artifact，而是 solver-ready 的 OpenFOAM case。大家可以看到 `blockMeshDict`、`controlDict`、`fvSchemes`、`fvSolution`、`U`、`p` 都是真实生成出来的。”

### 演示重点

只指 4 个文件：
- `system/blockMeshDict`
- `system/controlDict`
- `0/U`
- `0/p`

---

## 4.7 第七段：展示“为什么两个仓库不是硬拼”

### 屏幕内容

展示第 6 页 contract 页。

### 停留时间

12-15 秒

### 你要讲的话

> “上游不是直接改 OpenFOAM 文件，而是只输出 5 个 canonical artifacts。下游 runtime 按这 5 个结构化输入做 planning、case generation 和 QA。这样 producer 和 consumer 之间是 contract，不是 reach-through。”

补一句：

> “这就是为什么未来从 simple geometry 扩展到复杂 CAD，不需要重写整条系统。”

---

## 4.8 第八段：展示治理链，但不把它讲成“自动执行”

### 屏幕内容

展示第 7 页治理边界页。

### 停留时间

15 秒

### 你要讲的话

> “AI 在这里不碰 physics-critical 执行路径。它做的是失败归因、policy 决策、recovery 建议和 operator approval 辅助说明。也就是说，AI 在治理层，不在执行层。”

### 一定要说的句子

> “我们不是把 AI 变成自动驾驶员，而是让它成为副驾驶和记录员。”

如果被问“这次为什么没触发 intervention”：

> “因为 6/6 green，没有 `needs_review` 节点，所以干预链按需不触发。这正说明它不是每次乱跑，而是只在失败时激活。”

---

## 5. Live Demo 的最佳切换节奏

1. 全屏展示 `CFD_PROJECT_DEMO_MONITOR.html`
2. 回到第 4 页 baseline  
3. 切到第 5 页物理证据，逐张讲  
4. 切到第 5B 页 delivery decision  
5. 切到 case tree 截图或终端  
6. 切到第 6 页 contract  
7. 切到第 7 页治理边界  

如果现场需要补“6 个案例完整性”，只在第 2 步和第 3 步之间插入 supporting gallery。

每次切换都要先说一句：

- “这一步回答系统是不是在统一监视一组算例。”
- “这一步回答系统是否成立。”
- “这一步回答是不是物理上真的跑起来了。”
- “这一步回答为什么当前结果允许交付。”
- “这一步回答是不是生成了真实 solver case。”
- “这一步回答两个仓库是不是工程化对接。”
- “这一步回答 AI 会不会越权。”

如果改用 interactive MVP，这 7 句可以收成 5 句：

- “这一步回答几何与 bundle 是否真的导出。”
- “这一步回答 runtime planning 是否真的发生。”
- “这一步回答网格和 solver 是否真的推进。”
- “这一步回答为什么当前结果允许交付。”
- “这一步回答治理链为什么本次未触发，以及它为什么仍然重要。”

---

## 6. 备份动作：只有必要时才跑命令

默认 live demo 不应该靠敲命令来支撑节奏。

主舞台应以：

- `CFD_PROJECT_DEMO_MONITOR.html`
- `CFD_PROJECT_DEMO_20MIN.html`
- 已生成的图和页面

为主。

下面这些命令只作为兜底或会前刷新，不是 live demo 主线。

如果用 interactive MVP，现场主线同样不应该退化成命令表。命令只用于：

- 会前启动 API
- 页面加载失败时兜底刷新
- 会后复现单案例链路

### baseline

```bash
cd /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench
.venv/bin/python scripts/run_simple_geometry_baseline.py \
  --output-root workspace/simple_geometry_regression/live_demo_<timestamp>
```

### pre-show demo mesh refresh（不要现场跑）

```bash
cd /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench
uv run --no-project --with sqlalchemy --with pydantic --with pydantic-settings --with pyyaml --with docker --with celery --with redis --with httpx --with fastapi --with pillow --with numpy \
  python scripts/run_simple_geometry_demo_mesh.py \
  --producer-repo-root /Users/Zhuanz/Desktop/aircraft-cad-report \
  --output-root workspace/simple_geometry_regression/demo_mesh/20260330_demo_grade_v1_full_rerun2

uv run --no-project --with pydantic --with pydantic-settings --with pillow --with numpy \
  python scripts/generate_demo_visual_assets.py \
  --report-path workspace/simple_geometry_regression/demo_mesh/20260330_demo_grade_v1_full_rerun2/simple_geometry_regression_report.json
```

### case tree

```bash
find workspace/projects/project_007001/case_007001/artifacts/case_generation/openfoam_case -maxdepth 2 -type f | sort | head -22
```

### checkMesh 日志

```bash
tail -40 workspace/projects/project_007001/case_007001/artifacts/case_generation/openfoam_case/log.checkMesh
```

**不建议现场跑：**
- 不建议现场重新生成全部图表
- 不建议现场重新跑 `demo_grade_v1` 全 6 case replay
- 不建议现场从零打开 ParaView 调视角
- 不建议现场解释太多路径细节

**额外注意：**
- baseline 命令请单独运行，不要与其它 replay 并发复用同一输出目录

---

## 7. 会场上的“重点停顿点”

你必须刻意停住的 4 个地方：

1. `6/6 green` 结果行  
2. `checkMesh` 的 `Mesh OK` / 关键指标  
3. ParaView 尾迹图  
4. `advisory-only` 这一句  

---

## 8. 如果现场出问题，怎么兜底

### baseline 命令变慢

切回 `terminal_baseline_real.png`，继续讲：

> “为了节约时间，我用刚刚的真实截图继续讲，现场 replay 和归档证据是一致的。”

### Docker 临场异常

切回：
- baseline 终端截图
- checkMesh 图
- residual 图
- ParaView 图

话术：

> “今天重点展示的是系统能力与证据链，不是现场运维。我直接回到已归档证据继续讲核心逻辑。”

### ParaView 打不开

直接用 `paraview_bluff_body_wake.png`，不要现场调图。

---

## 9. 最终建议的 demo 口播节奏

- 第 1-3 页：6 分钟
- 第 4 页 baseline：3 分钟
- 第 5 页物理证据：4 分钟
- 第 6-7 页 contract + governance：4 分钟
- 第 8-10 页边界 + 规划 + 结论：3 分钟

**最佳 live demo 插入点：**
先讲到第 4 页，再说：

> “我不只给大家看 PPT，我切到真实产物上看 3 个关键证据。”

然后开始：
- baseline
- checkMesh
- ParaView / velocity
- case tree

最后切回第 6 页继续讲 contract 和治理边界。

---

## 10. 最后一条原则

**不要让 live demo 变成“看命令行滚日志”。**

你要让它看起来强大的方式，不是“多跑几步”，而是：

- 先给结果
- 再给证据
- 再解释为什么成立
- 最后强调边界可控

这样观众记住的是：

> “这个系统已经成立，而且团队知道自己在做什么。”
