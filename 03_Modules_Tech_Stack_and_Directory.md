# 本机版 CFD-AI 系统蓝图 v1
## 03｜模块边界、目录树与技术栈

## 1. 模块边界设计

### 1.1 `cad_ingest`
职责：
- 接收 STEP / IGES / BREP
- 生成统一内部表示
- 记录文件元信息
- 建立案例目录

输入：
- 用户上传 CAD 文件

输出：
- 标准化 CAD 资产记录
- 几何文件路径
- metadata.json

---

### 1.2 `cad_quality_gate`
职责：
- 非流形检查
- 开边/坏边检查
- 小面/薄缝/重复体检查
- 是否可形成封闭流体域
- patch 候选识别
- issue 定位与结构化输出

输入：
- 标准化几何

输出：
- `quality_report.json`
- `issues.json`
- `topology_refs.json`

---

### 1.3 `geometry_healer`
职责：
- heal shapes
- sew faces
- remove duplicates
- small feature cleanup
- tolerance-based repair

输入：
- 几何对象
- 质量报告

输出：
- healed geometry
- heal log
- residual issue report

---

### 1.4 `domain_builder`
职责：
- 外流域包络
- 内流域抽取
- 装配体过滤
- 流体区确定
- patch 初分组

输入：
- healed geometry
- 仿真类型
- 用户最少必要参数

输出：
- fluid domain geometry
- boundary candidates
- region map

---

### 1.5 `mesh_builder`
职责：
- Gmsh headless meshing
- snappyHexMesh route
- cfMesh fallback
- 网格质量指标采集

输入：
- fluid domain
- meshing config

输出：
- mesh assets
- mesh quality report
- mesh logs

---

### 1.6 `case_planner`
职责：
- 判断 solver
- 判断 turbulence model
- 选择 steady/transient
- 生成 case skeleton
- 生成所需字段计划

输入：
- 仿真目标
- 网格信息
- 用户参数

输出：
- `case_plan.json`

---

### 1.7 `foam_case_generator`
职责：
- 生成 `0/`
- 生成 `constant/`
- 生成 `system/`
- 生成物性、边界条件、数值格式、控制参数

输入：
- case plan
- patch map
- mesh

输出：
- 完整 OpenFOAM case 目录

---

### 1.8 `runner`
职责：
- mesh convert/check
- run solver
- monitor residuals
- capture logs
- stop/restart

输入：
- case 目录

输出：
- 运行日志
- 状态指标
- 中间结果

---

### 1.9 `reviewer_corrector`
职责：
- 解析 OpenFOAM 错误
- 分类错误
- 判断可自动修复范围
- 修改 case 参数
- 发起重跑

输入：
- logs
- case config
- previous decisions

输出：
- corrected config
- retry decision
- explanation

---

### 1.10 `postprocessor`
职责：
- 计算关键量
- 提取压降/升阻力/流量等
- 生成切面图、等值图、残差图
- 导出截图和摘要

输入：
- 仿真结果

输出：
- `results.json`
- images
- plots
- summary

---

### 1.11 `physical_sanity_checker`
职责：
- 残差是否合理
- 质量守恒检查
- 压降/速度场是否离谱
- 关键指标是否越界
- 给出红黄绿灯判断

输入：
- 仿真结果
- case plan

输出：
- sanity report
- risk flags

---

### 1.12 `reporter`
职责：
- 项目摘要
- 参数摘要
- 几何问题摘要
- 网格质量摘要
- 仿真结果摘要
- 风险与建议
- 导出 markdown/pdf/html

---

### 1.13 `orchestrator`
职责：
- 管理状态流转
- 串联模块
- 失败重试
- 事件日志
- 调度 LLM 与确定性工具

---

## 2. 建议目录树

```text
cfd-ai-workbench/
├─ README.md
├─ pyproject.toml
├─ .env.example
├─ configs/
│  ├─ app.yaml
│  ├─ llm.yaml
│  ├─ openfoam.yaml
│  ├─ meshing.yaml
│  ├─ templates/
│  │  ├─ external_flow_steady.yaml
│  │  ├─ internal_flow_steady.yaml
│  │  └─ turbulence_defaults.yaml
│  └─ error_taxonomy.yaml
├─ apps/
│  ├─ web/
│  │  ├─ streamlit_app.py
│  │  ├─ pages/
│  │  │  ├─ 01_projects.py
│  │  │  ├─ 02_case_detail.py
│  │  │  ├─ 03_logs.py
│  │  │  ├─ 04_results.py
│  │  │  └─ 05_reports.py
│  │  └─ components/
│  │     ├─ status_timeline.py
│  │     ├─ issue_table.py
│  │     ├─ mesh_metrics.py
│  │     └─ result_gallery.py
│  └─ api/
│     ├─ main.py
│     ├─ routes/
│     │  ├─ projects.py
│     │  ├─ cases.py
│     │  ├─ upload.py
│     │  ├─ runs.py
│     │  └─ reports.py
│     └─ schemas/
│        ├─ project.py
│        ├─ case.py
│        └─ report.py
├─ core/
│  ├─ orchestrator/
│  │  ├─ engine.py
│  │  ├─ state_machine.py
│  │  ├─ events.py
│  │  └─ retry_policy.py
│  ├─ domain/
│  │  ├─ models.py
│  │  ├─ enums.py
│  │  ├─ issue_types.py
│  │  └─ result_types.py
│  ├─ storage/
│  │  ├─ paths.py
│  │  ├─ case_store.py
│  │  └─ artifact_store.py
│  ├─ llm/
│  │  ├─ client.py
│  │  ├─ prompts/
│  │  │  ├─ case_planner.md
│  │  │  ├─ reviewer.md
│  │  │  ├─ reporter.md
│  │  │  └─ boundary_inference.md
│  │  ├─ parsers.py
│  │  └─ models.yaml
│  └─ utils/
│     ├─ logging.py
│     ├─ json_io.py
│     ├─ subprocess.py
│     └─ hashing.py
├─ services/
│  ├─ cad_ingest/
│  │  ├─ service.py
│  │  └─ parsers.py
│  ├─ cad_quality_gate/
│  │  ├─ service.py
│  │  ├─ detectors/
│  │  │  ├─ non_manifold.py
│  │  │  ├─ small_faces.py
│  │  │  ├─ open_edges.py
│  │  │  ├─ duplicate_shapes.py
│  │  │  └─ fluid_domain_readiness.py
│  │  ├─ schemas.py
│  │  └─ reporters.py
│  ├─ geometry_healer/
│  │  ├─ service.py
│  │  ├─ occ_heal.py
│  │  └─ gmsh_heal.py
│  ├─ domain_builder/
│  │  ├─ service.py
│  │  ├─ external_flow.py
│  │  ├─ internal_flow.py
│  │  └─ boundary_grouping.py
│  ├─ mesh_builder/
│  │  ├─ service.py
│  │  ├─ gmsh_builder.py
│  │  ├─ snappy_builder.py
│  │  ├─ cfmesh_builder.py
│  │  └─ quality.py
│  ├─ case_planner/
│  │  ├─ service.py
│  │  ├─ rules.py
│  │  └─ llm_bridge.py
│  ├─ foam_case_generator/
│  │  ├─ service.py
│  │  ├─ writers/
│  │  │  ├─ fields.py
│  │  │  ├─ transport.py
│  │  │  ├─ turbulence.py
│  │  │  ├─ fv_schemes.py
│  │  │  ├─ fv_solution.py
│  │  │  └─ control_dict.py
│  ├─ runner/
│  │  ├─ service.py
│  │  ├─ openfoam_runner.py
│  │  ├─ monitor.py
│  │  └─ parser.py
│  ├─ reviewer_corrector/
│  │  ├─ service.py
│  │  ├─ log_classifier.py
│  │  ├─ patchers.py
│  │  └─ retry_rules.py
│  ├─ postprocessor/
│  │  ├─ service.py
│  │  ├─ extractors.py
│  │  ├─ plots.py
│  │  └─ screenshots.py
│  ├─ physical_sanity_checker/
│  │  ├─ service.py
│  │  ├─ checks.py
│  │  └─ thresholds.py
│  └─ reporter/
│     ├─ service.py
│     ├─ templates/
│     │  ├─ case_report.md.j2
│     │  └─ executive_summary.md.j2
│     └─ exporters.py
├─ adapters/
│  ├─ occ/
│  │  ├─ topology.py
│  │  ├─ healing.py
│  │  └─ refs.py
│  ├─ gmsh/
│  │  ├─ api.py
│  │  ├─ occ_bridge.py
│  │  └─ mesh_export.py
│  ├─ openfoam/
│  │  ├─ commands.py
│  │  ├─ dictionary_io.py
│  │  └─ parsers.py
│  └─ paraview/
│     ├─ pvpython_scripts.py
│     └─ screenshots.py
├─ data/
│  ├─ examples/
│  ├─ templates/
│  └─ benchmarks/
├─ workspace/
│  ├─ projects/
│  └─ cache/
├─ tests/
│  ├─ unit/
│  ├─ integration/
│  ├─ e2e/
│  └─ fixtures/
├─ scripts/
│  ├─ setup_env.sh
│  ├─ run_local.sh
│  ├─ install_openfoam.sh
│  ├─ install_gmsh.sh
│  └─ smoke_test.sh
└─ docs/
   ├─ architecture.md
   ├─ workflow.md
   ├─ error_taxonomy.md
   ├─ prompts.md
   └─ handoff/