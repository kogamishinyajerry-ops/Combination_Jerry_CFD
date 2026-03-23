# 本机版 CFD-AI 系统蓝图 v1
## 04｜MVP 任务顺序与执行策略

## 1. 开发总策略

目标不是先铺满功能，而是用最短路径把系统从“概念”推进到“可运行”。

开发原则：

1. 先有骨架，再补智能
2. 先做几何闸门，再做求解自动化
3. 先保证可解释失败，再追求一键成功
4. 先打通一条稳定主线，再扩求解器和复杂物理

---

## 2. MVP 任务顺序

## Phase 0：环境与骨架

### 目标
把最小可运行骨架搭起来。

### 任务
1. 建仓库目录
2. 配置 FastAPI + Streamlit
3. 建立 workspace 目录规范
4. 建立 case 状态机
5. 建立统一日志系统
6. 建立 artifact 存储规范

### 验收标准
- 能创建项目
- 能上传文件
- 能看到 case 状态流

---

## Phase 1：CAD 输入 + 质量闸门

### 目标
让系统知道“这个几何值不值得继续跑”。

### 任务
1. STEP/IGES/BREP 导入
2. 基础几何 metadata 提取
3. non-manifold detector
4. open-edge detector
5. small-face detector
6. duplicate-shape detector
7. 质量报告可视化

### 验收标准
- 上传几何后能生成结构化问题清单
- 每个问题有 element ref / description / severity

---

## Phase 2：修复 + 域提取

### 目标
从 CAD 实体走到 CFD 可用流体域。

### 任务
1. OCCT heal pipeline
2. Gmsh heal pipeline
3. 外流包络域构建
4. 内流流体域抽取
5. patch 初分组
6. residual issue 回报

### 验收标准
- 简单外流件能自动生成外流域
- 简单内流件能抽出流体域
- 失败时能解释失败原因

---

## Phase 3：网格

### 目标
让几何真正变成求解器可用输入。

### 任务
1. Gmsh headless meshing
2. mesh quality metrics
3. snappy 路线占位
4. 失败重试策略
5. 网格报告

### 验收标准
- 至少一条 meshing 路线稳定可用
- 生成质量报告与日志

---

## Phase 4：OpenFOAM case 生成

### 目标
自动写出可执行 case。

### 任务
1. case plan schema
2. simpleFoam 模板
3. pimpleFoam 模板
4. `0/`, `constant/`, `system/` writer
5. 基础 turbulence model 规则
6. boundary mapping

### 验收标准
- 对标准模板 case 能自动生成完整 case 目录

---

## Phase 5：运行 + 自动 review

### 目标
自动跑，并在失败时自动补救。

### 任务
1. OpenFOAM runner
2. residual 监控
3. 日志解析
4. 错误分类
5. patcher 规则
6. retry policy

### 验收标准
- 常规参数错误能自动修一次以上
- 失败时能输出明确 explanation

---

## Phase 6：后处理 + 物理审查 + 报告

### 目标
不是只跑通，而是输出有用结果。

### 任务
1. 残差图
2. 关键物理量提取
3. 结果截图
4. sanity checker
5. markdown/html 报告
6. UI 结果页

### 验收标准
- 能导出结果摘要与图
- 能标红不可信结果

---

## 3. 开发优先级建议

### 必须先做
- case 状态机
- 几何质量闸门
- 结构化 issue schema
- Gmsh meshing
- simpleFoam case 生成
- runner + log parser

### 可以延后
- 多 agent
- LangGraph
- React 前端
- 多求解器
- 批量参数扫掠
- HPC 提交
- PDF 驱动 case 生成

---

## 4. 实施顺序建议

如果今天立刻开工，推荐顺序：

1. 仓库骨架
2. case 状态机
3. CAD 质量闸门
4. Gmsh 网格 MVP
5. simpleFoam case 生成
6. runner + log parser
7. Streamlit 状态页
8. reviewer / corrector
9. 后处理与报告

---

## 5. 项目节奏建议

### 第一阶段目标
先拿到：

> STEP → 检测 → 修复 → 域提取 → 网格 → simpleFoam → 残差图

### 第二阶段目标
再做：

> 自动 review → 自动 patch → 重跑 → 结果摘要

### 第三阶段目标
最后再做：

> 控制台强化 → 报告系统 → 本地模型替换 → 批量任务

---

## 6. v1 成功标准

v1 不以“全自动覆盖所有工业件”为目标。  
v1 成功的定义是：

1. 能稳定处理一批简单外流件
2. 能稳定处理一批简单内流件
3. 对失败案例能给出结构化原因
4. 整个流程用户可看、可追踪、可导出
5. 后续扩展时不需要推翻架构