# Lid-Driven Cavity Case Blueprint

## Purpose

This document turns `lid-driven-cavity-2020-rans-validation` from a normalized paper candidate into an implementation blueprint for the current project.

This round does not implement the cavity case.
It defines:

- what the first cavity case should be called
- what the producer/runtime/validation split should be
- what the current project can already support
- what still needs adaptation
- what the minimum runnable Phase 1 should look like

The goal is to make the next implementation thread concrete and low-risk.

## Executive Conclusion

## Implementation Status Update

As of 2026-03-30, **Phase 1 minimum runnable is now implemented in the runtime repo**.

What now exists:

- `services/simple_geometry/lid_driven_cavity_benchmark_mvp.py`
- `scripts/run_lid_driven_cavity_benchmark.py`
- `fixture_type = lid_driven_cavity` support in the blockMesh writer
- closed-cavity planning specialization with no fake inlet/outlet
- explicit `movingWallVelocity` emission for the lid `U` boundary
- real runnable evidence with `physics_can_proceed = true`

What still does **not** exist:

- a producer-owned canonical `lid_driven_cavity` fixture in `aircraft-cad-report`
- centerline profile extraction
- benchmark comparison packaging
- RANS comparison
- full paper-aligned validation closure

This means the blueprint's Phase 1 recommendation is now delivered, while Phase 2/3 remain open by design.
The current rerun script can bootstrap a local Phase 1 bundle when no producer bundle is supplied, but that bootstrap path is not a replacement for the long-term producer-owned canonical fixture.

### Recommended project identity

- geometry family: `lid_driven_cavity`
- first runtime case identity: `lid_driven_cavity_benchmark`
- initial project role:
  - `benchmark case`
  - `learning case`

It should not start as a demo-enhancement case.
If it becomes presentation-safe later, that can be a later promotion decision.

### Why this is the right first new paper case

Among the 2020+ candidates, lid-driven cavity is still the best first new-paper reproduction because:

- the geometry is the simplest new geometry family in the queue
- the case is closed and does not need inlet/outlet profile work
- the primary validation signal is clear
- the case teaches a new pattern not covered by the current BFS/nozzle line:
  - closed internal recirculation driven by a moving wall

### Main blueprint decision

The project should **not** treat cavity as "just another internal-flow fixture."

The correct implementation stance is:

- reuse the existing benchmark/runtime orchestration skeleton
- add a **cavity-specific benchmark specialization**
- keep producer mapping minimal and explicit
- start with laminar Re=1000
- delay turbulence-model comparison until the minimum validation path exists

## What The Current Project Already Supports

### Already available

- normalized paper asset:
  - `docs/paper_candidates/lid-driven-cavity-2020-rans-validation.md`
  - `docs/paper_candidates/json/lid-driven-cavity-2020-rans-validation.json`
- benchmark anchor in `core/benchmark/comparison.py`:
  - `lid_driven_cavity`
  - expected `velocity_centerline_peak = 0.15`
- benchmark-oriented runtime pattern:
  - `BackwardFacingStepBenchmarkMVPService`
  - `scripts/run_backward_facing_step_benchmark.py`
- planar 2D runtime support:
  - `empty` patch handling exists in planner/generator
  - blockMesh writer already supports planar 2D benchmark-style cases
- learning/knowledge follow-up path:
  - `PAPER_REPRODUCTION_PROGRAM.md`
  - `CASE_LEARNING_LOOP_MVP.md`

### What this means in practice

The project already has enough infrastructure to support:

- paper candidate governance
- benchmark-oriented orchestration shape
- simpleFoam execution
- QA capture
- benchmark comparison packaging
- learning-entry follow-up

So the next case does **not** need a brand-new framework.
It needs a cavity-specific mapping inside the current framework.

## What Still Does Not Exist

The cavity candidate is normalized, but it is not implemented.

The missing pieces are:

1. no producer-side canonical `lid_driven_cavity` fixture/bundle exists yet
2. no runtime service exists for `lid_driven_cavity_benchmark`
3. no blockMesh writer path currently supports `fixture_type = lid_driven_cavity`
4. no cavity-specific metric extractor exists for centerline profiles / peak velocity
5. no cavity reproduction report / validation report path exists yet

The current project therefore supports the **program skeleton**, not the full cavity case.

## Paper-To-Case Mapping

## 1. Case Identity Mapping

### Recommended identity

- paper candidate ID: `lid-driven-cavity-2020-rans-validation`
- producer fixture family: `lid_driven_cavity`
- first runtime benchmark case: `lid_driven_cavity_benchmark`
- recommended benchmark label:
  - `Lid-Driven Cavity Benchmark (Re=1000, laminar baseline)`

### Role mapping

- benchmark role: yes
- learning role: yes
- demo role: not in Phase 1

This keeps the first cavity effort honest:

- benchmark/learning first
- demo value only after validation evidence is stable

## 2. Geometry Mapping

### Paper geometry

The normalized paper asset defines:

- square cavity
- normalized `L = H = 1`
- 2D planar assumption
- front/back should be `empty`

### Recommended producer mapping

Producer should export one canonical cavity bundle with:

- `fixture_type = lid_driven_cavity`
- square cavity dimensions
- patch names:
  - `lid`
  - `bottomWall`
  - `leftWall`
  - `rightWall`
  - `frontAndBack`
- `planar_2d_proxy = true`
- `spanwise_cells = 1`

### Recommended runtime mapping

Runtime should consume that bundle as:

- one closed cavity fluid domain
- no external farfield
- no inlet/outlet pair
- one runtime-added or runtime-confirmed `empty` front/back patch

### Geometry implementation conclusion

Geometry itself is low-risk.
The missing work is not geometric complexity.
It is the addition of a new cavity fixture type to the current producer/runtime contract.

## 3. Boundary-Condition Mapping

## Paper BCs

- top lid: moving wall with uniform tangential velocity in `+x`
- left/right/bottom: stationary no-slip walls
- front/back: `empty`
- no inlet
- no outlet

## Current harness fit

### Already workable

The current planner/generator stack can already support part of this pattern:

- wall patches are supported
- `empty` patches are supported
- explicit `U` boundary entries can become `fixedValue`
- scalar velocity values are already formatted into `U = (value 0 0)` for vector fields

### Required cavity-specific adaptation

The project still needs a dedicated cavity interpretation layer because the current internal-flow path is written in inlet/outlet language:

- `inlet_velocity`
- `outlet_pressure`
- warnings if no inlet/outlet exist

For cavity, Phase 1 should reinterpret these safely rather than redesign the entire BC schema.

### Recommended Phase 1 BC contract

Use the current intake/planner contract with these conventions:

- moving lid:
  - `boundary_role = wall`
  - `condition_type = moving_wall_velocity`
  - runtime override scalar is interpreted as `U_lid`
- stationary walls:
  - `boundary_role = wall`
  - `condition_type = no_slip_wall`
- front/back:
  - runtime-owned `empty`
  - driven by `patch_names.front_and_back` plus `runtime_hints.front_back_patch_type = empty`

This is enough for a minimum cavity implementation without a large schema rewrite.

### What should not be done in Phase 1

- do not fake the lid as an inlet patch
- do not add a fake outlet just to satisfy old assumptions
- do not use symmetry in place of `empty`
- do not introduce periodic/cyclic boundaries

## 4. Mesh Mapping

### Paper expectation

The paper candidate already states that structured blockMesh is the correct path.

### Current project fit

The current project already supports:

- benchmark-oriented `blockMesh` execution
- planar 2D proxy cases
- fixture-specific blockMesh writers

### Actual gap

The current blockMesh writer does **not** yet support `fixture_type = lid_driven_cavity`.

That means cavity still needs:

- a new blockMesh writer branch for `lid_driven_cavity`
- a new simple-geometry metadata shape for cavity mesh parameters

### Recommended mesh staging

#### Phase 1 mesh

- single-block square cavity
- structured grid
- `Nx = Ny`, `Nz = 1`
- uniform or near-uniform spacing
- planar 2D proxy with `frontAndBack = empty`

Recommended intent:

- optimize for deterministic first run
- not for final mesh sensitivity claims

#### Phase 2 mesh

- keep structured mesh
- allow wall-directed refinement or multi-block structure if needed
- support a simple mesh-sensitivity table

### Mesh conclusion

Mesh is not the hard part.
The real requirement is adding cavity as a first-class fixture type in the blockMesh writer path.

## 5. Solver Mapping

### Recommended Phase 1 solver

- solver: `simpleFoam`
- turbulence model: `laminar`
- Reynolds target: `Re = 1000`

### Why laminar first

The normalized paper asset already notes that Re=1000 is near the laminar/turbulent boundary.

For this project, the least risky order is:

1. first prove the closed cavity can run as a stable laminar benchmark proxy
2. then compare low-Re RANS only after the validation pipeline exists

### Recommended normalized parameterization

For the first implementation thread, keep the setup simple and explicit:

- `L = 1`
- `U_lid = 1`
- `nu = 0.001`
- therefore `Re = 1000`

This avoids premature physical-unit complexity while keeping the benchmark interpretation clean.

### Solver conclusion

The current solver stack is sufficient for Phase 1.
The missing work is not a new solver.
It is cavity-specific case generation and validation packaging.

## 6. Validation Mapping

### Target validation signals

The cavity blueprint should validate in this order:

1. `velocity_centerline_peak`
2. vertical centerline `u/U_lid` profile
3. horizontal centerline `v/U_lid` profile
4. secondary vortex location or qualitative vortex structure

### What already exists

`core/benchmark/comparison.py` already includes:

- benchmark key: `lid_driven_cavity`
- expected scalar:
  - `velocity_centerline_peak = 0.15`

### What is still missing

There is currently no cavity-specific metric extraction path that computes:

- centerline sampling
- normalized velocity profile output
- cavity-specific validation artifact

### Recommended validation artifact set

Phase 2 should produce:

- `lid_driven_cavity_case_summary.json`
- `lid_driven_cavity_validation_metrics.json`
- `lid_driven_cavity_benchmark_comparison_input.json`
- `lid_driven_cavity_benchmark_report.json`

### Honest validation boundary

Until profile extraction and reference tables are curated, the project should not over-claim full benchmark closure.

The correct wording target for the first cavity validation is:

- `benchmark-oriented validation`
- possibly `partial_numeric_closure`

not:

- "fully validated cavity benchmark"

## 7. Learning Mapping

If the cavity case succeeds, it can teach the project reusable knowledge in five areas:

1. closed-cavity planning without inlet/outlet assumptions
2. moving-wall BC encoding inside the current contract
3. planar 2D benchmark execution with `empty` front/back
4. centerline-based validation extraction
5. honesty boundary between laminar baseline and later RANS comparison

### Expected learning-entry value

The future cavity learning entry should capture:

- geometry family: `cavity`
- flow domain: `internal`
- flow regime: `steady laminar benchmark proxy`
- BC pattern: `moving_lid_closed_cavity`
- mesh pattern: `structured_planar_square_cavity`
- numerics pattern: `simpleFoam_laminar_Re1000`
- validation mode: `centerline_peak_plus_profile`
- applicability boundary:
  - closed square cavity
  - 2D planar proxy
  - steady benchmark-oriented validation

## Phase Plan

## Phase 1: Minimum Runnable Cavity

### Objective

Create the first stable cavity runtime path.

### Inputs

- normalized cavity paper asset
- producer-side cavity fixture spec
- cavity bundle export
- runtime service specialization
- cavity blockMesh writer branch

### Outputs

- bundle for `lid_driven_cavity`
- runtime case generated successfully
- `blockMesh`, `checkMesh`, `simpleFoam` run successfully
- MVP report for `lid_driven_cavity_benchmark`

### Risks

- moving lid encoded incorrectly as no-slip wall
- closed cavity still triggers inlet/outlet-centered warnings that confuse implementation
- pressure handling in closed cavity is numerically fragile if the setup is not clean

### Success standard

- solver runs end-to-end
- front/back are truly `empty`
- lid `U` boundary is explicitly driven
- QA path reaches `physics_can_proceed = true`

## Phase 2: Benchmark-Oriented Validation Cavity

### Objective

Add cavity-specific metric extraction and honest benchmark comparison.

### Inputs

- successful Phase 1 cavity run
- curated reference layer for Re=1000
- cavity metric extraction helper

### Outputs

- centerline metric artifact
- validation report
- benchmark comparison input/report
- benchmark status classification

### Risks

- no existing extractor for cavity centerline metrics
- ambiguity between 2020+ narrative paper and 1998 numeric reference layer
- temptation to over-claim validation quality from one scalar only

### Success standard

- `velocity_centerline_peak` is computed from the real run
- at least one centerline profile is exported
- comparison result is traceable and honest
- benchmark status can be stated as pass/partial/fail without hand-waving

## Phase 3: Learning-Entry Ready Cavity

### Objective

Turn the cavity reproduction into reusable project knowledge.

### Inputs

- Phase 2 validation artifacts
- reproduction report
- lesson synthesis

### Outputs

- case summary
- reproduction report
- validation report
- lesson learned
- knowledge entry draft

### Risks

- claiming benchmark truth too early
- mixing laminar baseline lessons with future RANS lessons
- documenting cavity as general internal-flow guidance instead of a bounded benchmark pattern

### Success standard

- cavity has a structured knowledge draft
- applicability boundary is explicit
- promotion decision can be made cleanly:
  - `BENCHMARK_CASE`
  - or `RESEARCH_RECORD_ONLY` pending stronger closure

## Recommended Implementation Order

The next implementation thread should follow this order:

1. add producer-side `lid_driven_cavity` fixture and bundle export
2. add runtime `lid_driven_cavity_benchmark` service specialization
3. add blockMesh writer support for `fixture_type = lid_driven_cavity`
4. add a dedicated run script:
   - `scripts/run_lid_driven_cavity_benchmark.py`
5. add cavity metric extraction and benchmark comparison packaging
6. only then add learning-entry generation

This order keeps the first success criterion simple:

- get a real cavity run first
- then validate it
- then learn from it

## Where This Blueprint Is Most Likely To Fail

The highest-risk implementation traps are:

1. treating the lid as a fake inlet instead of a driven wall
2. forcing cavity into inlet/outlet mental models instead of honoring it as a closed recirculating case
3. skipping centerline metric extraction and claiming benchmark value from screenshots alone
4. introducing turbulence-model complexity before the laminar baseline is stable
5. calling the case "fully validated" before the reference layer is curated and the profile comparison exists

## Final Recommendation

The first new-paper reproduction should proceed as:

- case name:
  - `lid_driven_cavity_benchmark`
- case role:
  - `benchmark case`
  - `learning case`
- implementation start point:
  - Phase 1 minimum runnable laminar cavity

This is the lowest-risk way to turn the first 2020+ paper candidate into a real project mainline without overbuilding the solution in one step.
