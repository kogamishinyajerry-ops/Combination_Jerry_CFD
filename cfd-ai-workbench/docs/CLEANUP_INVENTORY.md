# Project Asset Cleanup Inventory
> Generated: 2026-03-30 | Purpose: Support project closeout / handback

---

## Project A: cfd-ai-workbench

### 1. Core Docs (`docs/`)

**Architecture / Technical (KEEP)**
| File | Note |
|------|------|
| `docs/architecture.md` | System architecture |
| `docs/workflow.md` | Workflow |
| `docs/error_taxonomy.md` | Error classification |
| `docs/runtime_validation.md` | Runtime validation |
| `docs/GEOMETRY_BUNDLE_CONTRACT.md` | Bundle contract spec |
| `docs/SIMPLE_GEOMETRY_MVP_PLAN.md` | MVP plan |
| `docs/ARCHITECTURE_DIRECTION_V2.md` | Arch direction |
| `docs/CFD_HARNESS_PRD.md` | Harness PRD |
| `docs/CFD_HARNESS_STATE_MACHINE_DIFF.md` | State machine diff |
| `docs/CFD_HARNESS_IMPLEMENTATION_BACKLOG.md` | Backlog |
| `docs/compatibility_report.json` | Compatibility data |

**Phase Reports (KEEP)**
| File | Note |
|------|------|
| `docs/step3_action_selection_logic.md` | |
| `docs/step3_implementation_summary.md` | |
| `docs/step3_final_summary.md` | |
| `docs/step3_limitations_and_todo.md` | |
| `docs/step5_implementation_summary.md` | |
| `docs/STEP6_AUXILIARY_IMPLEMENTATION.md` | |
| `docs/step6_implementation_summary.md` | |
| `docs/STEP6_STRICT_REVIEW.md` | |
| `docs/P2_M1_GOVERNANCE_CONSISTENCY.md` | |
| `docs/P2_M2_GOVERNANCE_CONistency.md` | **typo in filename** |
| `docs/P2_M2_RUNTIME_RELIABILITY.md` | |
| `docs/P2_M2B_FIXTURES_VALIDATION.md` | |
| `docs/PHASE_F_REPORT.md` | |

**Demo / Runbook (KEEP)**
| File | Note |
|------|------|
| `docs/CFD_PROJECT_DEMO_ASSETS.md` | Asset manifest |
| `docs/CFD_PROJECT_DEMO_SLIDES.md` | Presentation script |
| `docs/CFD_PROJECT_DEMO_REPORT.md` | Demo report |
| `docs/CFD_PROJECT_DEMO_ENHANCEMENT_PLAN.md` | Enhancement plan |
| `docs/CFD_PROJECT_LIVE_DEMO_RUNBOOK.md` | Live demo steps |
| `docs/CFD_PROJECT_PRESENTATION_FINALIZATION.md` | |
| `docs/CFD_PROJECT_QA_PREP.md` | QA prep |
| `docs/CFD_PROJECT_CASE_GALLERY.md` | Case gallery |
| `docs/CFD_PAPER_REPRODUCTION_CANDIDATES.md` | |
| `docs/CAD_MODULE_SUMMARY.md` | |
| `docs/CAD_SIM_DEPTH.md` | |
| `docs/AIRCRAFT_COMPONENT_RECOGNITION.md` | |

**handoff/ (KEEP)**
| File | Note |
|------|------|
| `docs/handoff/STEP1-8_STATUS.md` | |
| `docs/handoff/NEXT_PHASE_RECOMMENDATIONS.md` | |
| `docs/handoff/KNOWN_LIMITATIONS.md` | |

**examples/ (KEEP)**
| File | Note |
|------|------|
| `docs/examples/api_examples.md` | API usage |
| `docs/examples/domain_report_example.json` | Fixture |
| `docs/examples/healing_report_example.json` | Fixture |

**Interactive HTML — hand-crafted (KEEP, not generated)**
| File | Note |
|------|------|
| `docs/CFD_INTERACTIVE_DEMO_MVP.html` | Hand-authored HTML |
| `docs/CFD_PROJECT_DEMO_20MIN.html` | Hand-authored HTML |
| `docs/CFD_PROJECT_DEMO_MONITOR.html` | Hand-authored HTML |
| `docs/CFD_PROJECT_CASE_GALLERY.html` | Hand-authored HTML |

---

### 2. Demo Assets

**`docs/demo_assets/generated/` — 28 files, ALL GENERATED**
- `baseline_terminal_summary.png/txt`
- `bfs_benchmark_*.png/json` (7 files)
- `bfs_validation_*.png/json` (3 files)
- `case_gallery_data.json`
- `checkmesh_quality_summary.png/txt`
- `delivery_decision_panel.png/data.json`
- `demo_asset_manifest.json`
- `external_flow_wake_panel.png`
- `internal_flow_feature_panel.png`
- `mesh_structure_panel.png`
- `monitor_wall_data.json`
- `residual_convergence.png`
- `supporting_case_*.png` (4 files)
- `velocity_slice.png`
> **Action**: Add `docs/demo_assets/GENERATED_ASSETS_MANIFEST.md` — list these as generated. Do NOT edit manually.

**`docs/demo_assets/manual/`** — EMPTY DIRECTORY
> **Action**: ARCHIVE / DELETE — creates false expectation that manual assets belong here.

---

### 3. Benchmark / Validation Assets

**Test Fixtures (KEEP)**
| Path | Note |
|------|------|
| `tests/fixtures/fixture_manifest.json` | Fixture registry |
| `tests/fixtures/cad/minimal_external_flow.py` | CAD fixture |
| `tests/fixtures/domains/*.json` | 8 domain seed files |
| `tests/fixtures/openfoam_cases/` | 5 canonical cases (multiple revisions) |
| `tests/fixtures/reports/*.json` | 8 report templates |

**Regression Lane (KEEP — the source fixtures, not the outputs)**
| Path | Note |
|------|------|
| `tests/simple_geometry/` | Regression test source |

**Adversarial Test Reports (KEEP — generated test evidence, 5 rounds)**
| Path | Note |
|------|------|
| `tests/cad/adversarial/reports/{demo,final_demo,readable_demo,real_cad_demo,visual_demo,desktop_demo,pdf_demo}/` | JSON+PDF from test runs |

---

### 4. Workspace — ALL GENERATED (gitignored, do not manual-maintain)

**`workspace/*.db`**
- `cfd_ai_workbench.db` (current)
- `simple_bluff_body_mvp_demo.db` + 4 timestamped
- `simple_geometry_mvp_*.db` (3 files)
- `elbow_duct_mvp_*.db` (3 files)
- `nozzle_mvp_*.db`
- `simple_airfoil_extrusion_mvp_*.db`
- `backward_facing_step_mvp_*.db`

**`workspace/artifacts/`** — run outputs (JSON/PNG)

**`workspace/projects/project_007001–007106/`** — per-run project dirs

**`workspace/simple_geometry_regression/case_*/`**
- 6 regression case dirs + 21 early test cases
- `baseline/` — 27 PNG/JSON (reference evidence)
- `demo_mesh/` — 11 PNGs + 2 .mov (363 MB)
- `latest/` symlink

**`workspace/simple_geometry_benchmarks/20260330_bfs_paper_aligned_benchmark/`**
- Full benchmark bundle (bundle/, benchmark_assets/, .db)

**`workspace/interactive_demo/backward_facing_step/`** — interactive demo

**`workspace/logs/*.log`** — 2 runtime logs

> **Action**: Confirm all workspace/ content is gitignored. Add to `.gitignore` if not already.

---

### 5. STL Output — Mixed

| File | Action |
|------|--------|
| `stl_output/before_defect.stl` | KEEP — defect reference fixture |
| `stl_output/after_fixed.stl` | KEEP — repair reference fixture |
| `stl_output/stl_validation_report.txt` | GENERATED — auto-produced |
| `stl_output/verify_stl_detailed.py` | KEEP — verification script |

---

### 6. Areas Prone to Role Confusion

| # | Area | Risk |
|---|------|------|
| 1 | `docs/demo_assets/generated/` — 28 files look curated, are auto-generated | Misleading for future devs |
| 2 | `docs/demo_assets/manual/` — empty dir | Creates false expectation |
| 3 | `test geometries/TASK-*.step` (12 files) | Look like source, are automated task outputs |
| 4 | `test geometries/narrow_body_clean_*.step` / `with_defects_*.step` | Generated by script, co-locate with hand-authored |
| 5 | HTML files in `docs/` | Hand-crafted HTMLs easily mistaken for generated |
| 6 | Multiple timestamped `.db` files in `workspace/` | No "current" designation |
| 7 | `.tmp/` — session recordings from live demos | Dated, ephemeral |

---

### 7. Archive / Delete Candidates

| Path | Reason |
|------|--------|
| `docs/demo_assets/manual/` | Empty, misleading |
| `.tmp/` | Dated session artifacts |
| `__pycache__/` / `.pytest_cache/` / `.venv/` | Runtime artifacts (already archived) |
| `ov.conf` | Absolute symlink to external path — fragile |

---

<br>

---

## Project B: aircraft-cad-report

> **Note**: No `docs/` directory exists. Root-level docs + `fixes/*.md` serve as documentation.

### 1. Root-Level Docs (KEEP)

| File | Note |
|------|------|
| `CLAUDE.md` | Project overview |
| `AGENTS.md` | Multi-agent system |
| `PROJECT_LAUNCH.md` | Leadership-facing initiation doc |
| `AUTOCFD_INTEGRATION_HANDOFF.md` | SDK handoff (large) |
| `SESSION_SUMMARY.md` | Stale session notes → **ARCHIVE** |

**Root-Level Large HTML (KEEP)**
| File | Note |
|------|------|
| `PROJECT_LAUNCH_PRESENTATION.html` | 74 KB presentation deck → move to `docs/` when created |

---

### 2. `fixes/` — Docs + Generated Outputs

**Documentation (KEEP)**
| File |
|------|
| `fixes/GEOMETRY_ANALYSIS_README.md` |
| `fixes/IMPLEMENTATION_SUMMARY.md` |
| `fixes/ROBUSTNESS_IMPLEMENTATION.md` |
| `fixes/TPMS_FIX_SUMMARY.md` |

**Generated HTML (GENERATED — all auto-produced)**
| File |
|------|
| `fixes/progress_monitor.html` |
| `fixes/VISUAL_REPORT.html` |
| `fixes/FIXES_COMPLETE.html` |
| `fixes/progress_tracker.json` |

**Tool Scripts (KEEP)**
| File | Note |
|------|------|
| `fixes/geometry_analysis.py` | 82 KB |
| `fixes/robustness_bounds.py` | 70 KB |
| `fixes/topology_fix.py` | 61 KB |
| `fixes/tpms_fix.py` | 46 KB |
| `fixes/numerical_precision.py` | |
| `fixes/deep_test_suite.py` | test/benchmark |
| `fixes/test_robustness.py` | test/benchmark |
| `fixes/demo.py` | demo script |

**Redundant (ARCHIVE)**
| File | Note |
|------|------|
| `fixes/requirements.txt` | Redundant with root `requirements.txt` |

---

### 3. `output/` — ALL GENERATED (gitignored, 3 sub-dirs)

**`output/reports/` — 23 HTML files (GENERATED)**
Round2–4 reports + per-model combined reports (apache, f22, f35, fa-18f, sh-60b, su57, su-57, turbine, turbofan_v2, turbofan_jet, turbofan_deep_*)

**`output/viewer_demos/` — 14 HTML files (GENERATED)**
assembly_preview/v2/report/steps/raw/step2, cad_3d_viewer, extract_geo/glb_geometry, f22, pipe, tube_standalone

**`output/debug/` — JSON + HTML series (GENERATED)**
glb_components*.json (27MB, 8.5MB, 5.3MB), assembly_preview_data.json (11MB), tube_*/blade_ series

**`output/super_mesh_split/` — 2 files (GENERATED)**
turbofan_super_mesh_split.html + .json (149KB)

---

### 4. `training_results*/` — ALL GENERATED

Three successive rounds — all are run outputs, not source:
| Dir | Content |
|-----|---------|
| `training_results/` | phase1–3 results + per-model results |
| `training_results_v2/` | *_semantic_results.json |
| `training_results_v3/` | *_consistency_results.json + *_honest_training.json |

---

### 5. `semantic_teaching_docs_v2/` — GENERATED (derived, but git-tracked)

9 JSON files — derived from training consistency results:
- `ah-64_apache_consistency_results_teaching_doc_v2.json`
- `f-22_raptor_consistency_results_teaching_doc_v2.json`
- `f-35_lightning_ii_consistency_results_teaching_doc_v2.json`
- `f_a-18f_super_hornet_consistency_results_teaching_doc_v2.json`
- `sh-60b_seahawk_helicopter_consistency_results_teaching_doc_v2.json`
- `su-57_felon_consistency_results_teaching_doc_v2.json`
- `turbine_turbofan_engine_consistency_results_teaching_doc_v2.json`
- `turbofan_engine_v2_consistency_results_teaching_doc_v2.json`
- `turbofan_jet_engine_consistency_results_teaching_doc_v2.json`

> **Inconsistency**: `output/` (also derived) is gitignored; `semantic_teaching_docs_v2/` is tracked. Decide: mark as GENERATED and gitignore, or keep if considered valuable intermediate artifacts.

---

### 6. Benchmark / Validation Assets

| Path | Action | Note |
|------|--------|------|
| `agents/integration_test.py` | KEEP | Integration test |
| `agents/real_geometry_integration.py` | KEEP | Real geometry tests |
| `agents/test_adversarial_training.py` | KEEP | Adversarial tests |
| `scripts/test_agent_integration.py` | KEEP | Agent integration tests |
| `tests/` — bundle exporter tests + fixtures | KEEP | Test fixtures |

---

### 7. Areas Prone to Role Confusion

| # | Area | Risk |
|---|------|------|
| 1 | `semantic_teaching_docs_v2/` (tracked) vs `output/` (gitignored) | Inconsistent handling of derived artifacts |
| 2 | `training_results/` vs `training_results_v2/` vs `training_results_v3/` | 3 successive rounds; naming collision with `semantic_teaching_docs_v2/` |
| 3 | `semantic_teaching_docs/` only exists in `.claude/worktrees/amazing-blackburn/`, not in root | Worktree content diverged |
| 4 | `generated_drawings/` only in worktree, not root | Orphaned generated content |
| 5 | `analysis/` empty in root; has content in worktree | Root is stale relative to worktree |
| 6 | `ov.conf` | Absolute symlink to external path — fragile |
| 7 | Empty subdirs: `agents/critic/`, `agents/drawing/`, `agents/validator/`, `analysis/`, `reporting/viewers/`, `data/cad_samples/nasa/`, `data/cad_samples/nih/`, `data/cad_samples/smithsonian/`, `data/cad_samples/synthetic/`, `data/cad_samples/thingiverse/` | Dead weight |
| 8 | `su57_combined_report.html` vs `su-57_combined_report.html` | Duplicate naming (v1 vs v2) |

---

### 8. Archive / Delete Candidates

| Path | Reason |
|------|--------|
| `SESSION_SUMMARY.md` | Stale session notes |
| `fixes/requirements.txt` | Redundant |
| `ov.conf` | Absolute external symlink |
| Empty subdirs under `agents/` | Dead packages |
| `analysis/` (empty in root) | Dead directory |
| `data/cad_samples/nasa/` | Empty |
| `data/cad_samples/nih/` | Empty |
| `data/cad_samples/smithsonian/` | Empty |
| `data/cad_samples/synthetic/` | Empty |
| `data/cad_samples/thingiverse/` | Empty |
| `reporting/viewers/` | Empty |

---

### 9. Root Source Scripts — All KEEP

All root-level `train_*.py`, `generate_*.py`, `adversarial_training.py`, `cad_semantic_analyzer.py`, `start_server.py`, `requirements.txt`, `CLAUDE.md`, `AGENTS.md`, `PROJECT_LAUNCH.md`, `AUTOCFD_INTEGRATION_HANDOFF.md` are active source.

---

<br>

## Cross-Project Flags

| Flag | Project | Description |
|------|---------|-------------|
| `ov.conf` symlink | Both | Absolute path to `~/.openviking/ov.conf` — fragile if repo moves |
| Gitignored outputs tracked | aircraft-cad-report | `semantic_teaching_docs_v2/` is derived but git-tracked; `output/` is gitignored — inconsistent |
| Multiple regression lanes | cfd-ai-workbench | `tests/simple_geometry/` fixtures vs `workspace/simple_geometry_regression/` outputs — separate the concept |
| Worktree divergence | aircraft-cad-report | `.claude/worktrees/amazing-blackburn/` has content NOT in root (`semantic_teaching_docs/`, `analysis/` with content, `generated_drawings/`) |
