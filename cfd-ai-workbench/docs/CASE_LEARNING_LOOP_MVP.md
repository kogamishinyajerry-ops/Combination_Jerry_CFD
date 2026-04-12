# Case Learning Loop MVP

## Purpose

This document defines the minimum viable learning loop for successful CFD cases.

The goal is not vague "AI learning."
The goal is to turn a successful case into a reusable, structured knowledge entry that later systems can consume.

## Navigation Hooks

This MVP now sits inside the long-horizon navigation system.

Use these documents together:

- [`FROZEN_BLUEPRINT.md`](./FROZEN_BLUEPRINT.md) for the rule that a case is only learned after structured ingestion
- [`PROJECT_STATUS_BOARD.md`](./PROJECT_STATUS_BOARD.md) for whether learning is currently only ingestion or already has real consumers
- [`DEFINITION_OF_DONE.md`](./DEFINITION_OF_DONE.md) for what counts as a completed learning entry or a completed knowledge-consumer integration
- [`PERIODIC_AUDIT_SYSTEM.md`](./PERIODIC_AUDIT_SYSTEM.md) for recurring checks on whether the loop is still open or has begun to close
- [`EXTERNAL_MEMORY_SYSTEM.md`](./EXTERNAL_MEMORY_SYSTEM.md) for where durable learning memory belongs
- [`KNOWLEDGE_ASSISTED_PLANNING_MVP.md`](./KNOWLEDGE_ASSISTED_PLANNING_MVP.md) for the first real planning-side knowledge consumer

The MVP learning loop is:

1. identify a successful case with traceable evidence
2. extract stable metrics and configuration signals
3. synthesize reusable lessons and boundaries
4. write one structured knowledge entry
5. make that entry retrievable for planning, QA, and intervention

## Why Structured Learning Comes First

If the project only keeps raw reports, screenshots, and benchmark boards, it accumulates evidence but not reusable knowledge.

Reusable knowledge requires at least:

- stable case identity
- reusable geometry and flow tags
- boundary-condition pattern
- mesh and numerics summary
- validation result
- explicit applicability boundary
- explicit lessons and caveats

Without those fields, later consumers would still have to reread the original case artifacts by hand.

## MVP Scope

This MVP intentionally stays small.

It includes:

- a structured knowledge-entry schema
- a builder service that reads current case artifacts
- tracked example entries
- simple retrieval by structured filters
- a first real planning consumer that reads entries and emits advisory hints

It does not include:

- vector databases
- autonomous self-training systems
- automatic intervention policy mutation
- UI work

## Canonical MVP Components

| Component | Purpose | Current location |
|-----------|---------|------------------|
| knowledge-entry schema | define the minimum reusable structure | `services/case_learning/schemas.py` |
| builder service | extract one entry from current artifacts | `services/case_learning/service.py` |
| builder script | create one entry from existing JSON artifacts | `scripts/build_case_learning_entry.py` |
| tracked knowledge examples | auditable MVP knowledge base | `docs/examples/case_learning/` |

## Required Knowledge Fields

Each knowledge entry must include core fields.

### Core fields

These fields must exist for both benchmark and non-benchmark success cases:

- case identity
- geometry family
- flow domain
- flow regime
- BC pattern
- mesh strategy summary
- numerics summary
- physics and validation result
- benchmark status
- success lessons
- failure or limit lessons
- applicability boundary
- evidence links
- retrieval tags

These are the minimum fields needed for future reuse.

### Conditional benchmark fields

These fields are allowed to be empty when the case is not a benchmark anchor:

- `physics_validation_result.comparison_target`
- `physics_validation_result.comparison_status`
- `physics_validation_result.benchmark_reference_id`

`benchmark_status` remains a general field for both case classes.

For benchmark cases it records benchmark reference and comparison closure.
For non-benchmark cases it records that the case is not benchmark truth, plus any benchmark-framed validation mode used as support.

## Eligibility Rules

### A case may enter the MVP knowledge base when

- the run is successful enough that `physics_can_proceed` is true
- the case has a traceable identity and runtime report
- the case has at least one validation layer beyond raw solver completion
- the case records explicit caveats or applicability boundaries

### A case must not enter the MVP knowledge base when

- it only has visual/demo evidence with no structured report
- it failed the main QA chain
- it has no clear applicability boundary
- the result is not traceable back to concrete artifacts

This prevents the knowledge base from becoming a dump of optimistic anecdotes.

## What Remains Manual In The MVP

The MVP automates structured extraction, but some judgment still stays manual:

- deciding whether the case really deserves ingestion
- reviewing the wording of success lessons
- reviewing failure/limit lessons
- approving benchmark/demo promotion claims

This is deliberate.
The MVP should support engineering judgment, not pretend to replace it.

## Current Example

The first example entry is based on:

- `backward_facing_step_benchmark`

It is generated from:

- [`bfs_benchmark_case_summary.json`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/demo_assets/generated/bfs_benchmark_case_summary.json)
- [`bfs_armaly_re100_comparison.json`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/demo_assets/generated/bfs_armaly_re100_comparison.json)
- the referenced runtime report and bundle artifacts

The tracked knowledge entry is:

- [`backward_facing_step_benchmark_learning_entry.json`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/examples/case_learning/backward_facing_step_benchmark_learning_entry.json)

The second example entry is based on:

- `backward_facing_step`

It is generated from:

- [`bfs_validation_metrics.json`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/demo_assets/generated/bfs_validation_metrics.json)
- the referenced runtime report
- the referenced bundle artifacts

The tracked knowledge entry is:

- [`backward_facing_step_learning_entry.json`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/examples/case_learning/backward_facing_step_learning_entry.json)

This second entry validates that the schema also works when the primary input artifact is a success-case validation record rather than a benchmark case summary.

The third example entry is based on:

- `simple_airfoil_extrusion`

It is generated from:

- [`simple_airfoil_extrusion_mvp_report.json`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/workspace/projects/project_007005/case_007005/artifacts/demo/simple_airfoil_extrusion_mvp_report.json)
- the referenced `case_plan.json`
- the referenced bundle artifacts

The tracked knowledge entry is:

- [`simple_airfoil_extrusion_learning_entry.json`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/examples/case_learning/simple_airfoil_extrusion_learning_entry.json)

This third entry validates that the builder can also ingest a stable runtime report directly when benchmark-style comparison artifacts do not yet exist.

## Schema Convergence Result

After validating a benchmark case, a validation-metrics-backed success case, and a runtime-report-backed success case, the MVP conclusion is:

- keep the core fields unchanged
- keep `benchmark_status` as a general status block
- keep comparison-linked fields conditional
- allow the builder to ingest either:
  - a benchmark-style case summary
  - a non-benchmark validation metrics artifact
  - a stable runtime report backed by case-plan and bundle artifacts

That is enough for the current MVP.
No wider platform redesign is needed yet.

## How Future Systems Should Use It

### Planning

Planning may query entries by:

- geometry family
- flow domain
- flow regime
- BC pattern

Planning should use the entry as advisory prior knowledge, not as an automatic case overwrite.

## First Real Consumer: Planning Advisory Hints MVP

The learning loop is no longer purely write-only.

The first real knowledge consumer now exists in the planning path:

- `services/case_planner/service.py`
- `services/case_planner/schemas.py`

The current MVP integration point is the geometry-intake-backed planning path, because it already has the most reliable structured context for deterministic retrieval.

### What the planning consumer reads

The current advisory query uses these structured dimensions:

- `geometry_family`
- `flow_domain`
- `flow_regime`
- BC `boundary_roles`
- BC `condition_types`
- `special_runtime_patches` when present

### What the planning consumer outputs

Planning now emits a dedicated structured advisory block on the case plan:

- retrieval query used for matching
- matched learning entry ids
- per-entry advisory hints
- operator-visible notes that explain why hints were emitted

Each advisory hint includes:

- source learning entry identity
- matched dimensions and BC overlap
- one success pattern
- one known caveat
- applicability boundary
- confidence summary
- evidence summary and evidence links

### Advisory-only boundary

This consumer is intentionally constrained:

- it does not rewrite solver choice
- it does not rewrite turbulence model automatically
- it does not rewrite boundary-condition values automatically
- it does not rewrite mesh strategy automatically
- it does not mutate physics-critical state silently

It only adds explainable planning hints alongside the existing planning result.

### Current proof point

The first real consumer is currently proven against:

- [`backward_facing_step_learning_entry.json`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/examples/case_learning/backward_facing_step_learning_entry.json)
- [`backward_facing_step_benchmark_learning_entry.json`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/examples/case_learning/backward_facing_step_benchmark_learning_entry.json)
- [`simple_airfoil_extrusion_learning_entry.json`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/examples/case_learning/simple_airfoil_extrusion_learning_entry.json)

The supporting regression / compatibility proof now lives in:

- [`test_backward_facing_step_mvp.py`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/tests/simple_geometry/test_backward_facing_step_mvp.py)
- [`test_simple_airfoil_extrusion_mvp.py`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/tests/simple_geometry/test_simple_airfoil_extrusion_mvp.py)
- [`test_case_planner_service.py`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/tests/case_planner/test_case_planner_service.py)

This closes the first loop segment:

1. successful case becomes a structured learning entry
2. planning reads that entry back
3. planning emits explainable advisory hints without automatic mutation

### QA

QA may use the entry to:

- interpret whether current settings resemble a previously successful pattern
- highlight known caveats for the same geometry family
- avoid over-claiming benchmark similarity

### Intervention

Intervention may use the entry to:

- produce recovery guidance based on known successful patterns
- surface applicability boundaries during case review
- point engineers toward benchmark-linked evidence instead of only failure artifacts

## Immediate Operating Rule

Starting now, a case is not "learned" just because it succeeded once.

It becomes learned only after a structured knowledge entry exists.

That is the Case Learning Loop MVP standard.
