# Knowledge-Assisted Planning MVP

## Purpose

This document defines the first real knowledge consumer for the Case Learning Loop MVP.

The goal is narrow:

- planning reads existing learning entries
- planning emits advisory hints
- operators can see why those hints appeared
- no physics-critical state is mutated automatically

This is not automatic planning mutation.
This is not QA consumption.
This is not intervention consumption.

## Why Planning First

Planning is the safest first consumer because it sits early enough to influence engineering attention, but not so late that it becomes a hidden execution or gate decision.

Compared with QA or intervention:

- planning already has structured retrieval inputs
- planning can surface advice before solver execution
- planning hints can remain visible beside the case plan
- planning does not need to cross the advisory-only boundary

## Current Integration Point

The current MVP integration point is:

- `CasePlannerService.plan_case()`
- most meaningfully exercised through `CasePlannerService.plan_case_with_intake()`

The geometry-intake-backed path is preferred because it already carries the most stable structured context for retrieval.

## Matching Dimensions

The current planning advisory query uses:

- `geometry_family`
- `flow_domain`
- `flow_regime`
- BC `boundary_roles`
- BC `condition_types`
- `special_runtime_patches` when applicable

The first three dimensions are exact-match gates in the current MVP.
The BC dimensions are used to explain relevance and overlap per hint.

## Advisory Output Structure

Planning now emits `planning_advisory` inside `CasePlan`.

That block contains:

- `query`: the structured retrieval input used for matching
- `matched_entry_ids`: the learning entries that matched
- `hints`: one advisory record per matched entry
- `operator_notes`: explicit explanation plus the advisory-only reminder

Each hint contains:

- `source_entry_id`
- `source_fixture_name`
- `source_case_role`
- `match`
- `success_pattern`
- `known_caveat`
- `applicability_boundary`
- `confidence_level`
- `confidence_summary`
- `evidence_summary`
- `evidence_links`

## Advisory-Only Boundary

This MVP must preserve these rules:

- no automatic solver mutation
- no automatic turbulence-model mutation
- no automatic BC-value mutation
- no automatic mesh-strategy mutation
- no silent modification of physics-critical configuration

The only effect is additional structured advice attached to planning output.

## Current Real Entries Consumed

The first real consumer now reads:

- [`backward_facing_step_learning_entry.json`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/examples/case_learning/backward_facing_step_learning_entry.json)
- [`backward_facing_step_benchmark_learning_entry.json`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/examples/case_learning/backward_facing_step_benchmark_learning_entry.json)
- [`simple_airfoil_extrusion_learning_entry.json`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/docs/examples/case_learning/simple_airfoil_extrusion_learning_entry.json)

These entries are currently consumed on two planning paths:

- backward-facing-step:
  - `geometry_family = backward_facing_step`
  - `flow_domain = internal_flow`
  - `flow_regime = laminar`
- simple-airfoil-extrusion:
  - `geometry_family = simple_airfoil_extrusion`
  - `flow_domain = external_flow`
  - `flow_regime = laminar`

## Proof

The current proof points are:

- [`test_backward_facing_step_mvp.py`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/tests/simple_geometry/test_backward_facing_step_mvp.py)
- [`test_simple_airfoil_extrusion_mvp.py`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/tests/simple_geometry/test_simple_airfoil_extrusion_mvp.py)
- [`test_case_planner_service.py`](/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/tests/case_planner/test_case_planner_service.py)

Those tests verify:

- matched advisory hints are emitted for backward-facing-step planning
- matched advisory hints are emitted for simple-airfoil-extrusion planning
- the case plan artifact persists the advisory block
- no-match behavior remains stable
- non-intake planning stays stable with `insufficient_context`

## Out Of Scope

This MVP does not do:

- vector retrieval
- semantic search
- automatic parameter rewrite
- QA consumption
- intervention consumption
- UI expansion

## Next Gate

After this MVP, the next useful gate is not "more hint complexity."
It is deciding whether the next governed consumer should be QA or intervention while keeping the same advisory-only and operator-visible boundary stable across the current two-family proof.
