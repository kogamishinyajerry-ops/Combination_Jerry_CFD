# CFD Harness Agent Handoff

## Long-Horizon Navigation Update

As of 2026-03-30, this handoff document is no longer the only place where long-term project truth should live.

The project now has a dedicated navigation layer:

- [`PROJECT_NORTH_STAR_PRD.md`](./PROJECT_NORTH_STAR_PRD.md)
- [`LONG_HORIZON_NAVIGATION_SYSTEM.md`](./LONG_HORIZON_NAVIGATION_SYSTEM.md)
- [`FROZEN_BLUEPRINT.md`](./FROZEN_BLUEPRINT.md)
- [`PROJECT_STATUS_BOARD.md`](./PROJECT_STATUS_BOARD.md)
- [`DEFINITION_OF_DONE.md`](./DEFINITION_OF_DONE.md)
- [`PERIODIC_AUDIT_SYSTEM.md`](./PERIODIC_AUDIT_SYSTEM.md)
- [`EXTERNAL_MEMORY_SYSTEM.md`](./EXTERNAL_MEMORY_SYSTEM.md)

Use `CFD_HARNESS_AGENT_HANDOFF.md` as historical implementation continuity.
Use the navigation layer above for durable direction, state, completion logic, recurring audit, and externalized project memory.

## Direction Reset

As of 2026-03-29, the primary architecture direction is:

1. Geometry Intelligence SDK
2. Runtime Harness
3. LLM Intervention Layer

This means:

- `aircraft-cad-report` is the upstream geometry intelligence producer
- `cfd-ai-workbench` is the downstream runtime harness consumer
- LLMs are for interpretation, attribution, escalation, and recovery guidance
- LLMs are not allowed to perform direct physics-critical mutations
- DrivAerML-PCTR is a supporting priors asset, not the core product

The governing style remains:

- artifact-driven
- state-machine-governed
- recoverable-by-default

Treat this Direction Reset as the source of truth for long-term prioritization. Historical sections below are still useful implementation context, but older language that frames the project as only a runtime/development harness split, or as an AI full-stack CFD system, is now superseded.

## Current Mainline Priority

The active mainline is no longer "expand features everywhere." It is:

1. preserve and harden the simple-geometry MVP regression baseline
2. keep runtime-harness orchestration artifact-driven and service-owned end to end
3. formalize the LLM Intervention Layer as advisory artifacts, escalation logic, and governed trigger points
4. harden the geometry bundle producer/consumer contract across the two repos
5. integrate priors and data assets only as bounded advisory inputs
6. package the current mixed-flow MVP and governed intervention chain into a project-demo narrative that can be used for proposal, stakeholder, and operator-facing walkthroughs

## Current Phase
Architecture Direction Reset and Mainline Realignment — Active

## Knowledge Loop Status

Case learning is no longer purely write-only.

The first real knowledge consumer now exists on the planning path:

- planning reads existing case-learning entries
- planning emits structured advisory hints on the case plan
- operators can see matched entry ids, success patterns, caveats, applicability boundaries, and evidence summaries
- advisory-only boundaries remain intact

Current scope is intentionally narrow:

- first real consumer = planning
- current proof points = backward-facing-step and simple-airfoil-extrusion families
- no automatic planning mutation
- no QA or intervention consumption in this MVP

## Current Reality Snapshot

- the first real simple-geometry MVP path now exists for `straight pipe`
- the second real simple-geometry MVP path now exists for `elbow duct`
- the third real simple-geometry MVP path now exists for `nozzle`
- the fourth real simple-geometry internal-flow MVP path now exists for `backward facing step`
- the first real simple-geometry external-flow MVP path now exists for `simple bluff body`
- the second real simple-geometry external-flow MVP path now exists for `simple airfoil extrusion`
- all three internal-flow MVP fixtures now pass a real Docker-backed numerics gate on canonical bundle inputs
- the new backward-facing-step internal-flow MVP fixture also passes real Docker-backed numerics and physics QA on canonical bundle inputs
- external-flow MVP paths now run on a runtime-owned outer-domain policy while preserving the same canonical geometry bundle contract
- a cross-repo regression lane now replays six simple-geometry MVP fixtures from upstream export through downstream QA
- the shared MVP regression baseline now spans:
  - `straight_pipe`
  - `elbow_duct`
  - `nozzle`
  - `backward_facing_step`
  - `simple_bluff_body`
  - `simple_airfoil_extrusion`
- the baseline is a **replayable smoke-and-contract target**; it verifies the full producer→consumer→runtime pipeline executes without error but does not constitute high-fidelity physical validation of turbulence, accuracy, or mesh quality
- canonical bundle export -> intake -> planning -> generation -> run -> QA -> report has been executed successfully once on a real Docker-backed OpenFOAM path
- Geometry intake is already formalized and connected to Step 5 planning
- Step 5 generation, preflight, mesh validation, numerics validation, physics validation, and objective validation already use a service-owned governance/persistence pattern
- a first intervention-layer skeleton now exists as advisory artifacts plus a deterministic stub adapter
- governed runner-side intervention triggering now exists for `needs_review` QA outcomes without violating the advisory-only boundary
- a first orchestration-level intervention policy layer now classifies advisory results into escalation vs operator guidance vs monitor-only decisions
- a governed advisory recovery-playbook selector now turns policy decisions into approved manual next-step guidance artifacts without executing recovery
- a governed operator-facing approval layer now records explicit operator acknowledgement decisions after playbook selection without executing recovery
- a formal operator approval API surface now records acknowledgement provenance through the governed service path without enabling execution
- a read-only intervention workflow API now exposes the full advisory chain as a structured query surface even when some artifacts are missing
- case learning now has its first real consumer: the planning path reads the tracked backward-facing-step and simple-airfoil-extrusion learning entries and emits advisory-only planning hints without mutating solver, BC, mesh, or other physics-critical settings
- the first new paper line now has a real Phase 1 runnable case: `lid_driven_cavity_benchmark` can generate a closed cavity case with a moving lid, run `blockMesh -> checkMesh -> simpleFoam`, and reach explicit QA with `physics_can_proceed = true`
- the workflow read model now supports a lightweight visibility boundary, so teams can keep the default full engineering view while serving a redacted provenance view when trusted read context asks for reduced visibility
- a deployment-level workflow read-context shim now allows trusted gateway/session layers to set default or maximum workflow visibility before query-param resolution, so staging/production can downscope reads without changing artifact semantics
- the workflow API now emits a lightweight read-audit breadcrumb, so callers and operators can see how effective visibility was derived without turning the path into a full audit platform
- a first project-demo report draft now exists at `docs/CFD_PROJECT_DEMO_REPORT.md`, reframing the codebase as a stakeholder-ready narrative around problem statement, technical route, six-fixture evidence, and current advisory-only boundaries
- a first demo-visualization asset bundle now exists through `scripts/generate_demo_visual_assets.py` and `docs/CFD_PROJECT_DEMO_ASSETS.md`, including auto-generated baseline terminal, checkMesh, residual, and velocity-slice evidence plus bundle / QA / identity seam diagrams
- a first page-structured presentation draft now exists at `docs/CFD_PROJECT_DEMO_SLIDES.md`, translating the report and asset bundle into a 10-page stakeholder-facing slide narrative suitable for proposal and stage-review meetings
- operator acknowledgement provenance is now structured and additive, with backward-compatible `acknowledged_by` support plus lightweight `user_id` / `display_name` / `source` / `method` identity metadata
- a lightweight trusted request-context adapter now allows operator approval to prefer API-provided identity provenance from headers or request state without requiring a full auth platform
- a unified API request-state identity provider now populates `trusted_operator_identity` before route handling, so operator provenance can come from one app-level gateway seam instead of only route-level header parsing
- the app-level request-state provider is now deployment-configured through `Settings`, so local dev, staging, and future gateways can install one consistent identity shim without changing route logic
- the provider seam now supports both `gateway_headers` and a structured `request_state_json` mode, so trusted operator provenance can come from a gateway/session context envelope instead of only five flat headers
- the advisory intervention chain is now exception-isolated at the runner boundary, so intervention / policy / recovery-selector failures no longer contaminate core QA verdicts or state transitions
- canonical artifact discovery has started to replace hand-threaded paths
- broader governed operator workflow productization is now the next major convergence area

## How To Read This Document

Use the sections below as a historical implementation log. When they conflict with the Direction Reset above, prefer the Direction Reset.

## Lid-Driven Cavity Benchmark Phase 1 Status: Complete

This round implemented the minimum-runnable Phase 1 cavity path described in [`LID_DRIVEN_CAVITY_CASE_BLUEPRINT.md`](./LID_DRIVEN_CAVITY_CASE_BLUEPRINT.md).

### What Was Proven

- runtime now supports `fixture_type = lid_driven_cavity` in the blockMesh writer
- planning now supports a closed cavity specialization without faking inlet/outlet boundaries
- the lid `U` boundary is explicitly emitted as `movingWallVelocity`
- front/back are emitted as `empty`
- a cavity-specific benchmark service now exists:
  - `services/simple_geometry/lid_driven_cavity_benchmark_mvp.py`
- a rerun entrypoint now exists:
  - `scripts/run_lid_driven_cavity_benchmark.py`
- a real Phase 1 run completed on the current OpenFOAM container and reached:
  - `preflight_passed = true`
  - `mesh_validation_passed = true`
  - `numerics_can_proceed = true`
  - `physics_can_proceed = true`

### Honesty Boundary

This is still only Phase 1 minimum runnable.

It does **not** yet include:

- centerline profile extraction
- cavity benchmark comparison packaging
- RANS comparison
- full paper reproduction closure

### Current Artifact Anchor

- real report:
  - `workspace/projects/project_007201/case_007201/artifacts/demo/lid_driven_cavity_benchmark_mvp_report.json`

## Baseline Target

The 6-fixture simple-geometry regression baseline is the project's primary **replayable smoke-and-contract target**. It is the formal dev target for the simple-geometry MVP path.

### What the Baseline IS

The baseline is a **replayable end-to-end contract verification** of the producer → consumer → runtime pipeline:

```
producer (aircraft-cad-report)
  └── export_simple_geometry_bundle.py
      └── geometry_semantics.json, repair_plan.json, mesh_strategy.json,
          bc_strategy.json, initial_field_priors.json
  └── consumer (cfd-ai-workbench)
      └── geometry intake → planning → case generation
          → blockMesh → checkMesh → simpleFoam
          → preflight → mesh validation → numerics → physics
          → demo report
```

**Canonical baseline fixtures (in order):**

| # | Fixture | Flow Regime | Outer Domain Owner |
|---|---------|-------------|-------------------|
| 1 | `straight_pipe` | internal | — |
| 2 | `elbow_duct` | internal | — |
| 3 | `nozzle` | internal | — |
| 4 | `backward_facing_step` | internal | — |
| 5 | `simple_bluff_body` | external | `runtime_harness` |
| 6 | `simple_airfoil_extrusion` | external | `runtime_harness` |

**Formal dev entry point:**
```bash
python scripts/run_simple_geometry_baseline.py
```

This script runs exactly the 6 fixtures above via `SimpleGeometryRegressionLane.run_baseline()`. Exit 0 = all 6 passed; Exit 1 = one or more failed.

**Baseline info artifact:** On a successful 6-fixture replay, `baseline_info.json` is written to the output directory, containing `baseline_version`, `fixture_list`, `passed_fixtures`, `failed_fixtures`, `all_passed`, and per-fixture `flow_regime` / `outer_domain_owner` / `success`.

### What the Baseline IS NOT

The baseline is **NOT**:

- A high-fidelity physics validation — the baseline uses structured blockMesh proxies, steady-state solvers, and MVP-class numerical settings; it does not establish conservation accuracy, turbulence model fidelity, or mesh-convergence
- A blocking CI gate — the baseline is a dev smoke target; it can be run manually or in pre-commit but is not enforced as a mandatory CI checkpoint
- A proof of mesh-quality adequacy for production cases — mesh quality checks pass within the MVP parameterization but do not validate arbitrary geometry quality
- A regression target for solver numerical accuracy — residual convergence targets are set for MVP reproducibility, not physical fidelity

### Validation Layers

| Layer | Mechanism | What It Verifies |
|-------|-----------|-----------------|
| Mocked unit tests | `FakeDockerClient`, `monkeypatch` | Code path integrity, schema contract, fixture registry, CLI argument parsing |
| Real Docker replay | `OpenFOAMDockerClient` against `cfd-openfoam` container | Actual blockMesh/checkMesh/simpleFoam execution, real log parsing, real QA gate evaluation |

All 6 baseline fixtures have been verified through **real Docker replay** at least once. Mocked tests run on every commit and verify code path integrity.

### Stability Contract

The baseline's stability depends on three independently-versioned contracts:

1. **Fixture list** — `BASELINE_FIXTURES` is the canonical ordered 6-tuple; adding or removing a fixture is a deliberate versioning decision, not a routine change
2. **Bundle schema** — the 5 required bundle files and their JSON structures are the producer↔consumer contract; changing them requires coordinated version bumps on both sides
3. **Numerical settings** — `default_end_time`, `default_max_iterations`, `default_write_interval`, and conservative inlet speed are MVP settings that may be updated as the baseline matures; such updates do NOT require fixture list changes

The baseline is **not** stable with respect to:
- OpenFOAM solver version (different solver builds may produce different residual histories)
- Docker container image tag (the `cfd-openfoam` image content is part of the runtime contract)
- Geometry bundle producer script (`export_simple_geometry_bundle.py`) — changes there can invalidate the bundle contract

### Relationship to Bundle Contract

The baseline runs against bundles produced by `aircraft-cad-report/scripts/export_simple_geometry_bundle.py`. The bundle is the canonical input contract. The baseline does **not** own or version the bundle schema — that is owned by the producer repository.

If the producer changes `geometry_semantics.json` or any other bundle file schema in a backward-incompatible way, the baseline will break at the bundle-export step or at the geometry-intake step. Such breakage is **expected and intentional** — it is the signal that the producer↔consumer contract has changed and both sides must coordinate.

## Backward Facing Step Internal-Flow Regression Baseline Status: Complete

This round delivered the fourth real internal-flow MVP path on `backward_facing_step` and added it to the shared simple-geometry regression baseline.

### What Was Proven

- upstream canonical bundle export now exists for a real `backward_facing_step_fixture.json`
- bundle contents remain aligned with the contract:
  - `geometry_semantics.json`
  - `repair_plan.json`
  - `mesh_strategy.json`
  - `bc_strategy.json`
  - `initial_field_priors.json`
- downstream intake, planning, generation, blockMesh, `simpleFoam`, preflight, mesh validation, numerics validation, and physics validation all completed successfully on a real Docker-backed run
- the backward-facing-step runtime path reuses the same internal-flow producer -> consumer -> runtime seam as `straight_pipe`, `elbow_duct`, and `nozzle`
- the shared simple-geometry regression lane now replays four internal-flow fixtures plus two external-flow fixtures in one unified six-fixture baseline

### Demo Outcome

- real demo report:
  - `workspace/projects/project_007006/case_007006/artifacts/demo/backward_facing_step_mvp_report.json`
- QA outcome:
  - `preflight_passed = true`
  - `mesh_validation_passed = true`
  - `numerics_can_proceed = true`
  - `physics_can_proceed = true`
- the structured proxy uses a 3-block sudden-expansion `blockMesh` layout intended for deterministic MVP execution, not high-fidelity separation research

### Unified Regression Outcome

- real six-fixture regression report:
  - `workspace/simple_geometry_regression/20260330_backward_facing_step_regression_lane/simple_geometry_regression_report.json`
- unified regression outcome:
  - `straight_pipe = green`
  - `elbow_duct = green`
  - `nozzle = green`
  - `backward_facing_step = green`
  - `simple_bluff_body = green`
  - `simple_airfoil_extrusion = green`

## Simple Bluff Body External-Flow Regression Baseline Status: Complete

This round moved `simple bluff body` from a standalone external-flow demo into the unified simple-geometry regression baseline.

### What Was Proven

- upstream canonical bundle export now exists for a real `simple_bluff_body_fixture.json`
- bundle contents remain aligned with the contract:
  - `geometry_semantics.json`
  - `repair_plan.json`
  - `mesh_strategy.json`
  - `bc_strategy.json`
  - `initial_field_priors.json`
- the producer/consumer seam stayed explicit:
- upstream owns the body semantic contract (`structure` / `wall`)
- runtime harness owns the outer box and the runtime-added `inlet` / `outlet` / `symmetry` / `empty` patches
- downstream intake, planning, generation, blockMesh, `simpleFoam`, preflight, mesh validation, numerics validation, and physics validation all completed successfully on a real Docker-backed run
- the external-flow path is now part of the same replayable regression lane as the three internal-flow fixtures, and that shared baseline now extends to a second external-flow fixture without changing the bundle contract

### Runtime-Owned External Domain Handling

- `patch_map.json` is synthesized downstream for the external-flow MVP path
- runtime adds:
  - `inlet`
  - `outlet`
  - `symmetryTop`
  - `symmetryBottom`
  - `frontAndBack`
- upstream bundle still supplies the body-wall boundary intent through `bc_strategy`
- planning now augments runtime-owned external-domain boundaries without changing the canonical bundle schema

### Demo Outcome

- real demo report:
  - `workspace/projects/project_007004/case_007004/artifacts/demo/simple_bluff_body_mvp_report.json`
- QA outcome:
  - `preflight_passed = true`
  - `mesh_validation_passed = true`
  - `numerics_can_proceed = true`
  - `physics_can_proceed = true`
- the structured proxy uses a 2D square-cylinder-in-box `blockMesh` layout intended for deterministic MVP execution, not high-fidelity external aerodynamics
- real five-fixture regression report:
  - `workspace/simple_geometry_regression/20260330_external_flow_airfoil_regression_lane/simple_geometry_regression_report.json`
- unified regression outcome:
  - `straight_pipe = green`
  - `elbow_duct = green`
  - `nozzle = green`
  - `simple_bluff_body = green`
  - `simple_airfoil_extrusion = green`

## Simple Airfoil Extrusion External-Flow Regression Baseline Status: Complete

This round delivered the second real simple-geometry external-flow MVP path on `simple airfoil extrusion` and added it to the shared regression baseline.

### What Was Proven

- upstream canonical bundle export now exists for a real `simple_airfoil_extrusion_fixture.json`
- bundle contents remain aligned with the contract:
  - `geometry_semantics.json`
  - `repair_plan.json`
  - `mesh_strategy.json`
  - `bc_strategy.json`
  - `initial_field_priors.json`
- the producer/consumer seam stayed explicit:
  - upstream owns the body semantic contract (`structure` / `wall`)
  - runtime harness owns the outer box and the runtime-added `inlet` / `outlet` / `symmetry` / `empty` patches
- downstream intake, planning, generation, blockMesh, `simpleFoam`, preflight, mesh validation, numerics validation, and physics validation all completed successfully on a real Docker-backed run
- the simple-geometry regression lane now replays three internal-flow fixtures plus two external-flow fixtures in one unified five-fixture baseline

### Runtime-Owned External Domain Handling

- `patch_map.json` is synthesized downstream for the external-flow MVP path
- runtime adds:
  - `inlet`
  - `outlet`
  - `symmetryTop`
  - `symmetryBottom`
  - `frontAndBack`
- upstream bundle still supplies only the body-wall boundary intent through `bc_strategy`
- the airfoil bundle intentionally keeps `patch_names` scoped to `wall` only, so outer-domain patch naming is not authored upstream

### Demo Outcome

- real demo report:
  - `workspace/projects/project_007005/case_007005/artifacts/demo/simple_airfoil_extrusion_mvp_report.json`
- QA outcome:
  - `preflight_passed = true`
  - `mesh_validation_passed = true`
  - `numerics_can_proceed = true`
  - `physics_can_proceed = true`
- the structured proxy uses a 2D thin-plate airfoil-like `blockMesh` layout intended for deterministic MVP execution, not high-fidelity external aerodynamics

## Advisory Exception Isolation Hardening Status: Complete

This round hardened the runner-side advisory boundary so the intervention chain is now truly best-effort and non-blocking.

### What Was Hardened

- `RunnerService._trigger_intervention_for_qa_outcome(...)` now isolates exceptions from:
  - `InterventionService`
  - `InterventionPolicyService`
  - `RecoveryPlaybookSelector`
- numerics / physics / objective QA reports still return exactly as produced by their governed core services
- QA-driven state transitions still happen through the core governed path before any advisory trigger runs
- advisory-layer failures are now treated as advisory-layer failures only:
  - service-owned `failed` governance events still emit where applicable
  - runner logs a warning and preserves the original QA result

### Why This Matters

- the intervention layer is architecture-critical only as an advisory visibility surface, not as a prerequisite for CFD QA correctness
- a broken advisory adapter, policy rule, or playbook selector must never turn a valid governed QA result into an application exception
- this keeps the project aligned with the intended three-layer boundary:
  - runtime harness remains authoritative for CFD execution and QA verdicts
  - intervention remains advisory-only, recoverable, and auditable

### Targeted Validation

- forced `InterventionService` failure no longer breaks `run_numerics_validation(...)`
- forced `InterventionPolicyService` failure no longer breaks `run_physics_validation(...)`
- forced `RecoveryPlaybookSelector` failure no longer breaks `run_objective_validation(...)`
- the three-fixture regression lane remains green after the hardening pass

## Regression Lane Idempotency Hardening: Complete

This round made the simple-geometry regression lane idempotent and repeatable when replaying the same `output_root`.

### What Was Hardened

**Per-fixture SQLite DB reset** (`services/simple_geometry/regression_lane.py`):
- Added `_reset_fixture_db()`: removes `{fixture_name}.db` before each fixture run
- Called from `_run_fixture_service()` before `service.run(db_path=...)`
- This prevents stale DB state (old project/case records with the same IDs) from causing `IntegrityError` on rerun
- Only the lane-owned `db_path` is touched; no external files are deleted

**Idempotency tests** (`tests/simple_geometry/test_regression_lane.py`):
- `test_simple_geometry_regression_lane_happy_path`: full three-fixture lane still green
- `test_rerun_same_output_root_succeeds`: rerunning identical `output_root` twice succeeds (DB reset prevents duplicate-key failure)
- `test_stale_fixture_db_is_replaced_on_rerun`: a corrupted `{fixture_name}.db` is replaced with a fresh DB on next run
- `test_latest_symlink_points_to_newest_run`: `latest` symlink always tracks the most-recently-written run directory

### Files Modified This Round

- `services/simple_geometry/regression_lane.py`
- `tests/simple_geometry/test_regression_lane.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`

### Tests Run

```bash
.venv/bin/python -m pytest tests/simple_geometry/test_regression_lane.py -v
# → 4 passed
```

### Open Risks

- the `latest` symlink mechanism uses `target_is_directory=True` (Python 3.12+); the project declares Python 3.11+ in `pyproject.toml`
- no cleanup of stale OpenFOAM log files (`log.blockMesh`, `log.simpleFoam`, etc.) across reruns — they are overwritten by each run's Docker execute, so idempotency is not broken, but old log content is not purged

## Regression Lane Export Boundary Hardening: Complete

This round hardened the bundle export boundary so that a rerun of the same fixture does not pick up stale JSON files left in the bundle directory by a previous run.

### What Was Hardened

**Bundle directory clean reset** (`services/simple_geometry/regression_lane.py`):
- Added `_reset_bundle_dir()`: removes the entire `bundle/` directory and recreates it before calling the producer export script
- This prevents stale `bundle/` content (extra JSON files from a previous run) from contaminating the current run's input
- The cleanup is scoped to the bundle output directory only — no broader `output_root` cleanup

**Export boundary tests** (`tests/simple_geometry/test_regression_lane.py`):
- `test_simple_geometry_regression_lane_happy_path`: full three-fixture lane still green
- `test_rerun_same_output_root_succeeds`: rerunning identical `output_root` twice succeeds
- `test_stale_fixture_db_is_replaced_on_rerun`: stale per-fixture DB is replaced on next run
- `test_stale_bundle_extra_file_removed_on_rerun`: extra stale files in `bundle/` are removed before each run (NEW)
- `test_latest_symlink_points_to_newest_run`: `latest` symlink always tracks the most-recently-written run directory

### Files Modified This Round

- `services/simple_geometry/regression_lane.py`
- `tests/simple_geometry/test_regression_lane.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`

### Tests Run

```bash
.venv/bin/python -m pytest tests/simple_geometry/test_regression_lane.py -v
# → 5 passed
```

### Open Risks

- no cleanup of stale OpenFOAM log files (see above)
- the `latest` symlink risk remains from Round 1

## Regression Visibility Hardening: Complete

This round enhanced regression reporting so the lane clearly distinguishes internal-flow from external-flow fixtures, exposes outer-domain ownership on external fixtures, and shows per-regime pass/fail counts — without changing any green-path semantics or bundle contract.

### What Was Hardened

**Per-fixture metadata** (`services/simple_geometry/regression_lane.py`):
- `flow_regime` is already set in fixture metadata (`"internal_flow"` or `"external_flow"`) for all fixtures
- `outer_domain_owner` is already set for external fixtures (`"runtime_harness"`) and `None` for internal fixtures

**Per-regime report summary** (`services/simple_geometry/regression_lane.py`):
- Added `_build_flow_regime_summary()`: computes `{internal_flow: {total, passed, failed}, external_flow: {total, passed, failed}}` and stores it in `report.metadata["flow_regime_summary"]`
- Added `EXTERNAL_FLOW_FIXTURES` class constant so the regime detection is centralized, not duplicated

**Console summary grouping** (`services/simple_geometry/regression_lane.py`, `_print_console_summary`):
- Fixtures are now grouped under `[internal_flow]` and `[external_flow]` sub-headers
- Each group shows `{pass}/{total} passed`
- External fixtures show `[runtime_harness]` tag inline
- Internal fixtures show no outer-domain tag
- Overall `Fixtures: N/M passed` line is preserved

**CLI JSON output** (`scripts/run_simple_geometry_regression.py`, `main`):
- `fixture_results[]` in stdout JSON now includes `flow_regime` and `outer_domain_owner` per fixture

**CLI help text** (`scripts/run_simple_geometry_regression.py`):
- Updated `--help` fixture list to include all five fixtures: `straight_pipe, elbow_duct, nozzle, simple_bluff_body, simple_airfoil_extrusion`

### Files Modified This Round

- `services/simple_geometry/regression_lane.py`
- `scripts/run_simple_geometry_regression.py`
- `tests/simple_geometry/test_regression_lane.py`
- `tests/simple_geometry/test_regression_cli.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`

### Tests Added

- `test_external_fixture_flow_regime_metadata`: external fixture has `flow_regime=external_flow` and `outer_domain_owner=runtime_harness`
- `test_internal_fixture_flow_regime_metadata`: internal fixture has `flow_regime=internal_flow` and `outer_domain_owner=None`
- `test_flow_regime_summary_in_report_metadata`: `report.metadata["flow_regime_summary"]` contains correct per-regime counts
- `test_console_summary_shows_flow_regime_grouping`: stderr shows `[internal_flow]` and `[external_flow]` grouping with per-regime pass counts and `[runtime_harness]` tags
- `test_cli_json_output_includes_flow_regime_fields`: CLI stdout JSON includes `flow_regime` and `outer_domain_owner` per fixture

### Tests Run

```bash
.venv/bin/python -m pytest tests/simple_geometry/ -v
# → 42 passed
```

### Open Risks

- no cleanup of stale OpenFOAM log files (inherited from Round 1)

## Baseline Hardening: Complete

This round formalized the 6-fixture mixed-flow baseline as a named, versioned dev/CI target with a dedicated entry point and a machine-readable baseline info artifact.

### What Was Hardened

**`BASELINE_FIXTURES` class constant** (`services/simple_geometry/regression_lane.py`):
- Added `BASELINE_FIXTURES = ("straight_pipe", "elbow_duct", "nozzle", "backward_facing_step", "simple_bluff_body", "simple_airfoil_extrusion")`
- This is the canonical ordered list of fixtures that form the "contract-stable baseline"
- All 6 must pass for the baseline to be considered green

**`run_baseline()` convenience method** (`services/simple_geometry/regression_lane.py`):
- `lane.run_baseline(output_root=...)` is equivalent to `lane.run(fixtures=BASELINE_FIXTURES, output_root=...)`
- Provides a discoverable, intent-clear API for the formal baseline target

**`baseline_info.json` artifact** (`services/simple_geometry/regression_lane.py`, `_write_baseline_info_if_applicable`):
- When the run contains exactly `BASELINE_FIXTURES` in order and all pass, `baseline_info.json` is written to the output root
- Contents: `baseline_version`, `fixture_list`, `total_fixtures`, `passed_fixtures`, `failed_fixtures`, `all_passed`, `baseline_run_started_at`, `baseline_run_finished_at`, `output_root`, `fixtures[]` (each with `fixture_name`, `flow_regime`, `outer_domain_owner`, `success`)
- Subset runs (e.g. only `straight_pipe`) do NOT produce this artifact
- CI can check: `path/to/output/baseline_info.json` exists AND `all_passed == true`

**Dedicated baseline script** (`scripts/run_simple_geometry_baseline.py`):
- New CI/dev entry point for the canonical baseline
- Runs exactly `BASELINE_FIXTURES` via `lane.run_baseline()`
- --help lists all 6 fixtures with internal/external flow labels and outer-domain ownership
- Exit 0 = all 6 passed; Exit 1 = one or more failed
- On success: prints `BASELINE PASSED — N/6 fixtures passed` to stderr
- On failure: prints `BASELINE FAILED — N/6 fixtures passed` + failed fixture names to stderr
- Reports `baseline_info.json` path and regression report path on stderr

### Dev/CI Usage

```bash
# Full baseline replay
python scripts/run_simple_geometry_baseline.py

# With explicit producer repo
python scripts/run_simple_geometry_baseline.py \
    --producer-repo-root ~/Desktop/aircraft-cad-report

# CI check: exit 0 only if all 6 pass
python scripts/run_simple_geometry_baseline.py \
    --output-root /tmp/baseline-run \
    && echo "BASELINE GREEN"

# Python API
from services.simple_geometry import SimpleGeometryRegressionLane
lane = SimpleGeometryRegressionLane(repo_root=Path("."))
report = lane.run_baseline(output_root=Path("/tmp/baseline-run"))
assert report.success  # raises if baseline is not green
```

### Files Modified This Round

- `services/simple_geometry/regression_lane.py`
- `scripts/run_simple_geometry_baseline.py` (NEW)
- `tests/simple_geometry/test_regression_lane.py`
- `tests/simple_geometry/test_regression_cli.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`

### Tests Added

- `test_baseline_fixtures_constant_is_ordered_six_tuple`: `BASELINE_FIXTURES` is the ordered 6-element tuple
- `test_run_baseline_runs_all_six_baseline_fixtures`: `run_baseline()` runs exactly those 6 fixtures
- `test_baseline_info_json_written_on_full_baseline_run`: `baseline_info.json` appears after a full 6-fixture pass
- `test_baseline_info_json_not_written_on_subset_run`: `baseline_info.json` does NOT appear for a subset run
- `test_baseline_script_help_shows_six_fixtures`: baseline script --help lists all 6 fixtures with flow regime labels
- `test_baseline_script_help_documents_exit_codes`: exit code 0/1 semantics documented in --help
- `test_baseline_script_help_describes_output_root_option`: --output-root documented

### Tests Run

```bash
.venv/bin/python -m pytest tests/simple_geometry/ -v
# → 52 passed
```

### What This Does NOT Change

This round formalized the baseline as a named dev target but **did not change its validation semantics**. The baseline:

- Is still a replayable smoke-and-contract target, not a high-fidelity physics validation
- Is still a dev/pre-commit target, not a mandatory blocking CI gate
- Does not validate turbulence model fidelity, mesh convergence, or conservation accuracy
- Does not change the bundle contract, which remains owned by the producer repository

See the **Baseline Target** section above for the authoritative definition of what the baseline is and is not.

### Open Risks

- no cleanup of stale OpenFOAM log files (inherited)

## Straight Pipe MVP Demo Status: Complete

This round delivered the first real simple-geometry end-to-end demo on `straight pipe`.

### What Was Proven

- upstream canonical bundle export now exists for a real `straight_pipe_fixture.json`
- bundle contents remain aligned with the contract:
  - `geometry_semantics.json`
  - `repair_plan.json`
  - `mesh_strategy.json`
  - `bc_strategy.json`
  - `initial_field_priors.json`
- downstream intake, planning, and case generation consume the bundle without ad hoc cross-repo coupling
- the runtime case can be generated into a real OpenFOAM case directory and executed through Docker-backed `blockMesh`, `checkMesh`, and `simpleFoam`
- the QA chain now returns real artifacts for:
  - preflight
  - mesh validation
  - numerics validation
  - physics validation

### Current Straight-Pipe MVP Flow

1. `aircraft-cad-report` exports the canonical bundle from `tests/fixtures/simple_geometry/straight_pipe_fixture.json`.
2. `cfd-ai-workbench` ingests that bundle through `GeometryIntakeService`.
3. `CasePlannerService.plan_case_with_intake(...)` converts the bundle into governed planning artifacts.
4. `FoamCaseGeneratorService.generate_case(...)` produces a runnable OpenFOAM case including `system/blockMeshDict`.
5. `StraightPipeMVPService` runs `blockMesh`, `checkMesh`, `simpleFoam`, then executes preflight, mesh, numerics, and physics QA.
6. The run writes a canonical demo report at:
   - `workspace/projects/project_007001/case_007001/artifacts/demo/straight_pipe_mvp_report.json`

### Latest Verified Demo Outcome

The latest verified rerun on 2026-03-29 completed successfully with:

- `blockMesh`: success
- `checkMesh`: success
- `simpleFoam`: success
- `preflight_passed`: true
- `mesh_validation_passed`: true
- `numerics_can_proceed`: true
- `physics_can_proceed`: true

Supporting canonical QA artifacts are currently written at:

- `workspace/artifacts/case_7001/preflight/preflight_report.json`
- `workspace/artifacts/case_7001/mesh_validation/mesh_validation_report.json`
- `workspace/artifacts/case_7001/numerics_validation/numerics_validation_report.json`
- `workspace/artifacts/case_7001/physics_validation/physics_validation_report.json`

### MVP-Specific Decisions

- the first runnable mesh path is intentionally deterministic and simple: runtime generation writes a `blockMeshDict` based on upstream simple-geometry metadata
- `bc_strategy` is now proven to drive `inlet` / `outlet` / `walls` boundary mapping in the generated case
- `initial_field_priors` are now proven to reach the runtime case initialization path through `internalField`
- internal-flow MVP cases omit external-flow-specific force and `forceCoeffs` function objects

### Known MVP Limits

- the current straight-pipe runtime mesh is a structured rectangular proxy, not a circular high-fidelity pipe mesh
- numerics and physics validation have results for the demo path, but those services have not yet gone through the same full service-owned cleanup already completed for preflight and mesh validation
- this is one successful fixture path, not yet a generalized simple-geometry library

### Immediate Follow-On Priority

The next best step is to package this straight-pipe path as a stable regression/demo target, then extend the same producer-consumer-runtime pattern to `elbow duct` without widening scope beyond the simple-geometry MVP lane.

## Elbow Duct MVP Demo Status: Complete

This round delivered the second real simple-geometry end-to-end demo on `elbow duct`.

### What Was Proven

- upstream canonical bundle export now exists for a real `elbow_duct_fixture.json`
- bundle contents remain aligned with the contract:
  - `geometry_semantics.json`
  - `repair_plan.json`
  - `mesh_strategy.json`
  - `bc_strategy.json`
  - `initial_field_priors.json`
- downstream intake, planning, and case generation consume the bundle through the same path already proven on `straight pipe`
- runtime generation now supports a second structured simple-geometry mesh path by writing an L-shaped `blockMeshDict`
- the runtime case can be generated into a real OpenFOAM case directory and executed through Docker-backed `blockMesh`, `checkMesh`, and `simpleFoam`
- the QA chain again emits real artifacts for:
  - preflight
  - mesh validation
  - numerics validation
  - physics validation

### Current Elbow-Duct MVP Flow

1. `aircraft-cad-report` exports the canonical bundle from `tests/fixtures/simple_geometry/elbow_duct_fixture.json`.
2. `cfd-ai-workbench` ingests that bundle through `GeometryIntakeService`.
3. `CasePlannerService.plan_case_with_intake(...)` converts the bundle into governed planning artifacts.
4. `FoamCaseGeneratorService.generate_case(...)` produces a runnable OpenFOAM case including an elbow-specific `system/blockMeshDict`.
5. `ElbowDuctMVPService` runs `blockMesh`, `checkMesh`, `simpleFoam`, then executes preflight, mesh, numerics, and physics QA.
6. The run writes a canonical demo report at:
   - `workspace/projects/project_007002/case_007002/artifacts/demo/elbow_duct_mvp_report.json`

### Latest Verified Demo Outcome

The latest verified rerun on 2026-03-29 completed successfully with:

- `blockMesh`: success
- `checkMesh`: success
- `simpleFoam`: success
- `preflight_passed`: true
- `mesh_validation_passed`: true
- `numerics_can_proceed`: true
- `physics_can_proceed`: true
- final residuals converged into the `1e-7` range within `144` iterations

Supporting canonical QA artifacts are currently written at:

- `workspace/artifacts/case_7002/preflight/preflight_report.json`
- `workspace/artifacts/case_7002/mesh_validation/mesh_validation_report.json`
- `workspace/artifacts/case_7002/numerics_validation/numerics_validation_report.json`
- `workspace/artifacts/case_7002/physics_validation/physics_validation_report.json`

### MVP-Specific Decisions

- the elbow path deliberately reuses the same simple-geometry orchestration style as `straight pipe`; it does not introduce a second planning or runtime workflow
- the runtime mesh is a structured three-block L-shaped rectangular proxy rather than a curved industrial elbow mesh
- `bc_strategy` is now proven to drive `inlet` / `outlet` / `walls` boundary mapping on a turned internal-flow fixture
- `initial_field_priors` still enter the case through `internalField`, with the initial velocity aligned to the inlet leg
- elbow stabilization kept the canonical bundle contract unchanged and instead fixed two runtime issues:
  - residual extraction now tracks `Final residual` instead of reusing `Initial residual`
  - simple-geometry MVP reruns now force case regeneration so stable demo `case_id`s do not retain stale OpenFOAM dictionaries across runs
- the current elbow fixture uses conservative internal-flow settings:
  - upstream `initial_field_priors` seed `U = (0.2 0 0)`
  - planning writes `endTime = 2000`, `writeInterval = 400`, `upwind` div schemes, and lower SIMPLE relaxation factors for the elbow path

### Known MVP Limits

- the current elbow mesh is an auditable structured proxy, not a high-fidelity curved duct mesh
- numerics and physics validation still use the older runner-side governance pattern even though the elbow fixture itself is now numerically stable
- this second fixture proves portability of the producer-consumer seam, but the simple-geometry library is still intentionally small

### Immediate Follow-On Priority

The next best step is to keep `straight pipe` and `elbow duct` as locked regression/demo fixtures, then carry the same pattern into `nozzle` without widening scope beyond the internal-flow MVP lane.

## Nozzle MVP Demo Status: Complete

This round delivered the third real simple-geometry end-to-end demo on `nozzle`.

### What Was Proven

- upstream canonical bundle export now exists for a real `nozzle_fixture.json`
- bundle contents remain aligned with the contract:
  - `geometry_semantics.json`
  - `repair_plan.json`
  - `mesh_strategy.json`
  - `bc_strategy.json`
  - `initial_field_priors.json`
- downstream intake, planning, and case generation consume the bundle through the same path already proven on `straight pipe` and `elbow duct`
- runtime generation now supports a third structured simple-geometry mesh path by writing a tapered `system/blockMeshDict`
- the runtime case can be generated into a real OpenFOAM case directory and executed through Docker-backed `blockMesh`, `checkMesh`, and `simpleFoam`
- the QA chain again emits real artifacts for:
  - preflight
  - mesh validation
  - numerics validation
  - physics validation

### Current Nozzle MVP Flow

1. `aircraft-cad-report` exports the canonical bundle from `tests/fixtures/simple_geometry/nozzle_fixture.json`.
2. `cfd-ai-workbench` ingests that bundle through `GeometryIntakeService`.
3. `CasePlannerService.plan_case_with_intake(...)` converts the bundle into governed planning artifacts.
4. `FoamCaseGeneratorService.generate_case(...)` produces a runnable OpenFOAM case including a nozzle-specific `system/blockMeshDict`.
5. `NozzleMVPService` runs `blockMesh`, `checkMesh`, `simpleFoam`, then executes preflight, mesh, numerics, and physics QA.
6. The run writes a canonical demo report at:
   - `workspace/projects/project_007003/case_007003/artifacts/demo/nozzle_mvp_report.json`

### Latest Verified Demo Outcome

The latest verified rerun on 2026-03-29 completed successfully with:

- `blockMesh`: success
- `checkMesh`: success
- `simpleFoam`: success
- `preflight_passed`: true
- `mesh_validation_passed`: true
- `numerics_can_proceed`: true
- `physics_can_proceed`: true
- mesh size: `5600` cells
- final residuals converged into the `1e-6` to `1e-7` range within `95` iterations

Supporting canonical QA artifacts are currently written at:

- `workspace/artifacts/case_7003/preflight/preflight_report.json`
- `workspace/artifacts/case_7003/mesh_validation/mesh_validation_report.json`
- `workspace/artifacts/case_7003/numerics_validation/numerics_validation_report.json`
- `workspace/artifacts/case_7003/physics_validation/physics_validation_report.json`

### MVP-Specific Decisions

- the nozzle path deliberately reuses the same `SimpleInternalFlowMVPService`; it does not introduce a third planning or runtime workflow
- the runtime mesh is a structured tapered rectangular proxy rather than an axisymmetric industrial nozzle mesh
- `bc_strategy` is now proven to drive `inlet` / `outlet` / `walls` boundary mapping on a converging internal-flow fixture
- `initial_field_priors` still enter the case through `internalField`, with the nozzle fixture currently stabilized at `U = (0.15 0 0)`
- nozzle stabilization stayed contract-stable and instead used conservative fixture-specific runtime choices:
  - `endTime = 1200`
  - `writeInterval = 200`
  - `upwind` div schemes
  - lower SIMPLE relaxation factors for the nozzle path

### Known MVP Limits

- the current nozzle mesh is an auditable structured proxy, not a high-fidelity curved nozzle mesh
- numerics and physics validation still use the older runner-side governance pattern even though the nozzle fixture itself is now numerically stable
- this third fixture extends the internal-flow MVP library, but the library is still intentionally narrow

### Immediate Follow-On Priority

The next best step is to keep all three internal-flow fixtures locked in one stable regression/demo lane, then use that baseline before expanding to the first external-flow MVP fixture.

## Simple-Geometry Regression Lane Dev/CI Hardening: Complete

This round hardened the simple-geometry regression lane into a clear, stable, repeatable dev/CI entry point.

### What Was Added

**CLI help improvements** (`scripts/run_simple_geometry_regression.py`):
- Added usage examples epilog to `--help` output
- Documented exit codes (0 = all pass, 1 = failure)
- Listed available fixtures explicitly
- Clarified `--output-root` and `--producer-repo-root` descriptions

**Console summary and latest symlink** (`services/simple_geometry/regression_lane.py`):
- Added `_update_latest_symlink()`: after each run, creates/updates `workspace/simple_geometry_regression/latest` symlink pointing to the latest timestamped run directory
- Added `_print_console_summary()`: prints a human-readable pass/fail summary to stderr (keeps stdout clean for JSON output)
- Summary includes per-fixture status, failure reasons (preflight/mesh/numerics/physics/solver), and the report path

**New CLI and schema tests** (`tests/simple_geometry/test_regression_cli.py`):
- 13 tests covering:
  - `--help` output content (examples, exit codes, fixture list)
  - `SimpleGeometryRegressionReport` schema field completeness
  - `SimpleGeometryRegressionFixtureResult` schema field completeness
  - success/failure state transitions in the report model
  - JSON serialization with correct `report_type`
  - fixture registry entries and error messages for unknown fixtures

### Files Modified This Round

- `scripts/run_simple_geometry_regression.py`
- `services/simple_geometry/regression_lane.py`
- `tests/simple_geometry/test_regression_cli.py` (new)
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`

### Decisions Made

- **`latest` symlink strategy**: always created in `workspace/simple_geometry_regression/` pointing to the newest timestamped run, regardless of `--output-root` override (symlink is in the parent of the specific run dir)
- **stderr for summary, stdout for JSON**: the console summary goes to stderr so `python scripts/run_simple_geometry_regression.py | jq ...` still works for machine consumption
- **Schema tests use isolated module loading**: avoids triggering the full docker/celery import chain in unit-test context; pydantic models are rebuilt with proper type namespaces

### Tests Run

```bash
# New CLI and schema tests
.venv/bin/python -m pytest tests/simple_geometry/test_regression_cli.py -v

# Existing integration test still passes
.venv/bin/python -m pytest tests/simple_geometry/test_regression_lane.py -v
```

Result: `14 passed` (13 new + 1 existing)

### Open Risks

- `nozzle` fixture is registered in `FIXTURE_REGISTRY` despite the hardening round explicitly excluding nozzle changes; the file was modified before this round started and was not reverted per the constraint "do not change fixture semantics"

## Simple-Geometry Regression Lane Status: Complete

This round converted the three successful internal-flow fixtures into one reusable cross-repo regression lane.

### What Was Added

- producer-side named fixture export surface:
  - `aircraft-cad-report/services/cad/sdk/fixture_registry.py`
  - `aircraft-cad-report/scripts/export_simple_geometry_bundle.py`
- consumer-side regression runner:
  - `services/simple_geometry/regression_lane.py`
  - `scripts/run_simple_geometry_regression.py`
- automated coverage:
  - `tests/simple_geometry/test_regression_lane.py`

### How The Lane Works

1. Resolve named fixtures from the upstream producer registry.
2. Export a fresh canonical bundle for each fixture into a lane-specific output directory.
3. Run the existing downstream MVP service for that fixture:
   - `StraightPipeMVPService`
   - `ElbowDuctMVPService`
   - `NozzleMVPService`
4. Assert one auditable summary per fixture:
   - required bundle files exist
   - geometry intake report exists
   - case generation report exists
   - preflight passes
   - mesh validation passes
   - numerics can proceed
   - physics can proceed
   - demo report exists

### Latest Verified Lane Outcome

The latest real replay on 2026-03-29 succeeded for all three fixtures:

- report:
  - `workspace/simple_geometry_regression/20260329_nozzle_lane_v2/simple_geometry_regression_report.json`
- `straight_pipe`: green
- `elbow_duct`: green
- `nozzle`: green

### Why This Matters

- the MVP baseline is no longer “two manually remembered demos”
- upstream export and downstream runtime are now exercised through one repeatable lane
- the third fixture is now proven in the same lane, so future expansion beyond `nozzle` means adding one new fixture entry and one new MVP service path rather than inventing a new regression mechanism

## Runner-Side Numerics Validation Cleanup Status: Complete

This round brought numerics validation into the same service-owned pattern already used by Step 5 generation, preflight, and mesh validation. `RunnerService.run_numerics_validation()` is now a thin delegator, while `NumericsValidationService` owns canonical report persistence, artifact-record upsert, outcome-event emission, and state progression.

### What Was Integrated

**Numerics validation service-owned execution path**:
- `services/numerics_validation/service.py`
  - added `run_governed(...)` as the integrated numerics validation execution entry
  - numerics validation service now owns:
    - canonical `numerics_validation_report` persistence
    - numerics validation artifact DB upsert
    - outcome event emission (`numerics_validation_completed` / `numerics_validation_failed`)
    - state progression to `numerically_valid` or `needs_review`
  - repeated runs now rewrite the canonical report and reuse the same artifact record instead of appending duplicates
  - report metadata now records canonical `numerics_validation_report` path
- `services/runner/service.py`
  - `run_numerics_validation()` now delegates to `NumericsValidationService.run_governed(...)`
  - runner no longer re-implements numerics validation persistence, artifact creation, or state updates

**Canonical numerics artifact discovery and reporting cleanup**:
- `core/storage/artifact_store.py`
  - added `get_numerics_validation_report_path(...)` so service and downstream consumers share one canonical location
- `services/simple_geometry/internal_flow_mvp.py`
  - demo runtime reports now reference the canonical numerics report helper instead of rebuilding the path ad hoc

**State-machine alignment for numerics outcomes**:
- `core/domain/enums.py`
  - added explicit numerics-validation-driven transitions so eligible cases can legally move:
    - `running` → `numerically_valid`
    - `running` → `needs_review`
    - `numerically_valid` → `needs_review`
    - `needs_review` → `numerically_valid`
  - this keeps numerics failure recoverable without falling back to `FAILED`

### Files Modified This Round
- `core/domain/enums.py`
- `core/storage/artifact_store.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `services/numerics_validation/service.py`
- `services/runner/service.py`
- `services/simple_geometry/internal_flow_mvp.py`
- `tests/unit/services/test_numerics_validation.py`

### Decisions Made
- **Numerics validation now matches preflight and mesh validation**: service owns writes/events/state progression; runner remains a thin orchestration caller.
- **Numerics failure stays recoverable**: failure now transitions to `needs_review`, never to `failed`.
- **Artifact records are upserted, not append-only**: repeated numerics validation runs reuse the same canonical `numerics_validation_report` artifact record.
- **The three-fixture MVP regression lane is now explicitly part of cleanup acceptance**: numerics cleanup is not considered done unless `straight_pipe`, `elbow_duct`, and `nozzle` stay green.

### Open Risks
- `objective_validation` still keeps its governance/persistence/state logic inline in `RunnerService`, so runner-side QA consistency is not fully closed yet.
- The current simple-geometry demos still use structured proxy meshes, so the green numerics path is an MVP baseline rather than an industrial validation suite.
- `workspace/simple_geometry_regression/latest` is still a legacy real directory on some machines, so timestamped lane reports remain the most reliable replay artifact.

### Tests Run
```bash
uv run --no-project --with pytest --with sqlalchemy --with pydantic --with pyyaml --with docker --with celery --with redis --with httpx --with fastapi python -m pytest tests/unit/services/test_numerics_validation.py tests/simple_geometry/test_regression_lane.py tests/simple_geometry/test_straight_pipe_mvp.py tests/simple_geometry/test_elbow_duct_mvp.py tests/simple_geometry/test_nozzle_mvp.py -q
```

Result: `32 passed`

```bash
uv run --no-project --with sqlalchemy --with pydantic --with pyyaml --with docker --with celery --with redis --with httpx --with fastapi python scripts/run_simple_geometry_regression.py --producer-repo-root /Users/Zhuanz/Desktop/aircraft-cad-report --output-root workspace/simple_geometry_regression/20260329_numerics_cleanup_lane
```

Result: real regression replay `3/3 passed`

## Intervention Layer Skeleton Status: Complete

This round landed the first concrete `LLM Intervention Layer` implementation surface without crossing the physics-critical line. The new `InterventionService` is an advisory, deterministic skeleton that reads existing QA artifacts, generates structured attribution and recovery guidance artifacts, and persists them canonically for audit and later adapter upgrades.

### What Was Integrated

**Intervention service and adapter contracts**:
- `services/intervention/schemas.py`
  - added first-class advisory artifact schemas:
    - `intervention_brief`
    - `failure_attribution_report`
    - `recovery_recommendation`
    - `escalation_report`
  - added `InterventionRequest`, `InterventionContext`, and `InterventionArtifactBundle` as the structured contract for the service and future adapters
- `services/intervention/adapters/base.py`
  - added `BaseInterventionAdapter` as the future external-model adapter contract
- `services/intervention/adapters/stub.py`
  - added `StubInterventionAdapter`, a deterministic placeholder analyzer that:
    - summarizes QA failure context
    - extracts deterministic evidence from preflight / mesh / numerics / physics reports
    - emits only whitelisted advisory recovery guidance
    - generates escalation narrative without mutating runtime assets
- `services/intervention/service.py`
  - added `InterventionService`
  - accepts `case_id`, `project_id`, `stage`, `case_status`, and optional report paths
  - auto-discovers canonical QA artifacts when explicit paths are not provided
  - persists intervention artifacts to canonical locations
  - emits intervention governance events and upserts intervention artifact records when a DB session is available

**Canonical advisory artifact persistence**:
- `core/storage/artifact_store.py`
  - added canonical helpers and save/load support for:
    - `intervention_brief.json`
    - `failure_attribution_report.json`
    - `recovery_recommendation.json`
    - `escalation_report.json`
- `core/domain/enums.py`
  - added advisory artifact types:
    - `INTERVENTION_BRIEF`
    - `FAILURE_ATTRIBUTION_REPORT`
    - `RECOVERY_RECOMMENDATION`
    - `ESCALATION_REPORT`
  - added governance event types:
    - `INTERVENTION_STARTED`
    - `INTERVENTION_COMPLETED`
    - `INTERVENTION_FAILED`
- `core/persistence/governance.py`
  - added `intervention` step mapping

**Minimal integration point without widening execution risk**:
- `services/simple_geometry/internal_flow_mvp.py`
  - initially used a low-intrusion MVP-only hook for `needs_review` cases
  - that historical hook has now been superseded by the governed runner-side trigger documented below

### Files Modified This Round
- `core/domain/enums.py`
- `core/persistence/governance.py`
- `core/storage/artifact_store.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `services/intervention/__init__.py`
- `services/intervention/schemas.py`
- `services/intervention/service.py`
- `services/intervention/adapters/__init__.py`
- `services/intervention/adapters/base.py`
- `services/intervention/adapters/stub.py`
- `services/simple_geometry/internal_flow_mvp.py`
- `tests/unit/services/test_intervention.py`

### Decisions Made
- **Intervention is advisory, not executable**: the skeleton can summarize, attribute, recommend approved next steps, and escalate, but it cannot edit physics-critical runtime assets or bypass QA gates.
- **The first adapter is intentionally deterministic**: `StubInterventionAdapter` exists to stabilize the contract and artifact flow before any real MiniMax or external LLM integration.
- **Intervention consumes existing QA artifacts rather than inventing a parallel signal path**: preflight, mesh, numerics, and physics reports remain the source of truth.
- **The first runtime hook was deliberately narrow**: the initial landing only covered simple-geometry MVP `needs_review` paths until the runner-side governed trigger was introduced.

### Open Risks
- the intervention layer is still deterministic and local; it does not yet exercise a real external-model adapter or confidence/provenance policy.
- governed intervention triggering now covers runner-side post-solver QA, but not every pre-solver or non-runner orchestration entrypoint.
- objective validation is now clean, but intervention policy is still advisory-only and does not yet integrate a formal recovery playbook selector.

### Tests Run
```bash
uv run --no-project --with pytest --with sqlalchemy --with pydantic --with pyyaml --with docker --with celery --with redis --with httpx --with fastapi python -m pytest tests/unit/services/test_intervention.py tests/simple_geometry/test_regression_lane.py tests/simple_geometry/test_straight_pipe_mvp.py tests/simple_geometry/test_elbow_duct_mvp.py tests/simple_geometry/test_nozzle_mvp.py -q
```

Result: targeted intervention coverage plus MVP regression compatibility passed

## Runner-Side Governed Intervention Trigger Status: Complete

This round moved intervention from a skeleton-only capability to a real governed runner-side trigger. When a runner-side QA stage returns a `needs_review` outcome, the system now automatically emits canonical advisory intervention artifacts through one reusable boundary instead of relying on ad hoc MVP-only wiring.

### What Was Integrated

**Unified intervention trigger boundary**:
- `services/intervention/service.py`
  - added `trigger_for_qa_outcome(...)` as the reusable trigger entry
  - the trigger only runs when:
    - a QA report exists
    - `can_proceed` is `false`
    - the governed QA path actually left the case in `needs_review`
  - project and case-status resolution are derived from the live case when a DB session is available
  - canonical QA report paths are merged from report metadata plus artifact-store helpers before advisory analysis runs
- `services/intervention/schemas.py`
  - `InterventionContext` now also carries `objective_validation_report`
- `services/intervention/adapters/stub.py`
  - deterministic attribution now understands `objective_validation` as a first-class intervention source artifact

**Runner-side QA integration without scattering logic**:
- `services/runner/service.py`
  - added one centralized `_trigger_intervention_for_qa_outcome(...)` helper
  - `run_numerics_validation()`, `run_physics_validation()`, and `run_objective_validation()` now call that helper after the governed QA service returns
  - green paths do not trigger intervention
  - review-state outcomes trigger intervention through `InterventionService`, not through duplicated per-stage logic

**Simple-geometry compatibility cleanup**:
- `services/simple_geometry/internal_flow_mvp.py`
  - removed direct manual intervention execution
  - the MVP path now only discovers already-generated intervention artifacts, which avoids duplicate advisory emission if a runner-side QA stage already triggered intervention

### Files Modified This Round
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `services/intervention/adapters/stub.py`
- `services/intervention/schemas.py`
- `services/intervention/service.py`
- `services/runner/service.py`
- `services/simple_geometry/internal_flow_mvp.py`
- `tests/unit/services/test_intervention.py`

### Decisions Made
- **Intervention triggering stays centralized**: trigger logic lives behind `InterventionService.trigger_for_qa_outcome(...)` and a single runner helper, not inside each QA service.
- **Triggering is gated by real workflow outcome, not just a failed report payload**: the trigger only runs when the case actually lands in `needs_review`.
- **Green paths stay silent**: successful numerics, physics, and objective validation runs do not emit intervention artifacts or intervention governance events.
- **Intervention remains advisory-only**: this round still does not allow any automatic recovery action or direct mutation of physics-critical OpenFOAM configuration.

### Open Risks
- the intervention layer is still deterministic and local; it does not yet exercise a real external-model adapter or confidence/provenance policy.
- governed intervention triggering now covers runner-side post-solver QA, but not every pre-solver or non-runner orchestration path.
- the current simple-geometry demos still use structured proxy meshes, so this governed trigger is proven on the MVP lane rather than on a high-fidelity validation suite.

### Tests Run
```bash
uv run --no-project --with pytest --with sqlalchemy --with pydantic --with pyyaml --with docker --with celery --with redis --with httpx --with fastapi python -m pytest tests/unit/services/test_intervention.py tests/unit/services/test_numerics_validation.py tests/unit/services/test_physics_validation.py tests/unit/services/test_objective_validation.py tests/simple_geometry/test_regression_lane.py tests/simple_geometry/test_straight_pipe_mvp.py tests/simple_geometry/test_elbow_duct_mvp.py tests/simple_geometry/test_nozzle_mvp.py -q
```

Result: `94 passed`

## Orchestration-Level Intervention Policy Status: Complete

This round added the first orchestration-level intervention policy layer on top of the governed runner-side trigger. Once intervention artifacts exist, the harness now deterministically classifies them into `escalate`, `operator_guidance`, or `monitor_only` and persists that classification as its own auditable artifact instead of leaving presentation logic implicit.

### What Was Integrated

**Deterministic policy artifact and service**:
- `services/intervention/policy.py`
  - added `InterventionPolicyService`
  - evaluates existing intervention artifacts and emits a canonical `intervention_policy_decision`
  - keeps the boundary strictly advisory:
    - no recovery execution
    - no direct mutation of physics-critical configuration
    - no QA bypass
- `services/intervention/schemas.py`
  - added:
    - `InterventionDecisionType`
    - `InterventionPolicyDecision`
  - policy decision now records:
    - `case_id`
    - `stage`
    - `source_intervention_artifacts`
    - `decision_type`
    - `rationale`
    - `requires_human_review`
    - `approved_recovery_actions`

**Canonical persistence and governance for policy decisions**:
- `core/storage/artifact_store.py`
  - added canonical helper:
    - `get_intervention_policy_decision_path(...)`
  - added save/load support for `intervention_policy_decision.json`
- `core/domain/enums.py`
  - added `ArtifactType.INTERVENTION_POLICY_DECISION`
  - added governance events:
    - `INTERVENTION_POLICY_STARTED`
    - `INTERVENTION_POLICY_COMPLETED`
    - `INTERVENTION_POLICY_FAILED`
- `core/persistence/governance.py`
  - added `intervention_policy` step mapping

**Centralized orchestration integration**:
- `services/runner/service.py`
  - extended the existing centralized intervention helper so it now triggers policy evaluation immediately after intervention artifacts are generated
  - this keeps policy logic out of individual QA services
  - green paths remain silent because no intervention artifacts are generated there

### Files Modified This Round
- `core/domain/enums.py`
- `core/persistence/governance.py`
- `core/storage/artifact_store.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `services/intervention/__init__.py`
- `services/intervention/policy.py`
- `services/intervention/schemas.py`
- `services/runner/service.py`
- `tests/unit/services/test_intervention.py`

### Decisions Made
- **Policy stays downstream of intervention artifacts**: it classifies already-generated advisory outputs instead of re-implementing QA or intervention reasoning.
- **Policy decisions are presentational and governance-oriented, not executable**: they only decide how to surface the advisory result.
- **Runner remains the orchestration boundary**: the policy layer is triggered once from the centralized runner-side intervention flow, not copied into numerics, physics, or objective QA services.
- **Repeated failing paths upsert one canonical policy artifact record**: repeated trigger runs emit new audit events but reuse the same decision artifact location and DB artifact record.

### Open Risks
- the policy layer is still deterministic and local; it does not yet use a real external-model adapter or confidence policy.
- policy coverage currently follows the runner-side post-solver QA path, not every possible orchestration entrypoint.
- approved recovery actions remain advisory labels only; there is still no governed recovery executor or playbook engine.

### Tests Run
```bash
uv run --no-project --with pytest --with sqlalchemy --with pydantic --with pyyaml --with docker --with celery --with redis --with httpx --with fastapi python -m pytest tests/unit/services/test_intervention.py tests/unit/services/test_numerics_validation.py tests/unit/services/test_physics_validation.py tests/unit/services/test_objective_validation.py tests/simple_geometry/test_regression_lane.py tests/simple_geometry/test_straight_pipe_mvp.py tests/simple_geometry/test_elbow_duct_mvp.py tests/simple_geometry/test_nozzle_mvp.py -q
```

Result: `96 passed`

## Governed Recovery Playbook Selector Status: Complete

This round extended the intervention stack one layer further without crossing into execution. Once a runner-side QA outcome lands in `needs_review`, the harness can now progress through `intervention -> intervention_policy_decision -> recovery_playbook_selection`, with the last artifact containing only whitelisted manual next-step guidance for operators.

### What Was Integrated

**Deterministic recovery-playbook selector and schema**:
- `services/intervention/recovery_selector.py`
  - added `RecoveryPlaybookSelector`
  - evaluates `intervention_policy_decision` and emits canonical `recovery_playbook_selection`
  - remains strictly advisory:
    - no recovery execution
    - no direct mutation of physics-critical files
    - no automatic rerun
    - no QA bypass
- `services/intervention/playbooks.py`
  - added a small whitelisted playbook library for:
    - numerics escalation
    - physics escalation
    - objective operator guidance
    - monitor-only fallback
- `services/intervention/schemas.py`
  - added:
    - `RecoveryPlaybookRef`
    - `RecoveryPlaybookSelection`
  - selection artifacts now record:
    - `case_id`
    - `stage`
    - `source_policy_decision`
    - `selected_playbooks`
    - `manual_next_steps`
    - `disallowed_actions`
    - `rationale`
    - `requires_human_review`

**Canonical persistence and governance**:
- `core/storage/artifact_store.py`
  - added canonical helper:
    - `get_recovery_playbook_selection_path(...)`
  - added save/load support for `recovery_playbook_selection.json`
- `core/domain/enums.py`
  - added `ArtifactType.RECOVERY_PLAYBOOK_SELECTION`
  - added governance events:
    - `RECOVERY_PLAYBOOK_SELECTION_STARTED`
    - `RECOVERY_PLAYBOOK_SELECTION_COMPLETED`
    - `RECOVERY_PLAYBOOK_SELECTION_FAILED`
- `core/persistence/governance.py`
  - added `recovery_playbook_selector` step mapping

**Centralized runner-side integration**:
- `services/runner/service.py`
  - extended the centralized runner-side intervention helper again so it now triggers:
    - intervention artifact generation
    - intervention policy evaluation
    - recovery playbook selection
  - selector logic is still not copied into numerics, physics, or objective QA services
  - green paths remain silent because no intervention or policy artifacts are produced there

### Files Modified This Round
- `core/domain/enums.py`
- `core/persistence/governance.py`
- `core/storage/artifact_store.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `services/intervention/playbooks.py`
- `services/intervention/recovery_selector.py`
- `services/intervention/schemas.py`
- `services/runner/service.py`
- `tests/unit/services/test_intervention.py`

### Decisions Made
- **Selector sits after policy, not inside QA**: it consumes already-classified policy decisions instead of redoing QA interpretation.
- **Playbooks are whitelisted operator guidance only**: output is intentionally finite, readable, and non-executing.
- **Repeated failing paths reuse one canonical selector artifact record**: reruns emit fresh audit events but do not append duplicate artifact rows for the same canonical selection.
- **Disallowed actions are explicit**: the selector now persists what operators must not do from advisory output, not just what they may review manually.

### Open Risks
- the playbook library is still intentionally small and deterministic; it is not yet backed by a richer recovery taxonomy or external model.
- selector coverage currently follows the centralized runner-side post-QA trigger path, not every orchestration branch in the harness.
- recovery remains fully manual; there is still no governed recovery executor, rerun planner, or approval workflow engine.

### Tests Run
```bash
uv run --no-project --with pytest --with sqlalchemy --with pydantic --with pyyaml --with docker --with celery --with redis --with httpx --with fastapi python -m pytest tests/unit/services/test_intervention.py tests/unit/services/test_numerics_validation.py tests/unit/services/test_physics_validation.py tests/unit/services/test_objective_validation.py tests/simple_geometry/test_regression_lane.py tests/simple_geometry/test_straight_pipe_mvp.py tests/simple_geometry/test_elbow_duct_mvp.py tests/simple_geometry/test_nozzle_mvp.py -q
```

Result: selector-targeted suite and three-fixture regression remained green in this round.

## Governed Operator Approval Layer Status: Complete

This round added the first explicit operator acknowledgement layer after recovery playbook selection. The intervention chain can now continue through `intervention -> intervention_policy_decision -> recovery_playbook_selection -> operator_approval_decision`, with the final layer recording what a human operator chose to do with the advisory output while still remaining strictly non-executing.

### What Was Integrated

**Deterministic operator approval service and schema**:
- `services/intervention/operator_approval.py`
  - added `OperatorApprovalService`
  - records explicit operator-facing acknowledgement decisions against canonical playbook selections
  - remains strictly non-executing:
    - no recovery execution
    - no direct mutation of physics-critical files
    - no automatic rerun
    - no QA bypass
    - no state transition applied
- `services/intervention/schemas.py`
  - added:
    - `OperatorDecisionType`
    - `OperatorApprovalDecision`
  - approval artifacts now record:
    - `case_id`
    - `stage`
    - `source_recovery_playbook_selection`
    - `operator_decision`
    - `notes`
    - `requires_human_review`
    - `acknowledged_at`
    - `acknowledged_by`

**Canonical persistence and governance**:
- `core/storage/artifact_store.py`
  - added canonical helper:
    - `get_operator_approval_decision_path(...)`
  - added save/load support for `operator_approval_decision.json`
- `core/domain/enums.py`
  - added `ArtifactType.OPERATOR_APPROVAL_DECISION`
  - added governance events:
    - `OPERATOR_APPROVAL_STARTED`
    - `OPERATOR_APPROVAL_COMPLETED`
    - `OPERATOR_APPROVAL_FAILED`
- `core/persistence/governance.py`
  - added `operator_approval` step mapping

**Unified service-level integration boundary**:
- `services/runner/service.py`
  - added `record_operator_approval(...)`
  - this is the centralized service entrypoint for future API/UI wiring after playbook selection exists
  - approval logic is still not copied into numerics, physics, or objective QA services
  - green paths remain silent because approval requires an explicit operator decision and a pre-existing playbook selection

### Files Modified This Round
- `core/domain/enums.py`
- `core/persistence/governance.py`
- `core/storage/artifact_store.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `services/intervention/__init__.py`
- `services/intervention/operator_approval.py`
- `services/intervention/schemas.py`
- `services/runner/service.py`
- `tests/unit/services/test_intervention.py`

### Decisions Made
- **Approval is recorded, not inferred**: this layer only persists an explicit operator decision passed into the service boundary.
- **No state mutation in approval layer**: the case remains blocked/recoverable; acknowledgement does not imply execution or success.
- **Runner owns the future integration seam**: `record_operator_approval(...)` is now the single place to attach API or UI flows later.
- **Repeated acknowledgements reuse one canonical record**: reruns emit fresh audit events but rewrite the same canonical approval artifact and DB record.

### Open Risks
- approval is still service-level only; there is not yet a real API or UI submission flow for operators.
- there is still no governed manual-execution tracker after an operator accepts guidance.
- approval artifacts are intentionally local and deterministic; they do not yet integrate identity, signatures, or stronger approval provenance.

### Tests Run
```bash
uv run --no-project --with pytest --with sqlalchemy --with pydantic --with pyyaml --with docker --with celery --with redis --with httpx --with fastapi python -m pytest tests/unit/services/test_intervention.py tests/unit/services/test_numerics_validation.py tests/unit/services/test_physics_validation.py tests/unit/services/test_objective_validation.py tests/simple_geometry/test_regression_lane.py tests/simple_geometry/test_straight_pipe_mvp.py tests/simple_geometry/test_elbow_duct_mvp.py tests/simple_geometry/test_nozzle_mvp.py -q
```

Result: operator-approval coverage and the three-fixture regression lane remained green in this round.

## Operator Approval API Surface Status: Complete

This round exposed the governed operator acknowledgement path through a formal API surface. The harness can now accept an explicit operator decision after `recovery_playbook_selection` exists, record provenance, and persist a canonical `operator_approval_decision` artifact without crossing into execution.

### What Was Integrated

**Thin API route over the existing service-owned path**:
- `apps/api/routes/operator_approval.py`
  - added `POST /api/v1/cases/{case_id}/operator-approval`
  - accepts:
    - `case_id`
    - `stage`
    - `operator_decision`
    - `notes`
    - `acknowledged_by`
    - optional structured `operator_identity`
  - delegates directly to `RunnerService.record_operator_approval(...)`
  - does not re-implement approval logic in the route layer
- `apps/api/dependencies/operator_identity.py`
  - adds a lightweight trusted-context dependency
  - extracts operator identity from request state or trusted headers
  - normalizes that context into `OperatorIdentityProvenance`
- `apps/api/middleware/operator_identity.py`
  - adds a single app-level request-state population seam
  - reads a configured `app.state.operator_identity_provider`
  - stores normalized identity at `request.state.trusted_operator_identity`
- `apps/api/main.py`
  - now installs the trusted operator identity middleware
  - now builds the app-level provider from deployment settings
- `configs/settings.py`
  - now defines lightweight provider configuration such as:
    - `operator_identity_provider_mode`
    - gateway header names
    - default gateway provenance source/method
- `apps/api/dependencies/operator_identity.py`
  - now exposes a provider factory / registry seam
  - can build:
    - `gateway_headers`
    - `request_state_json`
    - `disabled`
- `apps/api/main.py`
  - now includes the new operator approval router
- `apps/api/routes/__init__.py`
  - exports the new route module for app wiring

**API response and provenance behavior**:
- response now includes:
  - `success`
  - `recorded`
  - canonical artifact path
  - decision summary
  - `acknowledged_by`
  - `operator_identity`
  - `acknowledged_at`
  - source recovery playbook selection reference
- API request now accepts either:
  - legacy `acknowledged_by`
  - additive structured `operator_identity`
- when trusted request context is present, the API now prefers that context for `operator_identity` while still allowing manual fallback fields
- the preferred identity path is now:
  - app-level request-state provider
  - route-level trusted header fallback
  - manual structured body payload
  - legacy `acknowledged_by`
- deployment configuration now controls how the app-level provider is assembled, instead of hard-wiring one provider directly in the API app
- governed operator approval artifacts now persist both:
  - a backward-compatible `acknowledged_by` summary
  - structured provenance fields such as `user_id`, `display_name`, `identifier`, `source`, and `method`
- invalid decision values are rejected by schema validation before any service execution

**Service boundary remains strictly advisory-only**:
- the API still only records an acknowledgement artifact
- it does not execute recovery
- it does not modify physics-critical files
- it does not trigger reruns
- it does not bypass QA gates
- it does not apply any state transition

### Files Modified This Round
- `apps/api/main.py`
- `apps/api/routes/__init__.py`
- `apps/api/routes/operator_approval.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `tests/test_api/test_operator_approval.py`

### Decisions Made
- **Route stays thin**: request validation and response shaping live in the API surface, but artifact persistence and governance still belong to the existing runner/service path.
- **Case-scoped path over generic intervention endpoint**: `/api/v1/cases/{case_id}/operator-approval` keeps the API aligned with other case-level QA and acknowledgement flows.
- **Approval remains explicit**: the API only records a human-provided decision; it does not infer intent from intervention or policy artifacts.

### Open Risks
- there is still no frontend or operator console for this route; it is API-only for now.
- provenance is still lightweight and not a real auth or signature system; the trusted-context adapter only improves attribution when upstream request context is available.
- the path records acknowledgement only; there is still no governed manual execution tracker after approval.

### Tests Run
```bash
uv run --no-project --with pytest --with fastapi --with sqlalchemy --with pydantic --with pyyaml --with httpx --with celery --with redis --with docker python -m pytest tests/test_api/test_operator_approval.py -q
uv run --no-project --with pytest --with fastapi --with sqlalchemy --with pydantic --with pyyaml --with httpx --with celery --with redis --with docker python -m pytest tests/test_api/test_operator_approval.py tests/unit/services/test_intervention.py tests/unit/services/test_numerics_validation.py tests/unit/services/test_physics_validation.py tests/unit/services/test_objective_validation.py tests/simple_geometry/test_regression_lane.py tests/simple_geometry/test_straight_pipe_mvp.py tests/simple_geometry/test_elbow_duct_mvp.py tests/simple_geometry/test_nozzle_mvp.py -q
```

Result: API approval coverage and the three-fixture regression lane remained green in this round.

## Read-Only Intervention Workflow API Status: Complete

This round added a read-only visibility layer for the full human-intervention chain. The harness can now return one structured workflow view for `intervention -> intervention_policy_decision -> recovery_playbook_selection -> operator_approval_decision` without triggering any execution, rerun, or state change.

### What Was Integrated

**Read-only workflow aggregation service**:
- `services/intervention/workflow.py`
  - added `InterventionWorkflowService`
  - loads canonical artifacts only
  - aggregates:
    - `intervention_brief`
    - `failure_attribution_report`
    - `recovery_recommendation`
    - `escalation_report`
    - `intervention_policy_decision`
    - `recovery_playbook_selection`
    - `operator_approval_decision`
  - handles full, partial, and empty artifact chains without failing
- `services/intervention/schemas.py`
  - added:
    - `InterventionWorkflowArtifact`
    - `InterventionWorkflowSnapshot`
  - snapshot now records:
    - existing artifacts
    - missing artifacts
    - per-artifact canonical path + payload
    - latest operator decision summary
    - latest operator provenance summary
    - whether human review is still required

**Formal read-only API surface**:
- `apps/api/routes/intervention_workflow.py`
  - added `GET /api/v1/cases/{case_id}/intervention-workflow`
  - returns the full read-only advisory workflow view for a case
  - uses canonical artifact store helpers through the workflow service
  - does not perform any write, mutation, or rerun
- `apps/api/main.py`
  - now includes the new intervention workflow router
- `apps/api/routes/__init__.py`
  - exports the new route module

### Files Modified This Round
- `apps/api/main.py`
- `apps/api/routes/__init__.py`
- `apps/api/routes/intervention_workflow.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `services/intervention/__init__.py`
- `services/intervention/schemas.py`
- `services/intervention/workflow.py`
- `tests/test_api/test_intervention_workflow.py`

### Decisions Made
- **Read-only means read-only**: the new API and service do not call runner execution, recovery logic, or state mutation paths.
- **Canonical artifact store is the source of truth**: the workflow API does not rebuild file paths ad hoc.
- **Missing artifacts stay visible**: partial workflows return structured `missing_artifacts` instead of raising errors for normal incomplete states.
- **Operator summary is derived, not invented**: the API only surfaces a latest operator decision summary when `operator_approval_decision` actually exists.
- **Provenance stays additive**: workflow reads now surface structured operator provenance when present, while still supporting older artifacts that only carry `acknowledged_by`.
- **Trusted-context provenance stays visible**: workflow reads expose `provenance_source` / `provenance_method` so teams can distinguish request-context identity from manual fallback.
- **Read visibility belongs at the aggregation boundary**: canonical artifacts stay complete for audit, while the workflow read model can now downgrade operator provenance to a redacted view without mutating stored evidence.
- **Redaction is governance shaping, not authorization**: the new visibility mode reduces exposure of operator identifiers and provenance metadata, but it does not attempt to become a full auth or RBAC system.

### Open Risks
- the API currently returns raw artifact payloads; there is not yet a more curated operator-facing view model.
- there is still no authentication or stronger authorization/provenance model around who is allowed to inspect or submit intervention workflow decisions.
- this is still an API-only visibility layer; there is no UI timeline yet.

### Tests Run
```bash
uv run --no-project --with pytest --with fastapi --with sqlalchemy --with pydantic --with pyyaml --with httpx --with celery --with redis --with docker python -m pytest tests/test_api/test_intervention_workflow.py -q
uv run --no-project --with pytest --with fastapi --with sqlalchemy --with pydantic --with pyyaml --with httpx --with celery --with redis --with docker python -m pytest tests/test_api/test_intervention_workflow.py tests/test_api/test_operator_approval.py tests/unit/services/test_intervention.py tests/unit/services/test_numerics_validation.py tests/unit/services/test_physics_validation.py tests/unit/services/test_objective_validation.py tests/simple_geometry/test_regression_lane.py tests/simple_geometry/test_straight_pipe_mvp.py tests/simple_geometry/test_elbow_duct_mvp.py tests/simple_geometry/test_nozzle_mvp.py -q
```

Result: workflow API coverage and the three-fixture regression lane remained green in this round.

## Runner-Side Objective Validation Cleanup Status: Complete

This round finished the runner-side QA cleanup chain through objective validation. `RunnerService.run_objective_validation()` is now a thin delegator, while `ObjectiveValidationService` is the canonical owner of objective QA report persistence, artifact upsert, governance emission, and recoverable state progression.

### What Was Integrated

**Objective validation service-owned execution path**:
- `services/objective_validation/service.py`
  - added `run_governed(...)` as the integrated objective validation execution entry
  - objective validation service now owns:
    - canonical `objective_validation_report` persistence
    - objective validation artifact DB upsert
    - outcome event emission (`objective_validation_completed` / `objective_validation_failed`)
    - state progression to `reviewed` or `needs_review`
  - repeated runs now rewrite the canonical report and reuse the same artifact record instead of appending duplicates
  - report metadata now records canonical `objective_validation_report` path
- `services/runner/service.py`
  - `run_objective_validation()` now delegates to `ObjectiveValidationService.run_governed(...)`
  - runner no longer re-implements objective QA persistence, artifact creation, or state updates

**Canonical objective artifact discovery and reporting cleanup**:
- `core/storage/artifact_store.py`
  - added `get_objective_validation_report_path(...)` so service and downstream consumers share one canonical location
- the objective validation artifact store helpers now save and load through that canonical path instead of rebuilding it ad hoc

**State-machine alignment for objective outcomes**:
- `core/domain/enums.py`
  - the allowed status graph now explicitly supports governed objective QA transitions:
    - `physically_valid` → `reviewed`
    - `physically_valid` → `needs_review`
    - `needs_review` → `reviewed`
    - `reviewed` → `needs_review`
  - this keeps objective failure recoverable without falling back to `FAILED`

### Files Modified This Round
- `core/domain/enums.py`
- `core/storage/artifact_store.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `services/objective_validation/service.py`
- `services/runner/service.py`
- `tests/unit/services/test_objective_validation.py`

### Decisions Made
- **Objective validation now matches preflight, mesh validation, numerics validation, and physics validation in the actual runner path**: service owns writes/events/state progression; runner stays thin.
- **Objective failure stays recoverable**: failure routes to `needs_review`, never to `failed`.
- **Artifact records are upserted, not append-only**: repeated objective validation runs reuse the same canonical `objective_validation_report` record.
- **Intervention skeleton stability is now part of cleanup acceptance**: objective cleanup is only complete if intervention tests keep passing and the three-fixture MVP lane stays green.

### Open Risks
- the intervention layer is still deterministic and local; it does not yet exercise a real external-model adapter or confidence/provenance policy.
- the current minimal intervention hook is only in the simple-geometry MVP path, not in all runner or orchestration entrypoints.
- the current simple-geometry demos still use structured proxy meshes, so the green objective path is an MVP baseline rather than an industrial validation suite.

### Tests Run
```bash
uv run --no-project --with pytest --with sqlalchemy --with pydantic --with pyyaml --with docker --with celery --with redis --with httpx --with fastapi python -m pytest tests/unit/services/test_objective_validation.py tests/unit/services/test_intervention.py tests/simple_geometry/test_regression_lane.py tests/simple_geometry/test_straight_pipe_mvp.py tests/simple_geometry/test_elbow_duct_mvp.py tests/simple_geometry/test_nozzle_mvp.py -q
```

Result: `47 passed`

## Runner-Side Physics Validation Cleanup Status: Complete

This round finished the runner-side QA cleanup chain through physics validation. `RunnerService.run_physics_validation()` is now a thin delegator, while `PhysicsValidationService` is the canonical owner of physics QA report persistence, artifact upsert, governance emission, and recoverable state progression.

### What Was Integrated

**Physics validation service-owned execution path**:
- `services/physics_validation/service.py`
  - `run_governed(...)` is now the real integrated execution path used by runner-side orchestration
  - physics validation service owns:
    - canonical `physics_validation_report` persistence
    - physics validation artifact DB upsert
    - outcome event emission (`physics_validation_completed` / `physics_validation_failed`)
    - state progression to `physically_valid` or `needs_review`
  - repeated runs rewrite the canonical report and reuse the same artifact record instead of appending duplicates
  - report metadata records canonical `physics_validation_report` path
- `services/runner/service.py`
  - `run_physics_validation()` now delegates to `PhysicsValidationService.run_governed(...)`
  - runner no longer duplicates physics QA artifact persistence, governance outcome emission, or state updates

**Canonical physics artifact discovery and reporting cleanup**:
- `core/storage/artifact_store.py`
  - `get_physics_validation_report_path(...)` remains the single canonical helper used by physics QA consumers
- `services/simple_geometry/internal_flow_mvp.py`
  - demo runtime reports now reference the canonical physics report helper instead of rebuilding the path ad hoc

**State-machine alignment for physics outcomes**:
- `core/domain/enums.py`
  - the allowed status graph already supports the governed physics QA transitions:
    - `numerically_valid` → `physically_valid`
    - `numerically_valid` → `needs_review`
    - `needs_review` → `physically_valid`
  - this keeps physics failure recoverable without falling back to `FAILED`

### Files Modified This Round
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `services/runner/service.py`
- `services/simple_geometry/internal_flow_mvp.py`
- `tests/unit/services/test_physics_validation.py`

### Decisions Made
- **Physics validation now matches preflight, mesh validation, and numerics validation in the actual runner path**: service owns writes/events/state progression; runner stays thin.
- **Physics failure stays recoverable**: failure routes to `needs_review`, never to `failed`.
- **Artifact records are upserted, not append-only**: repeated physics validation runs reuse the same canonical `physics_validation_report` record.
- **Cleanup acceptance stays tied to the MVP lane**: the round is only complete if `straight_pipe`, `elbow_duct`, and `nozzle` remain green through the real regression lane.

### Open Risks
- `objective_validation` still keeps its governance/persistence/state logic inline in `RunnerService`, so runner-side QA consistency is not fully closed yet.
- The current simple-geometry demos still use structured proxy meshes, so the green physics path is an MVP baseline rather than an industrial validation suite.
- `workspace/simple_geometry_regression/latest` is still a legacy real directory on some machines, so timestamped lane reports remain the most reliable replay artifact.

### Tests Run
```bash
uv run --no-project --with pytest --with sqlalchemy --with pydantic --with pyyaml --with docker --with celery --with redis --with httpx --with fastapi python -m pytest tests/unit/services/test_physics_validation.py tests/simple_geometry/test_regression_lane.py tests/simple_geometry/test_straight_pipe_mvp.py tests/simple_geometry/test_elbow_duct_mvp.py tests/simple_geometry/test_nozzle_mvp.py -q
```

Result: targeted unit + regression coverage passed

```bash
uv run --no-project --with sqlalchemy --with pydantic --with pyyaml --with docker --with celery --with redis --with httpx --with fastapi python scripts/run_simple_geometry_regression.py --producer-repo-root /Users/Zhuanz/Desktop/aircraft-cad-report --output-root workspace/simple_geometry_regression/20260329_physics_cleanup_lane
```

Result: real regression replay `3/3 passed`

## Runner-Side Mesh Validation Cleanup Status: Complete

This round brought mesh validation into the same service-owned pattern used by Step 5 generation and preflight. `RunnerService.run_mesh_validation()` is now a thin delegator, while `MeshValidationService` owns canonical report persistence, artifact-record upsert, outcome-event emission, and mesh QA state progression.

### What Was Integrated

**Mesh validation service-owned execution path**:
- `services/mesh_validation/service.py`
  - added `run_governed(...)` as the integrated mesh validation execution entry
  - mesh validation service now owns:
    - canonical `mesh_validation_report` persistence
    - mesh validation artifact DB upsert
    - outcome event emission (`mesh_validation_completed` / `mesh_validation_failed`)
    - state progression to `mesh_verified` or `needs_review`
  - repeated runs now rewrite the canonical report and reuse the same artifact record instead of appending obvious duplicates
  - report metadata now records canonical `mesh_validation_report` path
- `services/runner/service.py`
  - `run_mesh_validation()` now delegates to `MeshValidationService.run_governed(...)`
  - runner no longer re-implements mesh validation persistence, artifact creation, or state updates

**State-machine alignment for mesh QA outcomes**:
- `core/domain/enums.py`
  - added explicit mesh-validation-driven transitions so eligible cases can legally move:
    - `meshed` → `needs_review`
    - `mesh_verified` → `needs_review`
    - `case_generated` / `generated_with_warnings` / `ready_to_run` / `needs_review` → `mesh_verified`
  - this lets the normal mesh QA path stay state-machine-governed instead of relying on ad hoc status mutation

**Canonical API path cleanup**:
- `apps/api/routes/mesh_validation.py`
  - response `report_path` now resolves from the canonical artifact-store helper instead of reconstructing a drift-prone path from the case directory
- `core/storage/artifact_store.py`
  - added `get_mesh_validation_report_path(...)` so service and API can share one canonical location

### Files Modified This Round
- `apps/api/routes/mesh_validation.py`
- `core/domain/enums.py`
- `core/storage/artifact_store.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `services/mesh_validation/service.py`
- `services/runner/service.py`
- `tests/unit/services/test_mesh_validation.py`

### Decisions Made
- **Mesh validation now matches preflight’s boundary style**: service owns writes/events/state progression; runner remains a thin orchestration caller.
- **Outcome events are state-integrated in the normal path**: `mesh_validation_completed` / `mesh_validation_failed` are emitted from the mesh validation service outcome path instead of duplicated through runner-side governance helpers.
- **Artifact records are upserted, not append-only**: repeated mesh validation runs reuse the same canonical `mesh_validation_report` artifact record.
- **Mesh validation is the next cleanup template after preflight**: `numerics_validation` and `physics_validation` still use the older inline runner pattern, but mesh validation now follows the same stable service-owned target.

### Open Risks
- `numerics_validation`, `physics_validation`, and `objective_validation` still keep their governance/persistence/state logic inline in `RunnerService`, so runner-side QA consistency is not fully closed yet.
- Mesh validation uses the same small direct-assignment fallback for mock/non-ORM cases as preflight to preserve backward compatibility in lightweight tests; the real database path is state-machine-governed.
- There is still no dedicated API test file for the mesh validation route.

### Tests Run
```bash
uv run --no-project --with pytest --with fastapi --with sqlalchemy --with pydantic --with pyyaml --with httpx --with celery --with redis --with docker python -m pytest tests/unit/services/test_mesh_validation.py tests/unit/services/test_preflight.py tests/regression/test_artifact_schema.py -q
```

Result: `57 passed`

## Runner-Side Preflight Cleanup Status: Complete

This round brought runner-side preflight into the same service-owned pattern already used by Step 5 generation. `RunnerService.run_preflight()` is now a thin delegator, while `PreflightService` owns canonical report persistence, artifact-record upsert, outcome-event emission, and state progression.

### What Was Integrated

**Preflight service-owned execution path**:
- `services/preflight/service.py`
  - added `run_governed(...)` as the integrated preflight execution entry
  - preflight service now owns:
    - `preflight_report` canonical write to `ArtifactStore`
    - preflight artifact DB upsert
    - outcome event emission (`preflight_completed` / `preflight_failed`)
    - state progression to `preflight_passed` or `needs_review`
  - completion/failure outcome is no longer duplicated in `RunnerService`
  - report metadata now records canonical `preflight_report` path
- `services/runner/service.py`
  - `run_preflight()` now delegates to `PreflightService.run_governed(...)`
  - runner no longer re-implements preflight persistence, artifact creation, or state updates

**State-machine alignment for preflight outcomes**:
- `core/domain/enums.py`
  - added explicit preflight-driven transitions so canonical cases can legally move:
    - `case_generated` → `preflight_passed`
    - `case_generated` → `needs_review`
    - `generated_with_warnings` → `preflight_passed`
    - `generated_with_warnings` → `needs_review`
    - `ready_to_run` / `preflight_passed` → `needs_review`
  - this lets real preflight progression use `CaseStateMachine` instead of ad hoc status mutation in the normal path

**Canonical API path cleanup**:
- `apps/api/routes/preflight.py`
  - response `report_path` now resolves from the canonical artifact-store helper instead of reconstructing a potentially drifted relative path from the case directory

### Files Modified This Round
- `apps/api/routes/preflight.py`
- `core/domain/enums.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `services/preflight/service.py`
- `services/runner/service.py`
- `tests/unit/services/test_preflight.py`

### Decisions Made
- **Preflight now matches Step 5’s boundary style**: service owns writes/events/state progression; runner remains a thin orchestration caller.
- **Outcome events are state-integrated in the normal path**: `preflight_completed` / `preflight_failed` are now emitted from the preflight service outcome path rather than duplicated through runner-side governance helpers.
- **Artifact records are upserted, not append-only**: repeated preflight runs rewrite the canonical report and reuse the same `preflight_report` artifact record instead of creating obvious duplicates.
- **Preflight is the cleanup template for later QA stages**: `mesh_validation`, `numerics_validation`, and `physics_validation` still use the older inline runner pattern, but preflight now defines the stable target pattern for follow-up rounds.

### Open Risks
- `mesh_validation`, `numerics_validation`, `physics_validation`, and `objective_validation` still keep their governance/persistence/state logic inline in `RunnerService`, so runner-side QA consistency is not fully closed yet.
- Preflight uses a small direct-assignment fallback for mock/non-ORM cases to preserve backward compatibility in lightweight tests; the real database path is state-machine-governed.
- The preflight API route now returns the canonical store path, but there is still no dedicated API test file for that endpoint.

### Tests Run
```bash
uv run --no-project --with pytest --with fastapi --with sqlalchemy --with pydantic --with pyyaml --with httpx --with celery --with redis --with docker python -m pytest tests/unit/services/test_preflight.py tests/regression/test_artifact_schema.py -q
```

Result: `31 passed`

## Canonical Artifact Discovery + Step 5 Cleanup Status: Complete

This round tightened the planning-to-preflight artifact flow and removed the most obvious Step 5 route/service drift. Preflight no longer depends on callers hand-threading `physics_plan` and `case_manifest` paths in the normal path, and Step 5 case generation now has one clear owner for canonical persistence and governance side effects.

### What Was Integrated

**Canonical preflight discovery**:
- `services/preflight/service.py`
  - preflight now auto-resolves canonical `physics_plan` when no explicit path is provided
  - preflight now auto-resolves canonical `case_manifest` in the same way
  - preflight can also discover the canonical `geometry_intake_report` as contextual metadata
  - discovery order is explicit path → case-workspace canonical location → legacy `ArtifactStore` fallback
  - missing required canonical planning artifacts now produce blocking checks with clear failure messages instead of silently degrading to advisory metadata
- `core/storage/artifact_store.py`
  - added canonical path helpers for `physics_plan`, `case_manifest`, `geometry_intake_report`, and `preflight_report` so discovery logic can reuse stable locations instead of re-encoding string paths
- `services/case_planner/service.py`
  - `get_report_paths(...)` now exposes canonical `case_manifest.json` alongside the existing Step 5 planning/generation paths

**Step 5 responsibility cleanup**:
- `services/foam_case_generator/service.py`
  - case generation service now owns canonical Step 5 persistence for:
    - `openfoam_case`
    - `boundary_mapping_report`
    - `solver_readiness`
    - `case_generation_report`
    - `case_manifest`
  - service now owns the corresponding artifact-record upserts
  - service now emits the completion path and state transition for case generation, avoiding route-side duplicate governance
  - added canonical `case_manifest` emission so preflight has a stable downstream contract to discover
- `apps/api/routes/case_generator.py`
  - `/generate` is now a thin orchestration boundary again
  - route no longer duplicates service-owned governance events, canonical file writes, artifact creation, or case-state transitions
  - API response shape remains backward-compatible

### Files Modified This Round
- `apps/api/routes/case_generator.py`
- `core/storage/artifact_store.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `services/case_planner/service.py`
- `services/foam_case_generator/service.py`
- `services/preflight/service.py`
- `tests/test_api/test_case_generator.py`
- `tests/test_api/test_step5_persistence.py`
- `tests/unit/services/test_preflight.py`

### Decisions Made
- **Preflight treats missing planning artifacts as real blockers**: `physics_plan` and `case_manifest` are now required inputs to a runnable case, even when they are discovered canonically rather than passed explicitly.
- **Canonical case-workspace paths win over legacy artifact-store paths**: preflight prefers the standard Step 5 case workspace layout first, then falls back to `ArtifactStore` only for backward compatibility.
- **Step 5 generation service owns persistence/governance side effects**: the API route now delegates rather than re-performing writes and event emission.
- **`case_manifest` is part of the canonical Step 5 output set**: generation now emits it every time so preflight can consume a stable contract.

### Open Risks
- `RunnerService.run_preflight()` still has its own persistence/governance pattern, so the same route/service cleanup standard has not yet been applied to the runner-side QA services.
- Canonical discovery currently targets `physics_plan`, `case_manifest`, and `geometry_intake_report`; if more planning artifacts become required downstream, discovery policy should stay centralized rather than be reimplemented per service.
- `foam_case_generator` still copies the generated case tree into the canonical case workspace; that is correct for now, but later cleanup could remove the extra non-canonical build copy if we want less I/O drift.

### Tests Run
```bash
uv run --no-project --with pytest --with fastapi --with sqlalchemy --with pydantic --with pyyaml --with httpx --with celery --with redis --with docker python -m pytest tests/unit/services/test_preflight.py tests/test_api/test_case_generator.py tests/test_api/test_step5_persistence.py -q
```

Result: `30 passed`

## Geometry Intake Planning Integration Status: Complete

The previous round established the geometry intelligence intake contract. This round wired that contract into the real planning/orchestration path so `geometry_semantics`, `repair_plan`, `mesh_strategy`, `bc_strategy`, and `initial_field_priors` are now consumed as first-class planning inputs instead of sitting behind a standalone bundle validator.

### What Was Integrated

**Planning orchestration**:
- `services/case_planner/service.py`
  - added `plan_case_with_intake(...)` as the main Step 5 planning entry for orchestration
  - emits `planning_started/completed/failed` and `geometry_intake_started/completed/failed`
  - validates the intake bundle through `GeometryIntakeService`
  - persists canonical geometry-intake artifacts under `artifacts/geometry_intake/`
  - persists `case_plan.json` and `physics_plan.json`
  - advances `meshed` / `mesh_verified` → `planned` on success
  - blocks downstream planning on intake failure while preserving audit artifacts/events
- `apps/api/routes/case_generator.py`
  - `/plan` now calls the integrated planner path instead of the old thin wrapper
  - accepts optional `geometry_bundle_path` and `geometry_id`
  - `/generate` now accepts `planned` / `mesh_verified` states so the new planning path can continue forward cleanly

**Explicit downstream consumption**:
- `services/case_planner/schemas.py`
  - `CasePlan.geometry_planning_inputs` is now the typed carrier for:
    - `geometry_semantics`
    - `repair_plan`
    - `mesh_strategy`
    - `bc_strategy`
    - `initial_field_priors`
    - `geometry_intake_report`
- `services/case_planner/service.py`
  - `bc_strategy` now drives boundary-condition generation for planning when available
  - `mesh_strategy` and `repair_plan` are embedded into `mesh_inputs`
  - `physics_plan` is now emitted directly from the integrated planning path
- `services/foam_case_generator/writers/fields.py`
  - consumes `initial_field_priors` for `internalField` initialization
- `services/foam_case_generator/boundary/mapper.py`
  - added basic `farfield` / `interface` boundary-role defaults so intake-driven plans remain writable downstream

### Files Modified This Round
- `apps/api/routes/case_generator.py`
- `docs/CFD_HARNESS_AGENT_HANDOFF.md`
- `services/case_planner/schemas.py`
- `services/case_planner/service.py`
- `services/foam_case_generator/boundary/mapper.py`
- `services/foam_case_generator/writers/fields.py`
- `services/geometry_intake/config.py`
- `tests/test_api/test_case_generator.py`

### Decisions Made
- **No new case-state node for intake**: intake remains an auditable governed sub-step inside planning rather than a separate top-level state-machine status.
- **Planning failure is recoverable**: invalid intake emits failure events and persists `geometry_intake_report`, but leaves the case in its pre-planning state instead of forcing `failed`.
- **Canonical Step 5 persistence stays case-local**: integrated planning artifacts now live under the case workspace (`artifacts/case_generation/`, `artifacts/geometry_intake/`) to stay compatible with existing Step 5 readers.
- **Geometry ID resolution is explicit but backward-compatible**: planner resolves `geometry_id` from request → case metadata → bundle inference → fallback so older fixtures do not break immediately.

### Open Risks
- `physics_plan` is now produced in Step 5, but the preflight API still requires an explicit path instead of auto-resolving the canonical planning artifact.
- `bc_strategy` to mesh patch mapping is still heuristic when bundle boundary names do not line up exactly with Step 4 patch names.
- Step 5 generation still has some legacy duplicate event/artifact handling in the route/service split; the new planning path is integrated, but generation cleanup is still pending.

### Tests Run
```bash
uv run --no-project --with pytest --with fastapi --with sqlalchemy --with pydantic --with pyyaml --with httpx --with celery --with redis --with docker python -m pytest tests/test_api/test_case_generator.py tests/case_planner/test_case_planner_service.py tests/test_api/test_step5_persistence.py tests/unit/services/test_geometry_intake.py tests/unit/services/test_preflight.py -q
```

Result: `35 passed`

## H2.2 (Numerics QA Skeleton) Status: Complete

H2.2 was completed this round — the numerics validation service is the post-solver QA gate. `exit_code=0` no longer directly implies `numerically_valid`. The gate consumes `RuntimeStatus` + `ResidualSummary` from `RuntimeMonitor`, runs structured checks, and routes: `RUNNING → numerically_valid` (pass) or `RUNNING → needs_review` (fail, recoverable).

### What Was Built

**Numerics validation schemas** (`services/numerics_validation/schemas.py`):
- `NumericsValidationStatus` enum: `PASSED`, `WARNING`, `FAILED`
- `ConvergenceMetrics`: convergence_hint, all_fields_converged, field lists
- `RuntimeSignalMetrics`: solver_started, solver_completed, diverged, timeout, startup_status, errors, warnings
- `NumericsQualityThresholds`: max_final_residual=1e-4, max_initial_residual=1e6, warn_final_residual=1e-3
- `NumericsCheckResult`: check_id, status, message, severity
- `NumericsValidationSummary`: total_checks, passed, warnings, failures
- `NumericsValidationReport`: full report with checks, metrics, thresholds, residual fields

**Numerics validation config** (`services/numerics_validation/config.py`):
- `NumericsValidationConfig`: thresholds + `allow_partial_convergence` + `allow_recovered_divergence`

**Numerics validation service** (`services/numerics_validation/service.py`):
- `NumericsValidationService.run()`: accepts case_id, case_status, session_id, runtime_status, residual_summary
- 6 check methods: `_check_solver_started`, `_check_solver_completed`, `_check_divergence`, `_check_timeout`, `_run_convergence_checks`, `_run_threshold_checks`
- Convergence check passes when `all_fields_converged=True` OR `convergence_hint="converged"`
- Threshold check passes when all field final residuals < `warn_final_residual`
- Returns `can_proceed=False` with `blocking_failures>0` on any FAILED check

**Artifact store** (`core/storage/artifact_store.py`):
- `save_numerics_validation_report(case_id, data)`: saves to `case_{id}/numerics_validation/numerics_validation_report.json`
- `load_numerics_validation_report(case_id, model_class)`: loads from same path

**Governance** (`core/persistence/governance.py`):
- Added `numerics_validation` step mapping: `NUMERICS_VALIDATION_STARTED/COMPLETED/FAILED` events

**Runner integration** (`services/runner/service.py`):
- New `run_numerics_validation()` method (~90 lines): governance events → service.run() → filesystem persist → DB artifact record → state transition
- Modified `run_solver()` success path: after `RunStatus.SUCCESS`, calls `run_numerics_validation()` before emitting completion
- On pass: transitions case to `NUMERICALLY_VALID`
- On fail: transitions case to `NEEDS_REVIEW` (recoverable, NOT FAILED)

**State machine** (`core/domain/enums.py`):
- `NUMERICALLY_VALID` added as target from `RUNNING`: `RUNNING.value: [..., cls.NUMERICALLY_VALID.value, ...]`
- Fixed duplicate `NUMERICS_VALIDATION_STARTED/COMPLETED/FAILED` entries (removed lines 259-261)

**Tests** (`tests/unit/services/test_numerics_validation.py`):
- 16 tests covering: schema validation, service pass/fail/warn/edge paths, artifact store persistence, runner integration with state transitions

### Files Created
- `services/numerics_validation/__init__.py`
- `services/numerics_validation/schemas.py`
- `services/numerics_validation/config.py`
- `services/numerics_validation/service.py`
- `tests/unit/services/test_numerics_validation.py`

### Files Modified
- `core/domain/enums.py` — fixed duplicate enum entries; added NUMERICALLY_VALID to RUNNING transitions
- `core/storage/artifact_store.py` — added save/load_numerics_validation_report methods
- `core/persistence/governance.py` — added numerics_validation step mapping
- `services/runner/service.py` — added run_numerics_validation() method + integrated into run_solver() success path

## H3.1 (Physics QA Skeleton) Status: Complete

H3.1 was completed this round — the physics validation service is the post-numerics QA gate. `numerically_valid` no longer directly implies `physically_valid`. The gate consumes `RuntimeStatus` + `ResidualSummary` + optional `forces_summary`, runs physical plausibility checks, and routes: `numerically_valid → physically_valid` (pass) or `numerically_valid → needs_review` (fail, recoverable).

### What Was Built

**Physics validation schemas** (`services/physics_validation/schemas.py`):
- `PhysicsValidationStatus` enum: `PASSED`, `WARNING`, `FAILED`
- `MassBalanceMetrics`: net_mass_flow_inlet/outlet, mass_imbalance_ratio, continuity_residual, continuity_converged
- `ForceCoefficientMetrics`: Cd/Cl/Cm with final/avg/max/min, reference values
- `BoundaryConsistencyMetrics`: inlet/outlet/wall/symmetry violations, all_bc_consistent
- `NonPhysicalMarkerMetrics`: negative_density_cells, supersonic_velocity_cells, NaN_fields, k_below_min, epsilon_above_max, velocity_magnitude_max
- `PhysicsValidationThresholds`: max_mass_imbalance=0.01, warn_mass_imbalance=0.005, max_Cd=10, max_velocity=200m/s, etc.
- `PhysicsCheckResult`: check_id, title, status, message, details, severity (blocking/advisory)
- `PhysicsValidationSummary`: total_checks, passed, warnings, failed
- `PhysicsValidationReport`: full report with checks, all metric containers, thresholds

**Physics validation config** (`services/physics_validation/config.py`):
- `PhysicsValidationConfig`: thresholds + `allow_conditional_pass` + `allow_coefficient_warnings`

**Physics validation service** (`services/physics_validation/service.py`):
- `PhysicsValidationService.run()`: accepts case_id, case_status, session_id, runtime_status, residual_summary, forces_summary
- 7 check methods: `_check_mass_balance`, `_check_force_coefficients`, `_check_non_physical_markers`, `_check_turbulence_sanity`, `_check_velocity_sanity`, `_check_boundary_consistency`, `_check_residual_quality`
- Mass balance check: fails if imbalance > 1%, warns if > 0.5%
- Force coefficient check: Cd/Cl/Cm range validation + convergence drift detection
- Non-physical check: fails on negative density, negative pressure, supersonic cells, NaN fields
- Turbulence check: warns on k below floor or epsilon above ceiling
- Velocity check: fails if v_max > 200 m/s, warns if suggests compressibility
- Boundary check: advisory warning on BC inconsistencies
- Returns `can_proceed=False` with `blocking_failures>0` only for FAILED blocking checks

**Artifact store** (`core/storage/artifact_store.py`):
- `save_physics_validation_report(case_id, data)`: saves to `case_{id}/physics_validation/physics_validation_report.json`
- `load_physics_validation_report(case_id, model_class)`: loads from same path

**Governance** (`core/persistence/governance.py`):
- Added `physics_validation` step mapping: `PHYSICS_VALIDATION_STARTED/COMPLETED/FAILED` events

**Runner integration** (`services/runner/service.py`):
- New `run_physics_validation()` method (~130 lines): governance events → service.run() → filesystem persist → DB artifact record → state transition
- Modified `run_solver()` success path: after numerics validation passes (case → `NUMERICALLY_VALID`), calls `run_physics_validation()`
- On physics pass: final event emitted with `physics_can_proceed` metadata; state remains `physically_valid` (set inside `run_physics_validation()`)
- On physics fail: transitions case to `NEEDS_REVIEW` (recoverable, NOT FAILED)
- On numerics fail: emits partial completion and transitions to `NEEDS_REVIEW`

**Tests** (`tests/unit/services/test_physics_validation.py`):
- 22 tests covering: schema validation, service pass/fail/warn/edge paths, artifact store persistence, runner integration with state transitions (`physically_valid` on pass, `needs_review` on fail)

### Files Created
- `services/physics_validation/__init__.py`
- `services/physics_validation/schemas.py`
- `services/physics_validation/config.py`
- `services/physics_validation/service.py`
- `tests/unit/services/test_physics_validation.py`

### Files Modified
- `core/storage/artifact_store.py` — added save/load_physics_validation_report methods
- `core/persistence/governance.py` — added physics_validation step mapping
- `services/runner/service.py` — added run_physics_validation() method + integrated into run_solver() success path + fixed CaseStatus import in physics validation inner try block

## H1 (Preflight Foundation) Status: Complete

H1 was completed in prior rounds and remains fully functional. All H1 correctness fixes are documented in the prior handoff section. Preflight is wired into `RunnerService.run_solver()` and the preflight API endpoint is live.

## H2.1 (Mesh Validation Service Skeleton) Status: Complete

H2.1 was completed in the previous round — the `MeshValidationService`, schemas, governance events, artifact persistence, and API endpoint were all built.

## H2.2 (Mesh Validation Gate Integration) Status: Complete

H2.2 was completed in the previous round — mesh validation is wired into `run_solver()` and `run_full()` as an explicit gate. Solver execution is blocked unless mesh validation passes or is explicitly bypassed.

## H2.3: Orchestrator-Level State Enforcement — Completed This Round

MESH_VERIFIED is now a formal orchestrator-level pre-solver state enforced by both the state machine and the runner's orchestrator pre-check in `run_solver()`.

### What Was Integrated

**State machine update** (`core/domain/enums.py` line 61):
- Added `READY_TO_RUN`, `RUNNING` to `MESH_VERIFIED` valid transitions
- `MESH_VERIFIED` can now transition to: `PLANNED`, `CASE_GENERATED`, `MESHED`, `READY_TO_RUN`, `RUNNING`, `FAILED`
- This reflects that `MESH_VERIFIED` is a proper pre-solver checkpoint that can proceed directly to `RUNNING`

**Orchestrator pre-check in `run_solver()`** (`services/runner/service.py`):
- Added explicit whitelist of valid pre-solver states: `READY_TO_RUN`, `PREFLIGHT_PASSED`, `MESH_VERIFIED`, `CASE_GENERATED`, `GENERATED_WITH_WARNINGS`
- States NOT in the whitelist AND not directly transitionable to `RUNNING` are blocked with a descriptive error
- Explicitly blocks `NEEDS_REVIEW` and terminal states at the orchestrator level (not just inside gates)
- Uses `str(case_obj.status)` conversion to handle mock/test scenarios safely
- `is_terminal()` only called after confirmed `CaseStatus` enum conversion

**Test updates** (`tests/unit/services/test_mesh_validation.py`):
- `test_run_solver_blocks_when_mesh_validation_fails`: Changed `mock_case.status = "meshed"` → `"mesh_verified"` (correct pre-solver state for testing mesh validation gate)
- `test_run_solver_continues_when_mesh_validation_passes`: Changed `mock_case.status = "meshed"` → `"mesh_verified"`
- `test_run_solver_skips_mesh_validation_when_requested`: Added proper `mock_case` setup with `status = "mesh_verified"` (was missing entirely)
- `test_run_full_skips_mesh_validation_when_requested`: Added proper `mock_db` + `mock_case` setup (was using plain `MagicMock()`)

## Files Changed

- `core/domain/enums.py` — Added `READY_TO_RUN` and `RUNNING` to `MESH_VERIFIED` valid transitions (line 61)
- `services/runner/service.py` — Replaced `can_transition_to(RUNNING)` check with whitelist-based orchestrator pre-check; added `VALID_PRE_SOLVER_STATES` set; explicit `NEEDS_REVIEW` and terminal state blocks; safe `str()` conversion for `case_obj.status`
- `tests/unit/services/test_mesh_validation.py` — Updated 3 tests to use `mesh_verified` status; added missing mock_case setup to 2 tests

## Decisions Made

- **Whitelist over `can_transition_to(RUNNING)`**: The state machine doesn't encode the full pre-solver workflow path (e.g., `MESH_VERIFIED` → `PLANNED` → `CASE_GENERATED` → `RUNNING` is multi-step). Using a whitelist of known good pre-solver states is clearer and more maintainable.
- **`MESH_VERIFIED → RUNNING` in state machine**: Added even though it creates an anomalous skip path (bypasses `READY_TO_RUN`/`PREFLIGHT_PASSED`). This is acceptable because: (a) `MESH_VERIFIED` implies mesh has passed QA, and (b) the runner gates (`skip_preflight`, `skip_mesh_validation`) still enforce the full pipeline for direct `RUNNING` invocations.
- **`meshed` status is NOT a valid pre-solver state**: Tests that used `status = "meshed"` have been corrected to `status = "mesh_verified"`. A case in `meshed` state has NOT passed mesh validation and should not proceed to solver.

## Open Risks

- **`docker` module not installed in test/dev environment**: `RunnerService` import fails without `sys.modules` mocking in runner integration tests. Not a production issue.
- **No FastAPI TestClient integration test for mesh_validation endpoint**: The router was not exercised via FastAPI TestClient.
- **Artifact path resolution**: `ArtifactStore` base path and `CasePlannerService.get_report_paths()` foam_case_dir must be aligned.

## Tests Run
```
121 passed — all unit tests excluding pre-existing failures
  22 physics validation tests: tests/unit/services/test_physics_validation.py (22)
  16 numerics validation tests: tests/unit/services/test_numerics_validation.py (16)
  46 harness tests: tests/unit/services/test_preflight.py (21) + test_mesh_validation.py (25)
  3 pre-existing failures: test_cache.py (core.utils missing), test_runner.py (docker module)
```

## Pre-existing Blockers

- `docker` package not installed: blocks direct import of `RunnerService` in unit tests without `sys.modules` mocking.
- `core` module has no `utils` attribute: `test_cache.py` fails because `core.utils` is imported but doesn't exist.
- No FastAPI TestClient integration test for the `mesh_validation` router endpoint.

## H3.2: Postprocessor forceCoeffs Integration — Completed This Round

`forces_summary={}` placeholder has been replaced with real `RuntimeMonitor.parse_forces_summary()` output wired into `run_physics_validation()`.

### What Was Built

**Token-based forceCoeffs parser** (`services/runner/monitor.py`):
- `parse_forces_summary(log_content: str) -> Dict[str, Any]`: extracts Cd, Cl, Cm from OpenFOAM `forceCoeffs` ASCII output embedded in solver logs
- Format detection by token count (not regex): n=3 (simple), n=6 (pressure+viscous), n=7 (forces+coeffs), n=9 (full), n=10 (forces+moments+coeffs)
- Parses data lines by checking if first token is float-parseable (time step), skipping header lines
- Returns `{}` when no forceCoeffs data found (distinct from "found zero data")
- Computes Cd/Cl/Cm final values, averages, max, min across all time steps

**Runner integration** (`services/runner/service.py`):
- After `analyze_log()`, calls `self.monitor.parse_forces_summary(log_content)` to get real forces data
- Passes `forces_summary=forces_dict` to `run_physics_validation()` (was `forces_summary={}`)
- Forces summary also stored in DB artifact record metadata

**Tests** (`tests/unit/services/test_monitor.py`):
- 8 tests covering: empty/no data, final values extraction, simple format (3-coeff), averages across time steps, unparseable format, multiple blocks, empty log, header skipping

### Files Changed
- `services/runner/monitor.py` — added `parse_forces_summary()` method (~100 lines)
- `services/runner/service.py` — replaced `forces_summary={}` with `forces_summary=forces_dict` in `run_physics_validation()` call
- `tests/unit/services/test_monitor.py` — created with 8 tests for `parse_forces_summary()`

### Tests Run
```
8/8 monitor tests: tests/unit/services/test_monitor.py (8) — ALL PASSED
Full suite: 129 passed, 15 skipped, 3 pre-existing failures (docker module, core.utils)
```

## H3.3: Objective Validation QA Skeleton — Completed This Round

`physically_valid` no longer directly implies mission complete. The objective validation service is the post-physics QA gate that validates task-specific business/engineering objectives. It routes: `physically_valid → reviewed` (all blocking objectives met) or `physically_valid → needs_review` (objectives not met or spec absent).

### What Was Built

**Objective validation schemas** (`services/objective_validation/schemas.py`):
- `ObjectiveValidationStatus` enum: `PASSED`, `WARNING`, `FAILED`
- `ObjectiveSpec`: objective_id, metric_name, target_value/min/max, operator (LE/GE/EQ/ABS_LT/IN_RANGE), blocking flag, tolerance, weight
- `ObjectiveMetricValue`: extracted metric with source tracking
- `ObjectiveMetrics`: Cd/Cl/Cm/Cd_final/Cl_final/Cm_final, mass_flow_inlet/outlet, net_mass_flow, inlet_velocity
- `ObjectiveValidationThresholds`: relative/absolute tolerance, convergence_tolerance, allow_advisory_objectives, missing_objective_spec_verbosity
- `ObjectiveCheckResult`: check_id, objective_id, status, message, actual_value, target_value, deviation, severity (blocking/advisory)
- `ObjectiveValidationSummary`: total_checks, passed, warnings, failed
- `ObjectiveValidationReport`: full report with checks, objectives_spec, extracted_metrics, missing_objective_spec flag

**Objective validation config** (`services/objective_validation/config.py`):
- `ObjectiveValidationConfig`: thresholds + `objectives` (explicit spec list) + `allow_missing_spec` (advisory vs blocking when no spec) + `allow_partial_pass` (advisory vs blocking for partial failure)

**Objective validation service** (`services/objective_validation/service.py`):
- `ObjectiveValidationService.run()`: accepts case_id, case_status, session_id, forces_summary, physics_report, numerics_report, objective_specs
- 3 check paths: objective spec present → per-objective checks; spec absent + allow_missing_spec=True → advisory WARNING; spec absent + allow_missing_spec=False → blocking FAILURE
- Supports operators: LE (<=), GE (>=), EQ (==), ABS_LT (convergence to target), IN_RANGE (within [min,max])
- Missing metric in data → WARNING (advisory, metric unavailable is not blocking failure)
- Blocking objective fail → can_proceed=False; Advisory fail → can_proceed=True
- Objective spec can be passed explicitly OR extracted from physics_report metadata

**Governance** (`core/persistence/governance.py`):
- Added `objective_validation` step mapping: `OBJECTIVE_VALIDATION_STARTED/COMPLETED/FAILED` events (were already defined in EventType enum)

**Artifact store** (`core/storage/artifact_store.py`):
- `save_objective_validation_report(case_id, data)`: saves to `case_{id}/objective_validation/objective_validation_report.json`
- `load_objective_validation_report(case_id, model_class)`: loads from same path

**Runner integration** (`services/runner/service.py`):
- New `run_objective_validation()` method (~130 lines): governance events → service.run() → filesystem persist → DB artifact record → state transition to `reviewed` (pass) or `needs_review` (fail)
- Modified `run_solver()` success path: after physics passes (state → `physically_valid`), calls `run_objective_validation()` before emitting final solver completion event
- On objective pass: transitions case to `REVIEWED`, emits completion with `objective_can_proceed` metadata
- On objective fail: transitions case to `NEEDS_REVIEW` (recoverable, not FAILED)
- On physics fail: emits partial completion and transitions to `needs_review` (preserved original behavior)
- On numerics fail: emits partial completion and transitions to `needs_review` (preserved)

**Tests** (`tests/unit/services/test_objective_validation.py`):
- 22 tests covering: schema validation, pass path (all objectives met), fail path (blocking objective missed), advisory fail (non-blocking missed), missing spec advisory, missing spec blocking, missing metric warning, IN_RANGE operator, ABS_LT operator, config-based objectives, edge cases

### Files Created
- `services/objective_validation/__init__.py`
- `services/objective_validation/schemas.py`
- `services/objective_validation/config.py`
- `services/objective_validation/service.py`
- `tests/unit/services/test_objective_validation.py`

### Files Modified
- `core/persistence/governance.py` — added `objective_validation` step mapping
- `core/storage/artifact_store.py` — added save/load_objective_validation_report methods
- `services/runner/service.py` — added run_objective_validation() method + integrated into run_solver() success path + added partial completion for physics fail path

### Tests Run
```
22/22 objective validation tests: tests/unit/services/test_objective_validation.py (22) — ALL PASSED
Full suite: 151 passed, 15 skipped, 3 pre-existing failures (docker module, core.utils)
```

### Decisions Made
- **No new state added**: `REVIEWED` already exists in `PHYSICALLY_VALID` valid transitions. Objective validation sets state to `REVIEWED` directly on pass.
- **`allow_missing_spec=True` default**: Missing objective spec is advisory WARNING by default (not blocking). This prevents the gate from blocking on cases without explicit objective specs while still recording the absence.
- **Cd/Cd_final fallback**: `_get_metric_value()` falls back from `Cd` → `Cd_final` when extracting from forces_summary, since forceCoeffs output typically uses `Cd_final`.
- **Advisory vs blocking for non-blocking objectives**: Non-blocking objective failures return WARNING status (advisory), not FAILED. `blocking_failures` only counts FAILED+blocking.

## Python Compatibility Hardening: Complete

This round removed the `target_is_directory=True` argument from the `latest` symlink creation in `SimpleGeometryRegressionLane._update_latest_symlink()`, making it compatible with Python 3.11+ (the project's declared minimum version).

**Before:** `latest_link.symlink_to(run_root.name, target_is_directory=True)` — only works on Python 3.12+

**After:** `latest_link.symlink_to(run_root.name)` — works on Python 3.11+ (the OS resolves directory symlinks correctly without the argument; `target_is_directory` was removed in Python 3.13)

**Files Modified:**
- `services/simple_geometry/regression_lane.py`

**Tests Run:**
```bash
.venv/bin/python -m pytest tests/simple_geometry/ -v
# → 52 passed
```

## Operator Identity Provider Deployment: Complete

This round added deployment documentation and an `.env.example` entry for the operator identity provider seam, so teams can configure it without reading source code.

### What Was Added

**`.env.example`** (project root):
- Added an **Operator Identity Provider** section with:
  - Clear mode descriptions (`gateway_headers` / `request_state_json` / `disabled`)
  - All six gateway header names with default values
  - `CFD_AI_OPERATOR_IDENTITY_PROVIDER_MODE` with default `gateway_headers`
  - `CFD_AI_OPERATOR_IDENTITY_GATEWAY_DEFAULT_SOURCE` and `CFD_AI_OPERATOR_IDENTITY_GATEWAY_DEFAULT_METHOD`
  - Structured context settings for `request_state_json`
  - Inline comments explaining this is NOT an auth system

**`configs/settings.py`** (unchanged — already correctly structured):
- `operator_identity_provider_mode` — mode selector
- `operator_identity_gateway_*_header` — five configurable header names
- `operator_identity_gateway_default_source` / `operator_identity_gateway_default_method` — fallback values
- `operator_identity_request_state_json_*` — structured upstream context header / state-key / identity-key configuration

### How the Seam Works

**`gateway_headers` mode (default):**

```
Upstream gateway / identity-aware proxy
  └── sets X-Authenticated-User-Id, X-Authenticated-Display-Name,
      X-Authenticated-Identifier, X-Authenticated-Identity-Source,
      X-Authenticated-Auth-Method headers on the forwarded request
  └── API reads these headers via app-level middleware
  └── Middleware populates request.state.trusted_operator_identity
  └── Route handlers read it via get_trusted_operator_identity()
  └── Provenance record written into governed approval artifacts
```

The API **trusts** whatever the upstream gateway provides in these headers. No signature verification or token validation is performed at the API level. Identity is used only for audit/provenance in governed approval flows — it is not an access control mechanism.

**`request_state_json` mode:**

```
Upstream gateway / session middleware
  └── sets one structured context envelope
      (for example X-Authenticated-Context-Json)
  └── app-level provider parses the JSON envelope
  └── extracts operator_identity from the configured payload key
  └── middleware populates request.state.trusted_operator_identity
  └── route handlers read the normalized trusted identity
  └── governed approval artifacts persist structured provenance
```

This mode is closer to a real gateway/session handoff than `gateway_headers` because a structured context object can carry richer provenance metadata in one header.

### Gateway / Session Adapter Example

**When to use `request_state_json` over `gateway_headers`:**

- Frontend or SPA authenticates users and maintains a session; it should forward the operator's identity context as one structured JSON object rather than five separate headers
- Staging environments where a session manager (not a full auth proxy) injects operator context
- Any context where the session/gateway already holds a structured identity object that can be serialized to JSON

**Recommended identity envelope shape:**

```json
{
  "operator_identity": {
    "user_id": "operator-42",
    "display_name": "Jane Engineer",
    "identifier": "jane@company.com",
    "source": "company-idp",
    "method": "session-oidc-claims",
    "metadata": {
      "roles": ["cfd_operator"],
      "session_id": "sess-abc123",
      "tenant": "staging"
    }
  }
}
```

**Minimal envelope (only `user_id` required):**

```json
{
  "operator_identity": {
    "user_id": "operator-42"
  }
}
```

When `source` and `method` are absent, the provider fills in the configured defaults:
- `source` → `gateway_session_context` (configurable via `CFD_AI_OPERATOR_IDENTITY_REQUEST_STATE_JSON_DEFAULT_SOURCE`)
- `method` → `request_state_json_provider` (configurable via `CFD_AI_OPERATOR_IDENTITY_REQUEST_STATE_JSON_DEFAULT_METHOD`)

**How a frontend gateway or session middleware sets this:**

The API reads the envelope from the `X-Authenticated-Context-Json` HTTP header (default). The gateway/session layer should:

```python
# Example: your session middleware or proxy layer sets this header
# before forwarding to the CFD API
envelope = {
    "operator_identity": {
        "user_id": session["user_id"],
        "display_name": session.get("display_name"),
        "identifier": session.get("email"),
        "source": "company-idp",
        "method": "session-oidc-claims",
        "metadata": {
            "session_id": session["session_id"],
        }
    }
}
response = requests.post(
    "http://cfd-api:8000/api/v1/cases/123/operator-approval",
    headers={
        "X-Authenticated-Context-Json": json.dumps(envelope),
        "Content-Type": "application/json",
    },
    json={...}
)
```

The API middleware reads this header, parses the JSON, extracts `operator_identity`, normalizes it into `OperatorIdentityProvenance`, and stores it in `request.state.trusted_operator_identity` for use in governed approval artifacts.

**`disabled` mode:**
- App-level middleware returns `None` for all identity lookups
- Route-level header parsing and manual structured body fields still work as fallbacks
- Use `disabled` when deploying behind a gateway that does not propagate identity headers

### Governance Integration Points

The table below maps each integration seam to its role in the provenance governance chain and the audit risk it mitigates.

| Integration Point | Role in Provenance Governance | Audit Risk Mitigated |
|-------------------|------------------------------|----------------------|
| `X-Authenticated-Context-Json` header | Carries the structured identity envelope from gateway/session layer to API | Without structured identity, approval artifacts have no auditable operator identity |
| `request.state.gateway_identity_context` | API reads structured context JSON from request state (pre-populated by middleware) | Prevents reliance on unparsed raw headers or ambiguous request parameters |
| `operator_identity` sub-object in JSON envelope | Contains canonical identity fields: `user_id`, `display_name`, `identifier`, `source`, `method` | Ensures identity fields are formally named and not mixed with unrelated context data |
| `request.state.trusted_operator_identity` | Normalized `OperatorIdentityProvenance` read by governed route handlers | Provides a single authoritative source of operator identity across all governance routes |
| Route-level header fallback (`X-Operator-User-Id` etc.) | Works when app-level provider is `disabled` or upstream does not send structured context | Maintains auditability even when gateway does not support structured identity propagation |
| `POST /api/v1/cases/{id}/operator-approval` | Reads `trusted_operator_identity` and writes governed approval record | Without this step, approval decisions have no traceable operator attribution |
| `OperatorApprovalDecision` artifact | Persisted structured record: `acknowledged_by`, `operator_identity`, `acknowledged_at`, `stage` | Post-hoc traceability for who acknowledged what decision at which pipeline stage |

### Data Flow

```mermaid
flowchart TD
    GW["Gateway / Session Layer<br/>(nginx, auth proxy, frontend session)"]
    API["CFD-AI Workbench API"]
    SVC["Governed Services<br/>(Runner, CasePlanner)"]
    ART["Governed Artifacts<br/>(approval, workflow records)"]

    GW -->|"X-Authenticated-Context-Json:<br/>{&quot;operator_identity&quot;: {}}"| GW_IN[Middleware:<br/>parse JSON envelope]
    GW_IN -->|"request.state.<br/>gateway_identity_context"| MID[App-level<br/>identity provider]
    MID -->|"normalize &rarr;<br/>OperatorIdentityProvenance"| RS["request.state.<br/>trusted_operator_identity"]

    GW -->|"X-Operator-User-Id<br/>X-Operator-Display-Name<br/>..."| FALL[Route-level<br/>header fallback]
    FALL -->|"normalize"| RS

    RS -->|get_trusted_operator_identity()| ROUTES["Route handlers<br/>/operator-approval<br/>/intervention-workflow"]
    ROUTES -->|"write with<br/>trusted_operator_identity"| ART
    ROUTES -->|"governed service calls<br/>(trusted_operator_identity param)"| SVC
    SVC -->|"persist provenance<br/>in artifact metadata"| ART

    style GW fill:#e1f5fe
    style API fill:#f3e5f5
    style ART fill:#e8f5e9
    style RS fill:#fff8e1
```

### What the Seam Is NOT

The operator identity provider is **NOT**:

- An authentication or authorization system — it does not validate credentials, check permissions, or enforce access control
- A user management system — no users are stored or managed
- A security boundary — the API trusts upstream gateway headers unconditionally; deployment must ensure untrusted traffic never reaches the API without going through a gateway that sets these headers

### Files Added/Modified

- `.env.example` (added operator identity provider section)

## Demo Asset Packaging: Complete

This round created `docs/CFD_PROJECT_DEMO_ASSETS.md` — a presentation-ready asset layer for project kickoffs and stage reviews.

### What Was Created

**`docs/CFD_PROJECT_DEMO_ASSETS.md`** — a clean, presentation-oriented document (not a dev log) that organizes existing project evidence into a directly demonstratable package:

- **Project status at a glance** — 6/6 green, real Docker, ~51 seconds, all QA gates passed
- **Three problem → architecture answer table** — geometry gap / governance gap / LLM misuse
- **Three-layer architecture diagram** — Geometry SDK → Runtime Harness → LLM Advisory Layer
- **6-fixture results table** — all 6 fixtures with flow regime, outer domain owner, and per-gate status
- **Single-case Mermaid flow diagram** — bundle → intake → planning → generation → solver → QA → intervention → approval → workflow API
- **Intervention governance chain diagram** — artifact → policy → recovery → approval → workflow API, with explicit "what it does NOT do" per step
- **Demo script with suggested presentation order** — 8 segments, 20 minutes total
- **Visual asset checklist** — categorized table of confirmed available evidence vs. screenshots/diagrams still needed:
  - Screenshots needed: regression terminal output, `baseline_info.json`, OpenFOAM case tree, `checkMesh` log, residual plot, velocity slice
  - Diagrams needed: bundle contract flow, QA state machine, operator identity seam
- **Technical boundaries page** — explicit "what this is NOT" to prevent overclaiming
- **Key evidence paths** — annotated file tree showing exactly where to find each artifact type

**Three-document structure now:**

| Document | Purpose |
|---------|---------|
| `CFD_PROJECT_DEMO_ASSETS.md` | **Presentation layer** — ready for stakeholder demo, project kickoff, stage review |
| `CFD_PROJECT_DEMO_REPORT.md` | **Narrative layer** — problem framing, technical rationale, staged roadmap |
| `CFD_HARNESS_AGENT_HANDOFF.md` | **Implementation log** — what was built, what was hardened, what risks remain |

### Files Added

- `docs/CFD_PROJECT_DEMO_ASSETS.md` (new)

## Presentation Finalization: Complete

This round (Round 11) created `docs/CFD_PROJECT_PRESENTATION_FINALIZATION.md` — the final "ready to present" checklist and layout guide for formal PPT/Keynote/飞书汇报.

### What Was Created

**`docs/CFD_PROJECT_PRESENTATION_FINALIZATION.md`** — organizes the existing 10-page presentation script, auto-generated visual assets, and manual screenshot requirements into a single go-to-present checklist:

- **Page sequence table** — all 10 pages with full title and abbreviated title
- **Per-page image guidance** — which pages use auto-generated assets vs. require manual screenshots
- **2-3 required manual screenshots**:
  1. Real terminal baseline output (Section 4 — the "credibility anchor" of the entire presentation)
  2. ParaView high-res flow field render (Section 5 — proves physically meaningful field solutions, not just logs)
  3. checkMesh terminal output / Case tree / JSON viewer screenshot (three-way choice, checkMesh recommended)
- **Unified visual style guide** — color palette, conclusion sentence format (`> 结论句` in gray at page bottom), image layout rules
- **Mermaid page sequence diagram** — visual map of the 10-page flow
- **Pre-meeting checklist** — 4 categories: content completeness, asset readiness, fact-checking, advisory-only boundary confirmation

### Visual Asset Map

```
docs/demo_assets/
├── generated/                        ← auto-generated (ready to use)
│   ├── baseline_terminal_summary.png  ← Section 4 backup (prefer real terminal screenshot)
│   ├── checkmesh_quality_summary.png  ← Section 5
│   ├── residual_convergence.png        ← Section 5
│   └── velocity_slice.png              ← Section 5
└── manual/                            ← must be captured manually
    ├── terminal_baseline_real.png     ← Section 4 REQUIRED
    ├── paraview_bluff_body_wake.png   ← Section 5 recommended
    └── checkmesh_terminal.png          ← Section 5 recommended (3-way choice)
```

### Three Key Messages to Land

1. **第4页（Baseline）**: "这不是单案例 lucky run，而是6/6 green的可重放baseline"
2. **第5页（物理证据）**: "系统不仅生成文件，还产生了可解释的仿真结果"
3. **第7页（治理）**: "AI只在advisory层，不越权执行physics-critical操作"

### Files Added

- `docs/CFD_PROJECT_PRESENTATION_FINALIZATION.md` (new)

## Presentation Refinement: Complete (Round 12)

This round addressed three presentation-level gaps identified in the Opus 4.6 review, moving the demo package from "conditionally ready to present" to "ready to present."

### Gap 1: Resource Requirements / Milestone Estimate (3–6 months)

**Where:** `CFD_PROJECT_DEMO_REPORT.md` Section 9 (资源需求与里程碑规划) + `CFD_PROJECT_DEMO_SLIDES.md` Page 9 (第9页：下一阶段规划)

**What was added:**
- Lightweight milestone table with three horizons: M1–M3 (3–4 people), M4–M6 (4–5 people), M7–M12 (5–6 people)
- Resource constraint notes per phase (CFD expert involvement, CAD processing overhead)
- DEMO_SLIDES.md Page 9 updated to include personnel + timeline per phase

### Gap 2: Explicit Rationale for "Why Simple Geometry"

**Where:** `CFD_PROJECT_DEMO_REPORT.md` Section 3.2 (MVP路线选择 — 为什么从 Simple Geometry 起步) + `CFD_PROJECT_DEMO_SLIDES.md` Page 3 (三层技术路线)

**What was added:**
- Five-point positive argument for the MVP approach:
  1. Low-risk core assumption verification (bundle contract → runtime → QA → intervention logic before geometry complexity)
  2. Producer/consumer contract verification takes priority
  3. Independent runtime/QA/intervention validation不受几何复杂度干扰
  4. Physical fidelity escalation: internal-flow (4) → external-flow (2) → real aircraft CAD
  5. Presentation evidence clarity: "6/6 green baseline" is more credible than "complex CAD ran once"
- DEMO_SLIDES.md Page 3 now explicitly lists the five-point rationale as slide bullets

### Gap 3: Local Path and Session Name Cleanup

**Where:** `CFD_PROJECT_DEMO_REPORT.md`, `CFD_PROJECT_DEMO_ASSETS.md`, `CFD_PROJECT_DEMO_SLIDES.md`

**What was cleaned:**
- All `/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/` absolute path prefixes removed from links and references
- `20260330_workflow_read_audit_breadcrumb_lane` replaced with `<run_label>` placeholder (the actual run label is assigned at execution time)
- All references to `baseline_info.json` and `simple_geometry_regression_report.json` now use `workspace/simple_geometry_regression/<run_label>/` format
- DEMO_SLIDES.md now uses plain filenames with section hints rather than full absolute paths

### Gap 4: Physics-Code Mapping Table Streamlined

**Where:** `CFD_PROJECT_DEMO_REPORT.md` Section 5

**What was changed:**
- Original 16-row detailed table → replaced with 6-row executive summary (system layer → CFD function → demo evidence)
- Full technical mapping deferred to appendix `docs/CODE_PHYSICS_MAPPING.md` (referenced but not yet created — a dev detail, not a presentation requirement)

### Files Modified

| File | Changes |
|------|---------|
| `docs/CFD_PROJECT_DEMO_REPORT.md` | Section 3.2 expanded (5-point simple geometry rationale); Section 5 streamlined to executive summary; Section 9 renamed to 资源需求与里程碑规划 with M1–M3/M4–M6/M7–M12 table; evidence paths use `<run_label>` placeholder |
| `docs/CFD_PROJECT_DEMO_SLIDES.md` | All local absolute paths replaced with relative filenames; Page 3 added simple geometry rationale bullets; Page 9 updated with resource/personnel/timeline table |
| `docs/CFD_PROJECT_DEMO_ASSETS.md` | Evidence paths use `<run_label>`; generation command uses `<run_label>`; Section 8.11 presentation draft path cleaned |
| `docs/CFD_HARNESS_AGENT_HANDOFF.md` | Round 12 entry appended |

### What Still Requires Manual Input

1. **真实终端截图** — `docs/demo_assets/manual/terminal_baseline_real.png`：必须用真实terminal screenshot替换自动生成素材
2. **ParaView高分辨渲染** — `docs/demo_assets/manual/paraview_*.png`：至少1张，推荐`simple_bluff_body`尾迹特征
3. **checkMesh终端截图**（三选一）— `docs/demo_assets/manual/checkmesh_terminal.png`或case tree或JSON viewer截图
4. **CODE_PHYSICS_MAPPING.md**（可选）：如果开发团队需要详细技术映射表，可创建；汇报场景不需要

## Presentation Polish: Complete (Round 13)

This round created `docs/CFD_PROJECT_QA_PREP.md` — the pre-meeting Q&A and backup slide checklist for the presenter.

### What Was Created

**`docs/CFD_PROJECT_QA_PREP.md`** — a complete speaker preparation package covering:

**Top 10 anticipated questions with scripted answers:**

| # | Question | Core answer direction |
|---|---------|----------------------|
| Q1 | Why simple geometry instead of real CAD? | 5-point MVP rationale; low-risk core logic verification first |
| Q2 | What does 6/6 green mean physically? | Smoke-and-contract, not high-fidelity physics validation |
| Q3 | Why only 2 external-flow fixtures? | Conservative proxy mesh; same contract extends to real CAD |
| Q4 | What does LLM actually do? | Advisory-only: attribution → policy → recovery → operator approval |
| Q5 | What happens when QA gate fails? | needs_review → intervention artifact → policy → recovery → operator approval |
| Q6 | How is operator identity guaranteed? | Trusted gateway seam; not authN/authZ; for audit provenance only |
| Q7 | Why not just use commercial CFD? | Project doesn't replace solver; solves governance + geometry-solver gap |
| Q8 | Why not complex turbulence models? | MVP uses steady-state + kEpsilon; LES/DES are later milestones |
| Q9 | Why didn't intervention chain trigger? | On-demand trigger; all QA gates passed so no needs_review |
| Q10 | What can 3-4 people accomplish in 3 months? | Harden baseline + Demo packaging + 2-3 new fixtures |

**Four ready-to-deliver scripted paragraphs:**
- Why intervention didn't trigger (airbag analogy)
- Why simple geometry (30-second version)
- What 6/6 green actually means
- AI不在执行路径 (AI advisory-only, not control)

**QA Gate pass criteria backup page:**
- Preflight / Mesh / Numerics / Physics / Objective gates with MVP standards vs. future upgrade targets
- Table format; presenter can switch to during Q&A

**Questions mapped to backup pages:**
- Q1, Q2, Q4, Q5, Q9, Q10 → have explicit backup page references
- Q3, Q6, Q7, Q8 → covered by oral delivery

**Q&A timing recommendations:**
- Full stage review (20-25 min): focus on Q1, Q2, Q4, Q10
- Quick demo (5 min): Q1, Q2, Q9

### Files Added

- `docs/CFD_PROJECT_QA_PREP.md` (new)

## Paper Reproduction Candidate Screening: Complete (Round 15 — Broad Scope)

This round completely rewrote `docs/CFD_PAPER_REPRODUCTION_CANDIDATES.md` with a broader scope: 2020+ papers across multiple flow families (not limited to BFS), evaluated against explicit project capability constraints (simpleFoam, blockMesh, steady-state RANS).

### Key Change from Round 14

Round 14 was incorrectly scoped to "find a BFS paper." Round 15 corrects this to the actual user need: find papers across any flow family that fit the project's current capabilities, with 2020+ as a hard filter.

### Scope Adjustment

- **Round 14**: Limited to BFS-adjacent families (Armaly 1983, Durst 1992, Moser 1998 — all pre-2000)
- **Round 15**: Broad scope across 6+ flow families (cavity, contraction/orifice, curved duct, cylinder wake, diffuser, low-Re channel), all requiring 2020+ papers

### 2020+ Shortlist (3 Tier-1 + 3 Tier-2 + 2 Tier-3)

**Tier 1 — 优先复现队列（2020+）：**
- **① Lid-Driven Cavity RANS Validation (Re=1000–5000)** — Simplest geometry (closed cavity, no inlet/outlet BC); comparison.py already has anchor; existing code structure reusable
- **② Sudden Contraction / Orifice Meter RANS (2020+)** — Complements nozzle fixture; ISO 5167 authoritative data; blockMesh describable
- **③ Curved Duct / Elbow Secondary Flow RANS (2020+)** — Complements elbow_duct fixture; Dean vortex has high visualization value; multi-block blockMesh complexity manageable

**Tier 2 — 值得跟进（2020+）：**
- **④ 2D Square Cylinder Wake (Re=10k–50k, steady RANS)** — Complements simple_bluff_body; wake length + Cd validation; 2D planar extrusion works
- **⑤ Subsonic Diffuser Pressure Recovery (2020+)** — Complements nozzle fixture; diffuser efficiency is a clear metric; area-ratio physics
- **⑥ Low-Re Turbulent Channel Flow (Re=2000–5000)** — Complete DNS data available; wall turbulence validation; blocked by cyclic BC (Tier 2 for now)

**Historical/Classical References (methodology only, not in shortlist):**
- Armaly 1983 (BFS Re=100), Botella & Peyret 1998 (cavity DNS), Durst 1992 (sudden expansion), Moser 1998 (channel DNS) — kept separate as ground-truth references for curation and cross-validation

### Recommended Queue

**If 1 paper:** Lid-Driven Cavity (2020+ RANS) — existing anchor in comparison.py, simplest geometry, closed BC
**If 2-3 papers:** Lid-Driven Cavity → Sudden Contraction/Orifice → Curved Duct/Elbow (3-case validation set: closed-cavity + contraction resistance + curved duct secondary flow)

### Main Risks

1. **Specific 2020+ DOI not yet identified**: mitigation — use Botella & Peyret 1998 DNS as ground truth while searching for 2020+ paper
2. **Lid-Driven Cavity 3D effects at Re=1000**: mitigation — empty front/back patch + explicit 2D assumption statement
3. **Curved duct multi-block complexity**: mitigation — decompose into straight + bend + straight sections

### Files Modified

- `docs/CFD_PAPER_REPRODUCTION_CANDIDATES.md` (completely rewritten — broad 2020+ scope, multiple flow families)

## Next Recommended Task
Wire `GeometryIntakeService` into the planning path so `bc_strategy`, `mesh_strategy`, and `initial_field_priors` become first-class runtime inputs to case planning / physics planning, with governance emission and DB artifact registration during normal orchestration.

## 20-Minute Presentation Package: Complete

- added `docs/CFD_PROJECT_DEMO_20MIN.html` as a presentation-ready HTML report that mirrors the 10-page kickoff/demo narrative with conclusion-led sections and embedded real evidence assets
- added `docs/CFD_PROJECT_LIVE_DEMO_RUNBOOK.md` to script a strong live-demo flow, including timing, pause points, exact commands, fallback handling, and “what to say while this is on screen” guidance
- the project now has a full meeting bundle: long-form report, slide script, asset pack, finalization checklist, Q&A prep, HTML presentation, and live-demo runbook

## Structure Governance Consolidation: Complete (Round 16)

This round did not add new runtime functionality. It landed the structure-governance layer needed to keep the dual-repo setup maintainable without breaking the current demo, benchmark, or interactive MVP flows.

### Why this round was necessary

The cleanup inventory was useful as raw evidence, but it was not safe to apply mechanically:

- `docs/demo_assets/manual/` was previously described as empty, but it is now a real manual-evidence directory used by presentation assets and live-demo material
- producer-side docs claimed `training_results*/` were already ignored, while actual ignore rules did not yet reflect that future-facing policy
- `.claude/worktrees/...` contained divergent local content that should not be mistaken for root repo truth

### Governance docs added

- `docs/PROJECT_STRUCTURE_GUIDE.md`
- `docs/REPO_BOUNDARY_RULES.md`
- `docs/ASSET_GOVERNANCE_MAP.md`
- `docs/CLEANUP_MIGRATION_PLAN.md`

### Key structure decisions

- `aircraft-cad-report` remains the producer repo for bundle contracts, exporter logic, and producer-side fixtures
- `cfd-ai-workbench` remains the runtime repo for intake, planning, execution, QA, benchmark replay, and demo/presentation delivery
- `docs/demo_assets/generated/` is now explicitly governed as `GENERATED_SNAPSHOT`
- `docs/demo_assets/manual/` is explicitly retained as `MANUAL_EVIDENCE`
- `workspace/`, `output/`, and `training_results*/` are governed as generated output spaces
- `semantic_teaching_docs_v2/` is governed as a tracked `GENERATED_SNAPSHOT` for now because current training scripts still consume it
- `.tmp/` is governed as `EPHEMERAL_SCRATCH`
- `.claude/worktrees/` is governed as non-authoritative local worktree state
- `ov.conf` is governed as a local environment file rather than portable repo structure

### Low-risk cleanup landed

- added ignore rules for `.tmp/` and `ov.conf` in `cfd-ai-workbench`
- added ignore rules for `training_results*/` future additions and `.claude/worktrees/` local state in `aircraft-cad-report`
- updated `CLAUDE.md` and `AGENTS.md` in the producer repo so their structure notes now match the actual governance policy

### Important non-actions

- no core source directories were moved
- no generated history was untracked in this round
- no `.claude/worktrees/` content was merged or deleted
- no demo, benchmark, or regression lane paths were rewritten

### Files Modified

| File | Change |
|------|--------|
| `docs/PROJECT_STRUCTURE_GUIDE.md` | added structure-governance source-of-truth doc |
| `docs/REPO_BOUNDARY_RULES.md` | added producer/runtime boundary rules |
| `docs/ASSET_GOVERNANCE_MAP.md` | added path-level asset classification map |
| `docs/CLEANUP_MIGRATION_PLAN.md` | added low-risk cleanup and deferred-migration plan |
| `docs/CFD_HARNESS_AGENT_HANDOFF.md` | appended Round 16 governance note |
| `../aircraft-cad-report/CLAUDE.md` | corrected generated-output governance wording |
| `../aircraft-cad-report/AGENTS.md` | corrected generated-output governance wording |

### Next recommended task

Run a separate, explicitly approved tracked-generated rationalization round for `semantic_teaching_docs_v2/` and historical `training_results*/` content only after all current consumers are accounted for.

## Tracked Generated Rationalization: Complete (Round 17)

This round stayed tightly scoped to producer-side tracked generated content:

- `semantic_teaching_docs_v2/`
- `training_results/`
- `training_results_v2/`
- `training_results_v3/`

No runtime, benchmark, demo, or training logic was changed.

### What was established

- `semantic_teaching_docs_v2/` stays `KEEP_AS_TRACKED_SNAPSHOT` for now because current honest-training scripts still read it directly
- `training_results/` stays `KEEP_AS_TRACKED_SNAPSHOT` for now because `phase2_training.py` and `adversarial_training.py` still read phase-level artifacts from it
- `training_results_v2/` is now the first explicit future `UNTRACK_AND_REGENERATE` target because no current readers were found
- `training_results_v3/` stays `KEEP_AS_TRACKED_SNAPSHOT` for now because reports, viewer assets, and training scripts still read from it

### Why no immediate untracking happened

- the goal was to close the decision, not to break the chain
- three of the four directories still have live consumers
- the only clean untracking candidate (`training_results_v2/`) was documented first, rather than being removed opportunistically

### Files Added / Updated

- `docs/TRACKED_GENERATED_RATIONALIZATION.md` (new)
- `docs/ASSET_GOVERNANCE_MAP.md` (refined per-directory status for `training_results*` and `semantic_teaching_docs_v2`)
- `docs/CLEANUP_MIGRATION_PLAN.md` (updated with concrete future retirement order)
- `docs/CFD_HARNESS_AGENT_HANDOFF.md` (Round 17 entry appended)

### Next recommended task

Prepare a small, explicit retirement package for `training_results_v2/` only:

- document the regeneration command from `train_batch_v2.py`
- confirm there is no off-repo operational dependency
- then untrack that directory in isolation, without coupling it to the harder `semantic_teaching_docs_v2/` and `training_results_v3/` decisions

## Training Results V2 Untrack Readiness: Complete (Round 18)

This round stayed scoped to `training_results_v2/` only.

### What was established

- repo-wide search still found no internal readers for `training_results_v2/`
- no tests, viewers, report generators, or project entry docs were found to depend on it
- `train_batch_v2.py` is the clear writer and regeneration entrypoint
- `config/models.py` plus the `data/cad_samples/sketchfab/*.glb` assets define the minimum input surface

### Readiness conclusion

- long-term policy remains `UNTRACK_AND_REGENERATE`
- current execution status is **not ready to execute yet**

Reason:

- repo-internal consumer risk is low, but off-repo/manual dependency is not something code search can fully disprove
- regeneration is documented now, but was not replay-validated in this round

### Files Added / Updated

- `docs/TRAINING_RESULTS_V2_UNTRACK_READINESS.md` (new)
- `docs/TRACKED_GENERATED_RATIONALIZATION.md` (linked to readiness closure)
- `docs/CLEANUP_MIGRATION_PLAN.md` (noted readiness checklist dependency)
- `docs/CFD_HARNESS_AGENT_HANDOFF.md` (Round 18 entry appended)

### Next recommended task

Run one isolated retirement-preflight round for `training_results_v2/` only:

- explicit owner sign-off that there is no off-repo/manual dependency
- optional regeneration replay through `python train_batch_v2.py`
- then, if still clean, execute the untrack as a single-directory change

## Training Results V2 Retirement Preflight: Complete (Round 19)

This round stayed scoped to `training_results_v2/` only and did not execute any untracking.

### What was established

- repo-wide search still found no internal readers for `training_results_v2/`
- the only code reference outside the directory is the constant declaration in `config/constants.py`
- `train_batch_v2.py` remains the sole writer and explicit regeneration command
- `config/models.py` currently defines 9 models, matching the 9 tracked `*_semantic_results.json` outputs
- `.gitignore` already prevents future additions under `training_results_v2/` from being reintroduced accidentally

### Final recommendation

- long-term policy remains `UNTRACK_AND_REGENERATE`
- execution status is now `READY_TO_EXECUTE_UNTRACK_AFTER_OWNER_SIGNOFF`

### Replay decision

Replay validation is waived by default for this directory because:

- there are no live repo consumers to protect
- the regeneration path is already clear
- the output shape is already documented
- rerunning `python train_batch_v2.py` would mutate tracked historical outputs without reducing a current consumer risk

If an owner wants extra confidence, replay can still be run in a separate approved round, but it is no longer treated as a default blocker.

### Files Added / Updated

- `docs/TRAINING_RESULTS_V2_UNTRACK_READINESS.md` (updated with final recommendation)
- `docs/TRACKED_GENERATED_RATIONALIZATION.md` (linked to final execution recommendation)
- `docs/CLEANUP_MIGRATION_PLAN.md` (updated with owner-sign-off execution gate)
- `docs/CFD_HARNESS_AGENT_HANDOFF.md` (Round 19 entry appended)

### Next recommended task

Run one isolated owner-confirmed untrack round for `training_results_v2/` only:

- record explicit owner sign-off that no manual/off-repo workflow depends on the checked-in V2 payloads
- treat replay as waived unless the owner specifically requests it
- then untrack `training_results_v2/` as a single-directory change

## Paper Reproduction Program Design: Complete (Round 20)

This round stayed scoped to program design only.

No new paper case, demo UI, or unrelated cleanup was added.

### What was established

- paper reproduction is now defined as a formal development mainline rather than a loose collection of benchmark experiments
- the mainline is now explicit:
  - paper screening
  - case alignment
  - runtime execution
  - validation
  - learning ingestion
  - promotion decision
- the artifact pack is now explicit:
  - case summary
  - reproduction report
  - validation report
  - lesson learned
  - knowledge entry draft
- benchmark promotion and demo promotion are now separated from "research record only" outcomes
- the dual-repo boundary remains intact:
  - producer owns fixture truth and bundle contract changes
  - runtime owns reproduction planning, execution, validation, and learning capture

### Why this matters

- the project already had a paper-aligned seed in `backward_facing_step_benchmark`, but not a reusable program around it
- without a formal lifecycle, validation evidence and engineering lessons stay trapped in one-off scripts and run directories
- with the new program definition, paper work now has a clear path from external reference to internal benchmark knowledge

### Files Added / Updated

- `docs/PAPER_REPRODUCTION_PROGRAM.md` (new)
- `docs/CFD_HARNESS_AGENT_HANDOFF.md` (Round 20 entry appended)

### Next recommended task

Take the first Tier 1 candidate from `docs/CFD_PAPER_REPRODUCTION_CANDIDATES.md` and produce the first formal `case summary` under the new program, preferably choosing the smallest-geometry, strongest-reference candidate rather than the most visually impressive one.

## Case Learning Loop MVP: Complete (Round 21)

This round stayed scoped to the learning loop only.

No demo UI, vector database, or training-automation fantasy system was added.

### What was established

- a structured case-learning schema now exists for reusable knowledge entries
- a builder service now exists to extract entries from existing case artifacts
- a simple retrieval path now exists through structured filters rather than ad hoc report reading
- the MVP explicitly distinguishes eligible vs not-yet-eligible cases
- a real example entry was generated for `backward_facing_step_benchmark`

### What the entry now captures

- case identity
- geometry family
- flow domain and flow regime
- BC pattern
- mesh strategy summary
- numerics summary
- physics and validation result
- benchmark status
- success lessons
- failure or limit lessons
- applicability boundary
- evidence links and retrieval tags

### Why this matters

- successful cases can now leave behind machine-readable engineering knowledge instead of only reports and images
- future planning, QA, and intervention work now has a concrete knowledge-entry target to read from
- the project has a low-risk starting point for iterative learning without pretending to automate judgment away

### Files Added / Updated

- `services/case_learning/__init__.py` (new)
- `services/case_learning/schemas.py` (new)
- `services/case_learning/service.py` (new)
- `scripts/build_case_learning_entry.py` (new)
- `docs/CASE_LEARNING_LOOP_MVP.md` (new)
- `docs/examples/case_learning/backward_facing_step_benchmark_learning_entry.json` (new generated example entry)
- `docs/CFD_HARNESS_AGENT_HANDOFF.md` (Round 21 entry appended)

### Next recommended task

Run the builder against one non-benchmark successful case next, then compare the resulting entry against the benchmark example to decide which fields should remain mandatory and which should stay optional in the MVP knowledge schema.

## Case Learning Schema Convergence: Complete (Round 22)

This round stayed scoped to one question only:

Can the current learning-entry schema support a real non-benchmark success case as well as a benchmark case?

### What was established

- `backward_facing_step` has enough real artifacts to generate a second learning entry without falling back to `nozzle`
- the builder now accepts a primary case artifact that may be either:
  - a benchmark-style case summary
  - a non-benchmark validation metrics artifact
- `benchmark_status` now acts as a general field for both benchmark and non-benchmark cases
- benchmark-linked comparison fields are now explicitly treated as conditional rather than universal

### Real second entry produced

- `docs/examples/case_learning/backward_facing_step_learning_entry.json`

This entry was built from:

- `docs/demo_assets/generated/bfs_validation_metrics.json`
- the referenced runtime report
- the referenced bundle artifacts

No hand-written pseudo entry was used.

### Schema convergence conclusion

Core fields:

- case identity
- geometry family
- flow domain
- flow regime
- BC pattern
- mesh strategy summary
- numerics summary
- physics validation result
- benchmark status
- lessons
- applicability boundary
- evidence links

Conditional benchmark fields:

- `physics_validation_result.comparison_target`
- `physics_validation_result.comparison_status`
- `physics_validation_result.benchmark_reference_id`

### Files Added / Updated

- `services/case_learning/schemas.py` (benchmark-linked fields clarified as conditional; benchmark status made general)
- `services/case_learning/service.py` (builder generalized for benchmark and non-benchmark primary artifacts)
- `scripts/build_case_learning_entry.py` (help text updated to reflect primary-artifact input)
- `docs/examples/case_learning/backward_facing_step_benchmark_learning_entry.json` (regenerated under converged schema)
- `docs/examples/case_learning/backward_facing_step_learning_entry.json` (new)
- `docs/CASE_LEARNING_LOOP_MVP.md` (core vs conditional field rules documented)
- `docs/CFD_HARNESS_AGENT_HANDOFF.md` (Round 22 entry appended)

### Next recommended task

Stop at two entries for now and do not expand the schema further until planning, QA, or intervention asks for one concrete missing field.
