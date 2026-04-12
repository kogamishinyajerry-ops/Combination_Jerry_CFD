# CFD Harness State Machine Diff

## Purpose

This document records the first harness-oriented state machine diff against the current `CFD-AI Workbench` lifecycle.

---

## Current Lifecycle

Current documented flow:

`uploaded -> cad_checked -> healed -> domain_ready -> meshed -> planned -> case_generated -> running -> reviewed -> completed`

This flow is simple and workable, but it collapses several reliability-critical gates into the single transition from `case_generated` to `running` and then into `reviewed`.

---

## Target Lifecycle

Target harness-oriented flow:

`uploaded -> cad_checked -> healed -> domain_ready -> meshed -> mesh_verified -> planned -> case_generated -> ready_to_run -> preflight_passed -> running -> numerically_valid -> physically_valid -> reviewed -> completed`

Auxiliary states:

- `generated_with_warnings`
- `needs_review`
- `repairing`
- `diverged`
- `budget_exceeded`
- `failed`

---

## First Slice Implemented Now

This first slice focuses on minimal forward-compatible changes:

### Added or Activated States

- `generated_with_warnings`
- `ready_to_run`
- `preflight_passed`
- `mesh_verified`
- `numerically_valid`
- `physically_valid`
- `needs_review`
- `repairing`
- `diverged`
- `budget_exceeded`

### Compatibility Alias

- `generated` is preserved as an alias of `case_generated` so older services and tests continue to import successfully.

---

## Transition Diff

### Before

- `meshed -> case_generated`
- `case_generated -> running`
- `running -> reviewed`
- `reviewed -> completed`

### After

- `meshed -> mesh_verified | planned | case_generated`
- `planned -> case_generated | generated_with_warnings`
- `case_generated -> ready_to_run | running`
- `ready_to_run -> preflight_passed | running`
- `preflight_passed -> running`
- `running -> numerically_valid | reviewed | diverged`
- `numerically_valid -> physically_valid`
- `physically_valid -> reviewed | needs_review`
- `needs_review -> repairing | reviewed`
- `repairing -> ready_to_run | preflight_passed`
- `reviewed -> completed`

The old direct transitions remain available where needed for backward compatibility during migration.

---

## Why These States Matter

### `ready_to_run`

Separates "case files exist" from "runtime may start". This creates a clean seam for preflight validation.

### `preflight_passed`

Introduces an explicit runtime readiness gate before expensive solver execution.

### `numerically_valid`

Separates "solver exited" from "numerically trustworthy".

### `physically_valid`

Separates "residuals look okay" from "engineering result is physically credible".

### `mesh_verified`

Separates "mesh was produced" from "mesh quality is acceptable for the mission".

---

## File Impact

### Directly Impacted Now

- `core/domain/enums.py`

### Planned Next

- `core/orchestrator/state_machine.py`
- `services/runner/service.py`
- `services/foam_case_generator/service.py`
- future validation services

---

## Migration Guidance

1. Keep backward-compatible transitions while services are migrated one by one.
2. Insert preflight between case generation and runner invocation first.
3. Move mesh and physics validation into their own services before removing old direct shortcuts.
4. Only remove legacy direct transitions after all dependent services and UI views are updated.
