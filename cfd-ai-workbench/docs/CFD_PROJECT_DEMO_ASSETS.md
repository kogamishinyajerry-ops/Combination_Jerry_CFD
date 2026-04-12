# CFD-AI Workbench — Project Demo Assets

> This is the ready-to-present asset layer for project kickoffs, stage reviews, and stakeholder demos.
> For technical implementation details, see `CFD_PROJECT_DEMO_REPORT.md`.
> For page-by-page presentation copy, see `CFD_PROJECT_DEMO_SLIDES.md`.
> For architecture decisions and governance hardening history, see `CFD_HARNESS_AGENT_HANDOFF.md`.
> For final presentation checklist and layout guide, see `CFD_PROJECT_PRESENTATION_FINALIZATION.md`.

---

## 1. Project Status at a Glance

| Metric | Value |
|--------|-------|
| Baseline fixtures | 6 (4 internal-flow + 2 external-flow) |
| Baseline result | **6/6 green** — all passed |
| Run date | 2026-03-30 |
| Run duration | ~51 seconds |
| Real Docker replay | Yes — blockMesh + checkMesh + simpleFoam executed in `cfd-openfoam` container |
| Bundle contract | Stable — 5 canonical artifacts |
| Intervention governance chain | Complete — artifacts → policy → recovery → approval → workflow API |
| Provider modes | `gateway_headers`, `request_state_json`, `disabled` |

---

## 2. What Problem Does This Solve?

**Three industry pain points, one architecture answer:**

| Pain Point | What Goes Wrong | How This Project Addresses It |
|-----------|-----------------|------------------------------|
| **Geometry↔Solver gap** | CAD/STL geometry understanding cannot stably become runnable CFD input | `aircraft-cad-report` outputs a 5-artifact canonical geometry bundle consumed by the runtime harness without ad hoc coupling |
| **CFD pipeline has no governance** | Automation scripts "run" but cannot explain failures, attribute causes, or route to human operators | Runner-side QA chain (preflight → mesh → numerics → physics → objective) feeds a structured failure attribution → policy → recovery → approval chain |
| **LLM is misapplied to physics-critical mutations** | Giving LLMs direct solver control introduces physics-critical risk and makes failures unauditable | LLM stays in the advisory layer: attribution, escalation guidance, and human-readable recovery recommendations — never direct execution |

---

## 3. Three-Layer Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Geometry Intelligence SDK  (aircraft-cad-report)            │
│  Canonical 5-artifact bundle: geometry_semantics,            │
│  repair_plan, mesh_strategy, bc_strategy,                   │
│  initial_field_priors                                         │
└──────────────────────────┬────────────────────────────────────┘
                           │ Bundle contract (stable, versioned)
┌──────────────────────────▼────────────────────────────────────┐
│  Runtime Harness  (cfd-ai-workbench)                          │
│  Geometry intake → Case planning → Case generation             │
│  → OpenFOAM execution (blockMesh/checkMesh/simpleFoam)         │
│  → QA chain → Canonical artifact persistence                   │
└──────────────────────────┬────────────────────────────────────┘
                           │ Advisory only
┌──────────────────────────▼────────────────────────────────────┐
│  LLM Intervention Layer                                       │
│  Failure attribution → Policy decision →                       │
│  Recovery playbook → Operator approval → Workflow API           │
└─────────────────────────────────────────────────────────────┘
```

**Key boundary constraint:** The LLM layer **never directly modifies solver configuration**, bypasses QA gates, or executes recovery. It produces advisory artifacts that a human operator reviews and acts on.

---

## 4. 6-Fixture Mixed-Flow Baseline Results

### 4.1 Summary

| Metric | Value |
|--------|-------|
| Total fixtures | 6 |
| Passed | 6 |
| Failed | 0 |
| Internal-flow | 4/4 passed |
| External-flow | 2/2 passed |

### 4.2 Fixture Results

| # | Fixture | Flow Regime | Outer Domain Owner | Solver | Preflight | Mesh | Numerics | Physics |
|---|---------|------------|-------------------|--------|-----------|------|----------|---------|
| 1 | `straight_pipe` | internal | — | ✓ | ✓ | ✓ | ✓ | ✓ |
| 2 | `elbow_duct` | internal | — | ✓ | ✓ | ✓ | ✓ | ✓ |
| 3 | `nozzle` | internal | — | ✓ | ✓ | ✓ | ✓ | ✓ |
| 4 | `backward_facing_step` | internal | — | ✓ | ✓ | ✓ | ✓ | ✓ |
| 5 | `simple_bluff_body` | external | `runtime_harness` | ✓ | ✓ | ✓ | ✓ | ✓ |
| 6 | `simple_airfoil_extrusion` | external | `runtime_harness` | ✓ | ✓ | ✓ | ✓ | ✓ |

**All 6 fixtures: green. All QA gates passed. Real Docker execution.**

### 4.3 What the Baseline IS NOT

The baseline is a **replayable smoke-and-contract target** — it is **NOT**:

- A high-fidelity physics validation (structured blockMesh proxies, steady-state solvers, MVP numerical settings)
- A proof of turbulence model fidelity or mesh convergence
- An industrial-grade CFD accuracy regression target

### 4.4 Evidence Locations

| Evidence | Path |
|----------|------|
| Regression report (JSON) | `workspace/simple_geometry_regression/<run_label>/simple_geometry_regression_report.json` |
| Baseline info artifact | `workspace/simple_geometry_regression/<run_label>/baseline_info.json` |
| Per-fixture demo reports | `workspace/projects/project_007001-007006/case_007001-007006/artifacts/demo/*_mvp_report.json` |

---

## 5. Single-Case End-to-End Flow

```mermaid
flowchart TD
    G["Simple geometry input"]

    G --> B["Canonical geometry bundle export"]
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
    E --> F["blockMesh / OpenFOAM case"]
    F --> G["Solver Run (simpleFoam)"]
    G --> H["QA Chain"]
    H --> H1["preflight"]
    H --> H2["mesh validation"]
    H --> H3["numerics validation"]
    H --> H4["physics validation"]
    H --> H5["objective validation"]

    H --> I["Intervention artifacts"]
    I --> J["Policy / recovery guidance"]
    J --> K["Operator approval"]
    K --> L["Workflow API (read-only)"]
```

---

## 6. Intervention Governance Chain

The governance chain is **advisory-only** at every step:

```mermaid
flowchart LR
    QA["QA Gate<br/>needs_review"] --> IA["Intervention<br/>Artifact"]
    IA --> POL["Policy Decision<br/>escalate / guide / monitor"]
    POL --> REC["Recovery<br/>Playbook"]
    REC --> APPR["Operator<br/>Approval"]
    APPR --> WAPI["Workflow API<br/>(read-only breadcrumb)"]
```

| Step | What It Does | What It Does NOT Do |
|------|-------------|---------------------|
| Intervention artifacts | Structured failure attribution report | Executes nothing |
| Policy decision | Classifies: escalate / operator guidance / monitor-only | Modifies solver config |
| Recovery playbook | Selects from approved playbook set | Executes recovery |
| Operator approval | Human records explicit decision + notes | Auto-applies changes |
| Workflow API | Read-only aggregation of full chain | Triggers nothing |

**Security note:** Operator identity comes from a **trusted gateway seam** (`gateway_headers` or `request_state_json` mode). The API trusts upstream gateway headers for identity provenance but does not perform authentication or authorization.

---

## 7. Demo Script — Suggested Presentation Order

| # | Segment | Duration | Key Slide / Asset |
|---|---------|---------|-------------------|
| 1 | Problem framing | 2 min | Three pain points table (Section 2) |
| 2 | Architecture overview | 3 min | Three-layer diagram (Section 3) |
| 3 | 6-case monitor wall | 3 min | `CFD_PROJECT_DEMO_MONITOR.html` |
| 4 | 6-fixture baseline results | 3 min | **Live terminal replay** or fixture results table (Section 4) |
| 5 | Supporting-case gallery | 1 min | `CFD_PROJECT_CASE_GALLERY.html` |
| 6 | Single-case physical evidence | 3 min | checkMesh + residual + internal structure + mesh structure + external wake |
| 7 | Delivery decision | 2 min | `delivery_decision_panel.png` |
| 8 | BFS benchmark validation | 2 min | `bfs_validation_board.png` |
| 9 | Producer→Consumer contract | 2 min | Canonical 5-artifact bundle list |
| 10 | Governance chain | 3 min | Intervention chain diagram (Section 6) |
| 11 | What this is NOT | 1 min | Baseline limitations (Section 4.3) |
| 12 | Next steps | 1 min | Staged roadmap |

---

## 8. Visual Asset Layer

The project now has a first reusable demo-asset bundle under:

- `docs/demo_assets/generated/`

These assets are generated from real baseline evidence, not hand-drawn placeholders.

Current demo package now uses a **two-source evidence model**:

- **Baseline anchor**: `workspace/simple_geometry_regression/live_demo_recording_20260330/simple_geometry_regression_report.json`
- **Demo-grade visibility replay**: `workspace/simple_geometry_regression/demo_mesh/20260330_demo_grade_v1_full_rerun2/simple_geometry_regression_report.json`

The first proves the contract-stable replayable baseline. The second improves on-stage visibility of step, wake, acceleration, and mesh structure without changing the official baseline role.

### Interactive Live Demo MVP

除了静态汇报页和 monitor wall，现在还有一套更保守的 interactive live demo 入口：

| Asset | Status | Role | Path |
|-------|--------|------|------|
| 交互式中文仿真控制台 | ✅ Ready | 单案例、逐步点击、逐步展开真实 BFS 后端链路 | `docs/CFD_INTERACTIVE_DEMO_MVP.html` |

它的职责不是替代 baseline 页，而是补一种更“操作式”的展示体验：

- 只固定 `backward_facing_step`
- 只走一条完整链路
- 左侧主窗承担几何理解、网格证据、残差回放和流场主图
- 中间逐步点按钮，右侧只保留凝练监控，底部看真实产物卡片
- 原始 JSON / 路径 / 日志默认折叠，不再抢主舞台
- 明确保留诚实边界：不是生产调度平台，不是任意 CAD 上传系统，不是假动画

### Final HTML Source Map

| HTML page / module | Primary source | Why this source is used on stage |
|---|---|---|
| `CFD_PROJECT_DEMO_20MIN.html` Page 4 | `baseline` replay | This is the contract-stable anchor and must stay tied to the official 6/6 replayable baseline |
| `CFD_PROJECT_DEMO_MONITOR.html` | `demo_grade_v1` replay | This page opens the live demo because it makes the system look like a monitored multi-case wall rather than a terminal scroll |
| `CFD_INTERACTIVE_DEMO_MVP.html` | one real `backward_facing_step` session | This page is the conservative operator-style Chinese console: one case, one visible chain, one delivery decision path, with debug details hidden by default |
| `CFD_PROJECT_DEMO_20MIN.html` Page 5 | `demo_grade_v1` replay | These figures are for stage visibility only: clearer step, wake, mesh, and residual evidence |
| `CFD_PROJECT_DEMO_20MIN.html` Page 5B | `demo_grade_v1` replay | Delivery reasoning is easier to explain when the physical evidence and verdict board come from the same stage-visibility rerun |
| `CFD_PROJECT_DEMO_20MIN.html` Page 5C | `demo_grade_v1` replay + extracted BFS metrics | This page adds a stricter benchmark-framed validation board without pretending the demo case is already a high-fidelity verification closure |
| `CFD_PROJECT_CASE_GALLERY.html` | `demo_grade_v1` replay | Supporting cases should look visually consistent with the main stage evidence, while remaining secondary to the primary cases |

### 8.1 Ready Now — Auto-Generated Assets

| Asset | Status | Source | Path |
|-------|--------|--------|------|
| Baseline terminal summary | ✅ Ready | Baseline report JSON | `docs/demo_assets/generated/baseline_terminal_summary.png` |
| Baseline terminal summary text | ✅ Ready | Baseline report JSON | `docs/demo_assets/generated/baseline_terminal_summary.txt` |
| checkMesh quality summary | ✅ Ready | Demo-grade replay `log.checkMesh` files | `docs/demo_assets/generated/checkmesh_quality_summary.png` |
| Residual convergence plot | ✅ Ready | Demo-grade replay `postProcessing/residuals/0/residuals.dat` | `docs/demo_assets/generated/residual_convergence.png` |
| Velocity slice evidence | ✅ Ready | Final `U` field + generated cell centres | `docs/demo_assets/generated/velocity_slice.png` |
| Internal-flow structure view | ✅ Ready | Demo-grade replay `backward_facing_step` final `U` field | `docs/demo_assets/generated/internal_flow_feature_panel.png` |
| Mesh structure evidence | ✅ Ready | Demo-grade replay `backward_facing_step` cell-centre mesh layout | `docs/demo_assets/generated/mesh_structure_panel.png` |
| External-flow wake focus | ✅ Ready | Demo-grade replay `simple_bluff_body` final `U` field | `docs/demo_assets/generated/external_flow_wake_panel.png` |
| Delivery decision board | ✅ Ready | Demo-grade replay QA artifacts + delivery-scope objective framing | `docs/demo_assets/generated/delivery_decision_panel.png` |
| BFS validation metrics | ✅ Ready | Demo-grade replay case plan + `U` + `phi` + residuals + QA artifacts | `docs/demo_assets/generated/bfs_validation_metrics.json` |
| BFS reference table | ✅ Ready | Screened low-Re laminar sources + explicit like-for-like/unavailable states | `docs/demo_assets/generated/bfs_reference_table.json` |
| BFS stage validation board | ✅ Ready | Extracted BFS metrics + explicit benchmark-framed reference slots for the demo-case page | `docs/demo_assets/generated/bfs_validation_board.png` |
| BFS benchmark case summary | ✅ Ready | Real `backward_facing_step_benchmark` run aligned to Armaly 1983 Re=100 target | `docs/demo_assets/generated/bfs_benchmark_case_summary.json` |
| BFS benchmark comparison input | ✅ Ready | Real `backward_facing_step_benchmark` metrics + paper-alignment metadata + partial numeric comparison layer | `docs/demo_assets/generated/bfs_benchmark_comparison_input.json` |
| BFS Armaly Re=100 reference | ✅ Ready | Benchmark-only primary-source reference payload: real digitized `x_r/h` + real Figure 15 station list | `docs/demo_assets/generated/bfs_armaly_re100_reference.json` |
| BFS Armaly Re=100 comparison | ✅ Ready | Benchmark-only current vs reference comparison layer with explicit `partial_numeric_closure` status | `docs/demo_assets/generated/bfs_armaly_re100_comparison.json` |
| BFS benchmark validation board | ✅ Ready | Benchmark-only visual board for the paper-aligned case; kept separate from the live-demo BFS case | `docs/demo_assets/generated/bfs_benchmark_validation_board.png` |
| Supporting-case gallery data | ✅ Ready | Demo-grade replay + per-case field views | `docs/demo_assets/generated/case_gallery_data.json` |
| Straight-pipe supporting tile | ✅ Ready | Demo-grade replay `straight_pipe` final `U` field | `docs/demo_assets/generated/supporting_case_straight_pipe.png` |
| Elbow-duct supporting tile | ✅ Ready | Demo-grade replay `elbow_duct` final `U` field | `docs/demo_assets/generated/supporting_case_elbow_duct.png` |
| Nozzle supporting tile | ✅ Ready | Demo-grade replay `nozzle` final `U` field | `docs/demo_assets/generated/supporting_case_nozzle.png` |
| Simple-airfoil supporting tile | ✅ Ready | Demo-grade replay `simple_airfoil_extrusion` final `U` field | `docs/demo_assets/generated/supporting_case_simple_airfoil_extrusion.png` |
| 6-case monitor data | ✅ Ready | Demo-grade replay summary + per-case reports | `docs/demo_assets/generated/monitor_wall_data.json` |
| Delivery decision data | ✅ Ready | Demo-grade replay QA artifacts + demo delivery reasoning | `docs/demo_assets/generated/delivery_decision_data.json` |
| Live monitor wall page | ✅ Ready | Generated HTML dashboard | `docs/CFD_PROJECT_DEMO_MONITOR.html` |
| Supporting-case gallery page | ✅ Ready | Generated HTML gallery | `docs/CFD_PROJECT_CASE_GALLERY.html` |
| Asset manifest | ✅ Ready | Generated summary | `docs/demo_assets/generated/demo_asset_manifest.json` |

### 8.2 Baseline Terminal Summary

![Baseline terminal summary](demo_assets/generated/baseline_terminal_summary.png)

This asset is the presentation-friendly equivalent of the real 6/6 replay summary. It is suitable for opening the Demo with a clear “the mixed-flow baseline is already green” statement.

This asset intentionally remains tied to the **baseline** report, even after regenerating the stage-visibility figures from a separate demo-grade replay.

### 8.3 checkMesh Quality Summary

![checkMesh quality summary](demo_assets/generated/checkmesh_quality_summary.png)

This asset condenses the mesh-quality argument into one slide-friendly panel:

- cell count
- patch count
- max aspect ratio
- max non-orthogonality
- `Mesh OK`

Current source: `demo_grade_v1` replay. The purpose is to show that the display-oriented mesh uplift is still runnable, not to claim mesh convergence.

### 8.4 Residual Convergence Evidence

![Residual convergence](demo_assets/generated/residual_convergence.png)

The plot uses one representative internal-flow case (`straight_pipe`) and one representative external-flow case (`simple_bluff_body`) to show that the runtime harness is not only generating files, but also reaching a solver history that can be explained and displayed.

Current source: `demo_grade_v1` replay for clearer stage evidence.

### 8.5 Velocity Slice Evidence

![Velocity slice evidence](demo_assets/generated/velocity_slice.png)

This asset shows speed-magnitude slices from final OpenFOAM fields:

- left: `straight_pipe` internal-flow mid-plane
- right: `simple_bluff_body` external-flow wake pattern

For proposal/demo usage, this is the most visually intuitive proof that the pipeline is producing field solutions rather than only text logs.

### 8.6 Corrected Internal-Flow Structure Panel

![Internal-flow feature focus](demo_assets/generated/internal_flow_feature_panel.png)

This panel is built from the real `backward_facing_step` final field and now answers the live-demo question that the old strip-style plot answered poorly:

> Can the audience immediately see the step, the post-step low-speed pocket, and the downstream redevelopment?

It is a **clearer rendering of the same MVP evidence**, not a claim that fidelity suddenly increased.

For stage readability, the view uses **display-focused vertical exaggeration** so the step, low-speed pocket, and downstream redevelopment are legible on a large screen.

Current source: `demo_grade_v1` replay.

### 8.7 Mesh Structure Evidence Panel

![Mesh structure evidence](demo_assets/generated/mesh_structure_panel.png)

This panel complements `checkMesh` by showing what the structured mesh actually looks like:

- whole-domain mesh layout
- zoomed step-region mesh
- solid step geometry versus fluid cells

Use it to answer:

> “Mesh OK” is nice, but what does the mesh really look like?

Important honesty boundary:

- This is mesh-structure evidence for the MVP proxy case
- It is **not** a mesh-convergence or high-fidelity claim
- Current source: `demo_grade_v1` replay

### 8.8 Enhanced External-Flow Wake Panel

![External-flow wake focus](demo_assets/generated/external_flow_wake_panel.png)

This panel turns the bluff-body wake into a stage-friendly image by making the wake deficit, front-face low-speed zone, and outer-domain free stream legible on screen.

Use it when you need to make the external-flow branch feel physically real without overselling it as a high-fidelity aerodynamic validation.

Current source: `demo_grade_v1` replay.

### 8.9 Delivery Decision Board

![Delivery decision board](demo_assets/generated/delivery_decision_panel.png)

This is the key “why we can stop here” asset.

It makes one point explicit:

> We do not deliver because the solver happened to stop.  
> We deliver because mesh, numerics, physics, and the current demo objective together allow delivery at this stop point.

Important honesty boundary:

- The `objective` row here refers to the **current MVP demo-delivery objective**, not an engineering KPI sign-off and not certification-grade acceptance.

### 8.9B BFS Stage Validation Board

![BFS benchmark validation board](demo_assets/generated/bfs_validation_board.png)

This board upgrades the `backward_facing_step` story from “we have a field image” to “we can already speak in benchmark language without over-claiming.”

Role split that must stay explicit:

- **Demo Case**: `backward_facing_step`
- **Benchmark Case**: `backward_facing_step_benchmark`

What it does:

- shows the real current case definition and `Re_h`
- extracts current mass balance from final `phi`
- extracts a near-wall reattachment proxy and representative velocity profiles from the real final field
- separates `real current metrics` from a screened low-Re laminar reference table
- ends with explicit labels: `定性一致`, `MVP 级可接受`, `非高保真签署`

Important honesty boundary:

- This is **benchmark-based validation framing**, not a closed-form true-solution comparison.
- The current case is a low-Re, laminar, demo-grade structured proxy.
- The stage-demo board is still benchmark-framed, not a paper-grade numeric closure.
- The benchmark-only numeric layer now lives on the separate `backward_facing_step_benchmark` case, not on the interactive demo case.

### 8.9C Paper-Aligned BFS Benchmark Case Anchor

This is the new validation anchor kept separate from the live-demo BFS case.

- Case identity: `backward_facing_step_benchmark`
- Reference target: Armaly et al. 1983 low-Re laminar BFS, `Re_h = 100`
- Status: real runtime path completed end-to-end

Ready artifacts:

- `docs/demo_assets/generated/bfs_benchmark_case_summary.json`
- `docs/demo_assets/generated/bfs_benchmark_comparison_input.json`
- `docs/demo_assets/generated/bfs_armaly_re100_reference.json`
- `docs/demo_assets/generated/bfs_armaly_re100_comparison.json`
- `docs/demo_assets/generated/bfs_benchmark_validation_board.png`

What is already aligned:

- laminar regime
- target `Re_h = 100`
- upstream height `5.2 mm`
- downstream height `10.1 mm`
- step height `4.9 mm`
- expansion ratio `1.94`
- upstream development length `0.20 m`
- planar `empty frontAndBack` proxy

What remains partial:

- downstream length is chosen to support benchmark-oriented extraction, not claimed as exact paper outlet extent
- current benchmark layer now has a real Armaly Re=100 `x_r/h` reference and a real Figure 15 station list, but full literature profile-curve overlays remain `digitization_pending`
- this is a validation anchor, not a declaration of full paper-grade reproduction

### 8.9D Armaly 1983 Re=100 Numeric Comparison Layer

This is the new benchmark-only closure layer added on top of `backward_facing_step_benchmark`.

What is now real:

- `Figure 14` measured `x_r/h` at `Re=100`, digitized from the Armaly 1983 primary paper with conservative uncertainty
- `Figure 15` station list `x/S`, transcribed and verified directly from the primary paper
- current benchmark-case profile extraction at the Armaly station list

What is still partial:

- the current `x_r/h` is still a near-wall proxy, not a formal wall-shear-zero extraction
- the paper's full `U(y)` curves are not yet digitized into numeric overlays
- this is `partial_numeric_closure`, not `formal_validation_complete`

Important role boundary:

- **Demo Case**: `backward_facing_step`
- **Benchmark Case**: `backward_facing_step_benchmark`

The benchmark-only numeric layer should strengthen validation credibility without changing the live-demo main case or implying that the stage case is already a paper-grade reproduction.

### 8.10 6-Case Monitoring Wall

- Live page: [`CFD_PROJECT_DEMO_MONITOR.html`](CFD_PROJECT_DEMO_MONITOR.html)
- Data payload: `docs/demo_assets/generated/monitor_wall_data.json`

The monitor wall is meant for the main stage during live demo:

- 6 fixtures on one screen
- flow regime per case
- bundle → case generation → blockMesh → checkMesh → simpleFoam → QA → done
- residual sparkline per case
- mesh / numerics / physics / delivery verdict chips

Truth-in-demo note:

- It is a **synchronized multi-case monitoring wall**
- It is **not** a claim that the current baseline is doing true HPC parallel solving
- It currently visualizes the `demo_grade_v1` replay for stronger on-stage readability

### 8.11 Supporting-Case Gallery

- Live page: [`CFD_PROJECT_CASE_GALLERY.html`](CFD_PROJECT_CASE_GALLERY.html)
- Data payload: `docs/demo_assets/generated/case_gallery_data.json`

This page makes the demo structure explicit:

- **Primary Cases**
  - `backward_facing_step`
  - `simple_bluff_body`
- **Supporting Cases**
  - `straight_pipe`
  - `elbow_duct`
  - `nozzle`
  - `simple_airfoil_extrusion`

The four supporting cases are not filler. Each one answers a different physical question:

- `straight_pipe`: stable internal-flow baseline
- `elbow_duct`: turning-flow redistribution
- `nozzle`: contraction-driven acceleration
- `simple_airfoil_extrusion`: more aviation-adjacent external-flow support

### 8.12 Bundle Contract Flow

```mermaid
flowchart LR
    A["Canonical fixture<br/>(simple geometry)"] --> B["aircraft-cad-report<br/>export_simple_geometry_bundle.py"]
    B --> C["geometry_semantics.json"]
    B --> D["repair_plan.json"]
    B --> E["mesh_strategy.json"]
    B --> F["bc_strategy.json"]
    B --> G["initial_field_priors.json"]

    C --> H["cfd-ai-workbench<br/>GeometryIntakeService"]
    D --> H
    E --> I["CasePlannerService"]
    F --> I
    G --> I

    H --> J["geometry_intake_report.json"]
    I --> K["Case generation / OpenFOAM case"]
```

### 8.13 QA Gate State Machine

```mermaid
stateDiagram-v2
    [*] --> GENERATED
    GENERATED --> PREFLIGHT_PASSED: preflight ok
    GENERATED --> NEEDS_REVIEW: preflight blocking failure

    PREFLIGHT_PASSED --> MESH_PASSED: mesh validation ok
    PREFLIGHT_PASSED --> NEEDS_REVIEW: mesh validation blocking failure

    MESH_PASSED --> NUMERICS_PASSED: numerics can proceed
    MESH_PASSED --> NEEDS_REVIEW: numerics cannot proceed

    NUMERICS_PASSED --> PHYSICS_PASSED: physics can proceed
    NUMERICS_PASSED --> NEEDS_REVIEW: physics cannot proceed

    PHYSICS_PASSED --> REVIEWED: objective/QA pass
    PHYSICS_PASSED --> NEEDS_REVIEW: objective/QA review required

    NEEDS_REVIEW --> INTERVENTION_CHAIN: advisory-only
    INTERVENTION_CHAIN --> OPERATOR_APPROVAL
    OPERATOR_APPROVAL --> WORKFLOW_API
```

### 8.12 Operator Identity Seam

```mermaid
flowchart LR
    A["Gateway / session context"] --> B["Configured identity provider"]
    B --> C["API middleware"]
    C --> D["request.state.trusted_operator_identity"]

    D --> E["POST /cases/{id}/operator-approval"]
    D --> F["GET /cases/{id}/intervention-workflow"]

    E --> G["operator_approval_decision artifact"]
    F --> H["workflow provenance summary"]

    I["Fallback headers / manual operator_identity / acknowledged_by"] --> E
    I --> F
```

### 8.13 Generation Command

```bash
python scripts/generate_demo_visual_assets.py \
  --report-path workspace/simple_geometry_regression/<run_label>/simple_geometry_regression_report.json \
  --output-dir docs/demo_assets/generated
```

If no report is passed, the script now auto-selects the latest successful **6-fixture** replay. If you pass a demo-grade report explicitly, the script keeps the baseline terminal summary tied to the latest baseline report while regenerating the physics evidence and wall/gallery assets from the supplied demo-grade replay.

Typical command for the current stage package:

```bash
uv run --no-project --with pydantic --with pydantic-settings --with pillow --with numpy \
  python scripts/generate_demo_visual_assets.py \
  --report-path workspace/simple_geometry_regression/demo_mesh/20260330_demo_grade_v1_full_rerun2/simple_geometry_regression_report.json
```

This also regenerates:

- `docs/CFD_PROJECT_DEMO_MONITOR.html`
- `internal_flow_feature_panel.png`
- `external_flow_wake_panel.png`
- `delivery_decision_panel.png`
- `bfs_validation_metrics.json`
- `bfs_validation_board.png`
- `monitor_wall_data.json`
- `delivery_decision_data.json`

### 8.14 Manual Capture Status

| Asset | Current status | Path |
|-------|----------------|------|
| Real terminal screenshot | ✅ Ready | `docs/demo_assets/manual/terminal_baseline_real.png` |
| High-resolution ParaView render | ✅ Ready | `docs/demo_assets/manual/paraview_bluff_body_wake.png` |
| checkMesh terminal screenshot | ✅ Ready | `docs/demo_assets/manual/checkmesh_terminal.png` |
| File tree / case directory screenshot | ✅ Optional backup | `docs/demo_assets/manual/case_tree_terminal_real.png` |

### 8.15 Presentation Package Mapping

| Presentation Page | Primary Asset / Source |
|-------------------|------------------------|
| Page 1-2: Problem framing | `CFD_PROJECT_DEMO_REPORT.md` |
| Page 3: Three-layer route | Section 3 diagram in this document |
| Page 4: Baseline results | `demo_assets/generated/baseline_terminal_summary.png` |
| Page 4B: Monitor wall | `CFD_PROJECT_DEMO_MONITOR.html` |
| Page 5: Physics evidence | `demo_assets/generated/checkmesh_quality_summary.png`, `residual_convergence.png`, `internal_flow_feature_panel.png`, `external_flow_wake_panel.png` from `demo_grade_v1` replay |
| Page 5B: Delivery decision | `demo_assets/generated/delivery_decision_panel.png` |
| Page 5C: Benchmark validation | `demo_assets/generated/bfs_validation_board.png` + `docs/demo_assets/generated/bfs_benchmark_case_summary.json` |
| Page 6: Bundle contract | Mermaid bundle-flow diagram in this document |
| Page 7: Governance / advisory boundary | Intervention chain + operator identity seam diagrams in this document |
| Page 8-10: Boundaries, roadmap, recommendation | `CFD_PROJECT_DEMO_SLIDES.md` + `CFD_PROJECT_DEMO_REPORT.md` |

**Presentation draft file:**

- `CFD_PROJECT_DEMO_SLIDES.md`

---

## 9. Technical Boundaries — What This Is NOT

| Boundary | Explanation |
|----------|-------------|
| Not high-fidelity CFD | Baseline uses structured blockMesh proxies and steady-state solvers for deterministic MVP execution |
| Not a commercial CFD replacement | Mesh quality and turbulence modeling are MVP-level, not production aerospace grade |
| Not an autonomous system | Every non-green QA gate requires human operator review and explicit approval |
| Not authZ / authN | Operator identity is for audit provenance; the API trusts upstream gateway headers |
| Not a geometry intelligence SDK showcase | The SDK lives in `aircraft-cad-report`; this repo is the runtime consumer |
| Not production-ready for aircraft CAD | Simple-geometry MVP is the entry point; complex aircraft CAD requires additional validation |

---

## 10. Key Evidence Paths

### Canonical bundle (upstream → downstream contract)

```
aircraft-cad-report/scripts/export_simple_geometry_bundle.py
  └── straight_pipe_fixture.json  (canonical input)
  └── 5-artifact bundle:
      geometry_semantics.json
      repair_plan.json
      mesh_strategy.json
      bc_strategy.json
      initial_field_priors.json
```

### Runtime case generation and QA artifacts

```
workspace/projects/project_007001/case_007001/
  └── artifacts/
      ├── geometry_intake/     geometry_intake_report.json
      ├── case_generation/     case_generation_report.json  +  openfoam_case/
      ├── preflight/          preflight_report.json
      ├── mesh_validation/    mesh_validation_report.json
      ├── numerics_validation/ numerics_validation_report.json
      ├── physics_validation/  physics_validation_report.json
      └── demo/               straight_pipe_mvp_report.json
```

### Regression lane

```
workspace/simple_geometry_regression/
  └── <run_label>/
      ├── simple_geometry_regression_report.json   ← 6/6 green
      ├── baseline_info.json                    ← version 1.0, all_passed=true
      ├── straight_pipe/   bundle/ + *.db
      ├── elbow_duct/     bundle/ + *.db
      ├── nozzle/        bundle/ + *.db
      ├── backward_facing_step/  bundle/ + *.db
      ├── simple_bluff_body/     bundle/ + *.db
      └── simple_airfoil_extrusion/  bundle/ + *.db
```

---

## 11. 汇报展示定稿 — 三文档角色分工

| 文档 | 角色 |
|------|------|
| `CFD_PROJECT_DEMO_SLIDES.md` | **讲稿** — 10页中文讲稿，含每页要点、结论句、汇报话术 |
| `CFD_PROJECT_DEMO_ASSETS.md` | **资产层** — 图表、Mermaid、证据路径、自动素材清单（本文档） |
| `CFD_PROJECT_DEMO_REPORT.md` | **完整报告** — 问题定义、技术路线、边界、规划 |
| **`CFD_PROJECT_PRESENTATION_FINALIZATION.md`** | **定稿清单** — 最终排版指导、必须人工截图清单、上会前检查清单（Round 11新增） |

> 汇报展示的完整工作流：从 `CFD_PROJECT_PRESENTATION_FINALIZATION.md` 开始 → 参考 `CFD_PROJECT_DEMO_SLIDES.md` 讲稿 → 用 `CFD_PROJECT_DEMO_ASSETS.md` 找素材 → 最终确认 `CFD_PROJECT_DEMO_REPORT.md` 的技术细节
