# Geometry Bundle Contract

## Purpose

This document defines the producer/consumer contract for geometry intelligence artifacts passed from `aircraft-cad-report` into `cfd-ai-workbench`.

The bundle contract exists so that:

- upstream geometry reasoning is explicit and versioned
- downstream runtime planning consumes typed artifacts rather than hidden logic
- both repositories can evolve without private coupling

---

## 1. Producer and Consumer

Producer:

- `aircraft-cad-report`

Consumer:

- `cfd-ai-workbench`

The producer exports a geometry bundle. The consumer validates that bundle, persists canonical downstream copies as needed, and generates a `geometry_intake_report`.

---

## 2. Canonical Bundle Scope

The geometry bundle contains the upstream-authored artifacts:

1. `geometry_semantics`
2. `repair_plan`
3. `mesh_strategy`
4. `bc_strategy`
5. `initial_field_priors`

The consumer then produces:

6. `geometry_intake_report`

Important distinction:

- the first five artifacts are producer outputs
- `geometry_intake_report` is a consumer-derived receipt and validation artifact

---

## 3. Canonical Bundle Layout

Expected bundle layout:

```text
geometry_bundle/
  geometry_semantics.json
  repair_plan.json
  mesh_strategy.json
  bc_strategy.json
  initial_field_priors.json
```

The runtime harness may persist the validated forms of these artifacts into canonical case artifact locations, but the external producer/consumer exchange boundary is the bundle directory above.

---

## 4. MVP Adoption Scope

The contract is intended to survive many geometry families, but the first adoption scope should be intentionally narrow:

- straight pipe
- elbow duct
- nozzle
- simple bluff body
- simple airfoil extrusion

This means:

- the contract shape stays stable
- the first producer fixtures stay simple
- complex aircraft CAD is delayed until this producer/consumer seam is already routine

The early question is not "Can the contract express every aircraft case?" The early question is "Can the same five artifacts flow reliably from producer to consumer on fixtures simple enough to debug quickly?"

---

## 5. Identity and Version Invariants

All producer-authored artifacts in one bundle must agree on:

- `case_id`
- `project_id`
- `geometry_id`
- `schema_version`

Current supported schema version:

- `geometry-intelligence/v1`

If these identifiers diverge, intake must fail or route to review rather than allowing downstream planning to proceed on inconsistent context.

---

## 6. Artifact Roles

| Artifact | Produced By | Runtime Use |
| --- | --- | --- |
| `geometry_semantics` | Geometry Intelligence SDK | semantic context, boundary and mesh consistency checks, planning inputs |
| `repair_plan` | Geometry Intelligence SDK | repair constraints, downstream mesh/case planning guardrails |
| `mesh_strategy` | Geometry Intelligence SDK | mesh planning hints and refinement intent |
| `bc_strategy` | Geometry Intelligence SDK | boundary-condition planning hints |
| `initial_field_priors` | Geometry Intelligence SDK | solver/case initialization hints |
| `geometry_intake_report` | Runtime Harness | auditable receipt, validation summary, proceed/block decision |

---

## 7. Runtime Consumption Rules

The Runtime Harness should consume the bundle in this order:

1. load and validate required artifact presence
2. validate schema versions
3. validate `case_id` / `project_id` / `geometry_id`
4. validate minimum semantics consistency against `bc_strategy`
5. validate minimum semantics consistency against `mesh_strategy`
6. emit `geometry_intake_report`
7. allow planning only if blocking failures are absent

The downstream planning path should then treat the artifacts as first-class inputs:

- `mesh_strategy` -> case or mesh planning
- `bc_strategy` -> physics or case planning
- `initial_field_priors` -> initialization planning
- `repair_plan` -> mesh or geometry handling constraints
- `geometry_semantics` -> contextual interpretation and validation support

---

## 8. Governance Expectations

Bundle consumption is not complete until the Runtime Harness records:

- started/completed/failed governance events for intake
- canonical persistence of the intake report
- artifact records for persisted canonical artifacts
- legal state progression in the case state machine

This keeps intake auditable and makes the bundle contract part of normal orchestration rather than a side utility.

---

## 9. What the Bundle May Influence

The geometry bundle may influence:

- planning assumptions
- mesh refinement intent
- boundary-role mapping
- initialization priors
- operator-facing understanding of geometry condition

The geometry bundle must not directly decide:

- final solver numerics without runtime policy
- unrestricted OpenFOAM file mutation
- QA pass/fail outcomes for numerics or physics
- bypass of runtime validation gates

---

## 10. What Remains Runtime-Owned

The following remain owned by `cfd-ai-workbench` even when upstream hints exist:

- canonical artifact locations
- runtime state transitions
- planning acceptance or rejection
- case generation
- preflight, mesh, numerics, physics, and objective validation
- recovery and escalation flow

This separation preserves clear responsibility and prevents the producer from becoming a hidden runtime controller.

---

## 11. Versioning Policy

The contract should evolve by explicit schema versioning.

Recommended policy:

- additive, backward-compatible fields stay within the same major contract where possible
- breaking structural changes create a new contract version
- the runtime harness must declare which schema versions it supports
- intake must fail clearly on unsupported versions

The goal is controlled evolution, not silent best-effort parsing.

---

## 12. LLM and Intervention Constraints

The bundle contract is compatible with LLM-assisted analysis, but not with LLM-driven direct mutation.

Allowed:

- LLM summarizes the meaning of `geometry_intake_report`
- LLM explains why the bundle failed consistency checks
- LLM recommends whether human review is needed

Disallowed:

- LLM fabricates missing bundle artifacts
- LLM rewrites producer-authored artifacts without deterministic tooling
- LLM directly edits physics-critical OpenFOAM configuration based on bundle interpretation

---

## 13. Non-Goals

This contract is not intended to:

- turn the upstream repo into a runtime harness
- expose private producer implementation details as part of the integration surface
- encode full CFD solver configuration upstream
- replace downstream validation with upstream confidence scores
- force the MVP to start with complex aircraft geometry instead of simple fixtures

---

## 14. Bottom Line

The geometry bundle contract is the seam that keeps the system coherent.

It allows:

- upstream geometry intelligence to remain specialized
- downstream runtime execution to remain governed
- future intervention logic to remain auditable and bounded

For the MVP, this seam should be proven on simple geometry first and only then extended to more complex aircraft cases.

Without this contract, the architecture collapses back into hidden coupling and non-recoverable drift.
