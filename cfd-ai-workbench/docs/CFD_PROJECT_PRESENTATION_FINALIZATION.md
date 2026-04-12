# CFD-AI Workbench — 汇报展示定稿清单

> 本文档是 Round 11（Presentation Finalization）的唯一产出。
> 目标：将当前讲稿、图表、素材组织成一套"可直接上会"的落地清单和排版指导。
> 前置材料：`CFD_PROJECT_DEMO_SLIDES.md`（10页讲稿）、`CFD_PROJECT_DEMO_ASSETS.md`（资产层）、`demo_assets/generated/`（自动生成素材）

---

## 1. 汇报包组成现状 vs 就绪差距

| 组件 | 文件路径 | 状态 | 差距 |
|------|---------|------|------|
| 10页讲稿（中文） | `docs/CFD_PROJECT_DEMO_SLIDES.md` | ✅ 完成 | — |
| 资产层索引 | `docs/CFD_PROJECT_DEMO_REPORT.md` | ✅ 完成 | — |
| 资产层图文 | `docs/CFD_PROJECT_DEMO_ASSETS.md` | ✅ 完成 | — |
| 自动生成素材（5件） | `docs/demo_assets/generated/` | ✅ 完成 | — |
| 定稿排版指导 | **本文档** | ✅ 完成（本文） | — |
| **真实终端baseline截图** | `docs/demo_assets/manual/terminal_baseline_real.png` | ✅ 已完成 | 已自动补齐真实 Terminal 窗口截图 |
| **ParaView流场高分辨渲染图** | `docs/demo_assets/manual/paraview_bluff_body_wake.png` | ✅ 已完成 | 已通过 ParaView batch 渲染生成 bluff body 流场图 |
| **Case tree / checkMesh / JSON viewer 三选一** | `docs/demo_assets/manual/checkmesh_terminal.png` | ✅ 已完成 | 已自动补齐真实 checkMesh 终端截图；case tree 截图亦已备好 |

---

## 2. 最终页序（10页）

| # | 页面标题（完整版） | 页面标题（缩写版） | 建议用图 |
|---|-----------------|-----------------|---------|
| 1 | 项目背景 / 为什么立项 | 背景 | 无图，纯文字结论页 |
| 2 | 行业痛点 / 现有方案缺口 | 痛点 | 简洁对比表格 |
| 3 | 三层技术路线 | 路线 | 三层架构图（见DEMO_ASSETS Section 3） |
| 4 | 6-fixture Mixed-flow Baseline 结果 | Baseline | **真实终端baseline截图**（必须） |
| 5 | 单案例物理闭环证据 | 证据 | checkMesh摘要 + 残差收敛 + 速度场切片（可复用自动生成素材） |
| 6 | Producer → Runtime Contract | 契约 | Bundle contract Mermaid图（见DEMO_ASSETS Section 8.6） |
| 7 | Intervention / Governance / Advisory-only 边界 | 治理 | QA State Machine + Operator Identity Seam Mermaid图（见DEMO_ASSETS Section 8.7/8.8） |
| 8 | 当前边界与风险 | 边界 | 简洁风险列表 |
| 9 | 下一阶段规划 | 规划 | 路线图式文字页 |
| 10 | 结论 / 立项建议 | 结论 | 总结一页，可引用baseline图 |

---

## 3. 每页标题缩写版（PPT/Keynote页眉推荐）

```
第1页  [背景]     项目背景与立项目的
第2页  [痛点]     行业痛点与现有方案缺口
第3页  [路线]     三层技术架构
第4页  [Baseline] 6-Fixture Mixed-Flow Baseline 结果
第5页  [证据]     单案例物理闭环证据
第6页  [契约]     Producer → Runtime Bundle Contract
第7页  [治理]     Intervention Governance 与 Advisory-only 边界
第8页  [边界]     当前边界与风险
第9页  [规划]     下一阶段规划
第10页 [结论]     结论与立项建议
```

---

## 4. 每页用图指导

### 4.1 可直接复用自动生成素材的页面

| 页面 | 复用素材 | 路径 |
|------|---------|------|
| 第3页：三层技术路线 | 三层架构图（ASCII/Mermaid） | `CFD_PROJECT_DEMO_ASSETS.md` Section 3 |
| 第5页：物理证据 | checkMesh质量摘要 | `demo_assets/generated/checkmesh_quality_summary.png` |
| 第5页：物理证据 | 残差收敛曲线 | `demo_assets/generated/residual_convergence.png` |
| 第5页：物理证据 | 速度场切片 | `demo_assets/generated/velocity_slice.png` |
| 第6页：Bundle Contract | Bundle contract Mermaid | `CFD_PROJECT_DEMO_ASSETS.md` Section 8.6 |
| 第7页：治理边界 | QA State Machine Mermaid | `CFD_PROJECT_DEMO_ASSETS.md` Section 8.7 |
| 第7页：治理边界 | Operator Identity Seam Mermaid | `CFD_PROJECT_DEMO_ASSETS.md` Section 8.8 |

### 4.2 必须人工截图替换的页面

| 页面 | 截图内容 | 建议工具 | 说明 |
|------|---------|---------|------|
| **第4页：Baseline结果** | 真实终端baseline输出 | Terminal截图 | 已完成：`docs/demo_assets/manual/terminal_baseline_real.png` |
| **第5页：物理证据** | ParaView流场高分辨渲染（选一） | ParaView截图 | 已完成：`docs/demo_assets/manual/paraview_bluff_body_wake.png` |
| **第5页或补充页** | Case tree / checkMesh输出 / JSON viewer 三选一 | Finder截图或截图工具 | 已完成：`docs/demo_assets/manual/checkmesh_terminal.png`；备选 `case_tree_terminal_real.png` |

---

## 5. 必须补的 2-3 张高质感截图

### 截图 1（必须）：真实终端 Baseline 输出

**用途**：第4页 — 所有汇报中最重要的一张图

**获取方式**：
```bash
cd /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench
python scripts/run_simple_geometry_baseline.py
# 截图整个终端输出（包含6/6 green字样）
```

**规格建议**：
- 最小宽度：1200px
- 背景：深色主题（推荐）或与PPT背景一致
- 必须包含：通过/失败计数汇总行
- 已生成：`docs/demo_assets/manual/terminal_baseline_real.png`

---

### 截图 2（必须）：ParaView 高分辨流场渲染

**用途**：第5页 — 证明"不仅生成了文件，还产生了可解释的物理场"

**获取方式**：
1. 进入任一已完成的OpenFOAM case目录：
   ```bash
   cd /Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/workspace/projects/project_007004/case_007004/artifacts/case_generation/openfoam_case
   ```
2. 用ParaView打开，加载`U`文件（速度场）
3. 切片视图（Slice），配色用`降温色`（Blue-White-Red或Rainbow）
4. 截图，优先选`simple_bluff_body`的尾迹特征

**规格建议**：
- 最小宽度：1400px
- 建议比例：16:9
- 已生成：`docs/demo_assets/manual/paraview_bluff_body_wake.png`
- 如需替换风格，可另补：`docs/demo_assets/manual/paraview_airfoil_flow.png`

---

### 截图 3（建议三选一）：Case tree / checkMesh / JSON viewer

**用途**：第5页补充或第8页 — 展示"生成的OpenFOAM case是真实的、可检查的"

**三选一推荐**：

| 选项 | 推荐度 | 获取方式 |
|------|-------|---------|
| checkMesh输出（终端截图） | ⭐⭐⭐ 最高 | 运行`checkMesh > log.checkMesh`后截图终端输出 |
| Case目录树（Finder截图） | ⭐⭐ 中等 | 截图`openfoam_case/`目录结构 |
| JSON Viewer（浏览器/VSCode截图） | ⭐ 最低 | 截图任一`geometry_intake_report.json`在VSCode中的展开视图 |

**推荐优先选 checkMesh 终端输出**，因为它最直接证明"网格可运行"。

**已生成**：`docs/demo_assets/manual/checkmesh_terminal.png`

---

## 6. 统一视觉风格建议

### 6.1 配色方案

| 用途 | 建议颜色 | 说明 |
|------|---------|------|
| 主色（标题/强调） | `#1A73E8`（Google Blue） | 科技感，适合航空CFD主题 |
| 辅助色（次级文字） | `#5F6368`（中性灰） |  |
| 成功/通过色 | `#34A853`（绿色） | 用于标注6/6 green |
| 警告/边界标注 | `#FBBC04`（黄色） | 用于"当前边界"页的风险提示 |
| 深色背景（终端截图） | `#1E1E1E`（VSCode深色） | 与PPT白色背景形成对比 |
| 图表背景 | `#FFFFFF`或透明 | 便于叠加到PPT页 |

### 6.2 标题句式规范

每页**必须**包含一个"结论句"（主标题下方 5-10pt 灰色小字），格式统一为：

```
> [结论句内容]
```

示例：
- 第4页：`> 6/6 green — 项目已有真实系统成立性硬证据`
- 第7页：`> AI仅在治理层工作，不越权执行 physics-critical 操作`
- 第8页：`> 当前是MVP，不是工业级 fully autonomous system`

### 6.3 结论句位置

统一放在**页面底部居中**，前面加 `>` 符号，灰色，9-10pt。

### 6.4 图片排版规范

- **左图右文**（推荐）或**上图下文**
- 图片占页面不超过 60%
- 图片边框：圆角 4px，无描边
- 图片与文字间距：≥ 12px

---

## 7. Mermaid 演示序列图（页序可视化）

```mermaid
flowchart LR
    P1["第1页<br/>背景"] --> P2["第2页<br/>痛点"]
    P2 --> P3["第3页<br/>路线"]
    P3 --> P4["第4页<br/>Baseline ⚠️真实截图"]
    P4 --> P5["第5页<br/>证据"]
    P5 --> P6["第6页<br/>契约"]
    P6 --> P7["第7页<br/>治理"]
    P7 --> P8["第8页<br/>边界"]
    P8 --> P9["第9页<br/>规划"]
    P9 --> P10["第10页<br/>结论"]
```

---

## 8. 上会前最后检查清单

### 8.1 内容完整性

- [ ] 10页全部有内容，无空白页
- [ ] 每页底部有结论句（格式：`> 结论内容`）
- [ ] 第4页使用真实终端截图（不是自动生成素材）
- [ ] 第5页有物理证据（checkMesh + 残差 + 速度场）
- [ ] 第7页有治理边界图（QA State Machine + Identity Seam）
- [ ] 避免过度承诺：无"完全自动化"、"工业级精度"等表述

### 8.2 素材就绪

- [x] `docs/demo_assets/manual/terminal_baseline_real.png` 已存在
- [x] `docs/demo_assets/manual/paraview_*.png`（至少1张）已存在
- [x] `docs/demo_assets/manual/checkmesh_terminal.png`（三选一）已存在
- [ ] `demo_assets/generated/`下4张自动生成素材可正常访问

### 8.3 事实核查

- [ ] 汇报中6个fixture名称与`BASELINE_FIXTURES`一致（straight_pipe, elbow_duct, nozzle, backward_facing_step, simple_bluff_body, simple_airfoil_extrusion）
- [ ] 流动类型标注正确：internal-flow 4个（无outer_domain_owner），external-flow 2个（runtime_harness持有外域）
- [ ] "6/6 green"数字与`simple_geometry_regression_report.json`一致
- [ ] baseline_info.json 路径正确（格式：`workspace/simple_geometry_regression/<run_label>/baseline_info.json`）

### 8.4 Advisory-Only 边界确认

- [ ] 汇报中明确说明：LLM仅在advisory层，不直接修改solver配置
- [ ] 第7页（治理）突出"advisory-only"字样
- [ ] 无任何表述暗示"系统会自动执行recovery"

### 8.5 演示流畅性

- [ ] 建议总时长：18-22分钟（10页 × 平均2分钟）
- [ ] 第4页（Baseline）和第5页（物理证据）是重点展开页
- [ ] 预装好所有截图到演示设备（或准备两台显示器）
- [ ] 如有提问准备，预设3个Q&A：①为什么是simple geometry不是真实CAD；②external-flow精度；③LLM governance具体怎么运行

---

## 9. 快速参考：自动生成素材 vs 人工素材地图

```
docs/demo_assets/
├── generated/                        ← 自动生成（可直接用）
│   ├── baseline_terminal_summary.png  ← 第4页备选（优先换真实截图）
│   ├── baseline_terminal_summary.txt
│   ├── checkmesh_quality_summary.png  ← 第5页可用
│   ├── residual_convergence.png        ← 第5页可用
│   ├── velocity_slice.png              ← 第5页可用
│   └── demo_asset_manifest.json
└── manual/                            ← 已补齐的真实截图 / 手工质感素材
    ├── terminal_baseline_real.png      ← 第4页必须（真实终端） ✅
    ├── paraview_bluff_body_wake.png    ← 第5页推荐 ✅
    ├── paraview_airfoil_flow.png       ← 第5页备选（如需另补）
    ├── checkmesh_terminal.png          ← 第5页补充 ✅
    └── case_tree_terminal_real.png     ← 补充备选 ✅
```

---

## 10. 相关文档索引

| 文档 | 用途 |
|------|------|
| `CFD_PROJECT_DEMO_SLIDES.md` | 10页讲稿原文（含每页要点和汇报话术） |
| `CFD_PROJECT_DEMO_ASSETS.md` | 资产层：图表、Mermaid、证据路径、自动素材清单 |
| `CFD_PROJECT_DEMO_REPORT.md` | 完整汇报材料：问题定义、技术路线、边界、规划 |
| `CFD_HARNESS_AGENT_HANDOFF.md` | 架构决策历史、治理链实现细节 |
| `GEOMETRY_BUNDLE_CONTRACT.md` | Producer→Consumer契约详细说明 |
| `demo_assets/generated/demo_asset_manifest.json` | 自动生成素材清单（机器可读） |
