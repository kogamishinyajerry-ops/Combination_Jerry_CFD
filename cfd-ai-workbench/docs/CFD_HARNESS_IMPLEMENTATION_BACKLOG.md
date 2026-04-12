# CFD Harness Implementation Backlog

## Purpose

This backlog translates the harness PRD into executable work items mapped to the current `cfd-ai-workbench` modules, files, and milestones.

---

## Milestone H1: Harness Foundation

### H1.1 State Model Foundation

- Goal: extend the case lifecycle to support runtime readiness and layered validation without breaking the current flow.
- Files:
  - `core/domain/enums.py`
  - `core/orchestrator/state_machine.py`
  - `docs/CFD_HARNESS_STATE_MACHINE_DIFF.md`
- Deliverables:
  - new statuses for `preflight_passed`, `mesh_verified`, `numerically_valid`, `physically_valid`
  - explicit compatibility aliases for legacy enum usage
  - documented transition diff
- Done when:
  - enums import cleanly
  - existing statuses remain valid
  - new transitions are documented

### H1.2 Harness Artifact Contracts

- Goal: define the first frozen contracts the harness will rely on before runtime execution.
- Files:
  - `services/preflight/schemas.py`
  - `core/domain/enums.py`
- Deliverables:
  - `PhysicsPlanArtifact`
  - `CaseManifestArtifact`
  - `PreflightReport`
  - new artifact enum values for harness outputs
- Done when:
  - schemas validate from JSON
  - required fields are explicit and stable

### H1.3 Preflight Service Skeleton

- Goal: create a low-intrusion preflight validator before solver execution begins.
- Files:
  - `services/preflight/__init__.py`
  - `services/preflight/config.py`
  - `services/preflight/service.py`
- Deliverables:
  - state eligibility check
  - case directory existence check
  - required OpenFOAM file presence check
  - schema validation for `physics_plan` and `case_manifest`
  - report persistence helper
- Done when:
  - service can evaluate a minimal valid case directory
  - service can fail on missing required files

### H1.4 First-Slice Tests

- Goal: lock the first slice with focused tests.
- Files:
  - `tests/unit/services/test_preflight.py`
  - `tests/regression/test_artifact_schema.py`
- Deliverables:
  - happy-path preflight test
  - missing-file preflight test
  - enum extension stability test
- Done when:
  - targeted tests pass

---

## Milestone H2: Validation Board

### H2.1 Mesh Validation Service

- Files:
  - `services/mesh_validation/config.py`
  - `services/mesh_validation/schemas.py`
  - `services/mesh_validation/service.py`
  - `adapters/gmsh/quality_ops.py`
  - `adapters/openfoam/log_parsers.py`

### H2.2 Numerics Validation Service

- Files:
  - `services/numerics_validation/schemas.py`
  - `services/numerics_validation/service.py`
  - `services/runner/schemas.py`
  - `services/runner/service.py`

### H2.3 Physics Validation Service

- Files:
  - `services/physical_sanity_checker/schemas.py`
  - `services/physical_sanity_checker/service.py`
  - new harness integration module if needed

### H2.4 Objective Validation Service

- Files:
  - `services/objective_validation/schemas.py`
  - `services/objective_validation/service.py`
  - `core/parametric/optimizer.py`
  - `core/benchmark/comparison.py`

---

## Milestone H3: Recovery Harness

### H3.1 Failure Taxonomy Unification

- Files:
  - `services/runner/schemas.py`
  - `services/reviewer_corrector/schemas.py`
  - `docs/error_taxonomy.md`

### H3.2 Recovery Registry

- Files:
  - `core/harness/recovery_registry.py`
  - `core/harness/budget_policy.py`
  - `services/recovery_planner/schemas.py`
  - `services/recovery_planner/service.py`

### H3.3 Safe Patch Playbooks

- Files:
  - `services/recovery_planner/playbooks/*.yaml`
  - `services/foam_case_generator/writers/*.py`
  - `adapters/openfoam/dictionary_io.py`

---

## Milestone H4: Study Harness

### H4.1 Mission Planner

- Files:
  - `services/mission_planner/schemas.py`
  - `services/mission_planner/service.py`
  - `api/v1/endpoints/parametric.py`

### H4.2 Study Orchestrator

- Files:
  - `core/parametric/study.py`
  - `core/parametric/optimizer.py`
  - `core/orchestrator/tasks.py`
  - `core/orchestrator/worker.py`

### H4.3 Study Artifacts and Reporting

- Files:
  - `services/reporter/schemas.py`
  - `services/reporter/service.py`
  - `core/benchmark/comparison.py`

---

## Milestone H5: Development Harness

### H5.1 CFD Fixture Pack

- Files:
  - `tests/fixtures/`
  - `tests/integration/test_workflow_end_to_end.py`
  - `tests/integration/test_runner.py`

### H5.2 Runtime Benchmark Evaluator

- Files:
  - `core/benchmark/comparison.py`
  - `tools/engineering_audit/*`

### H5.3 Contract Regression

- Files:
  - `tests/regression/test_artifact_schema.py`
  - new harness regression tests for validation-board outputs

---

## Recommended Execution Order

1. H1.1 State model foundation
2. H1.2 Harness artifact contracts
3. H1.3 Preflight service skeleton
4. H1.4 First-slice tests
5. H2.1 Mesh validation
6. H2.2 Numerics validation
7. H2.3 Physics validation
8. H3 recovery registry
9. H4 mission and study orchestration
10. H5 development harness

---

## Immediate Next Coding Slice

The highest-leverage next implementation after this document set is:

1. Wire preflight into the existing case-generation-to-run handoff.
2. Persist `physics_plan`, `case_manifest`, and `preflight_report` artifacts into the artifact store and database.
3. Add an API route that returns the preflight verdict before solver launch.
