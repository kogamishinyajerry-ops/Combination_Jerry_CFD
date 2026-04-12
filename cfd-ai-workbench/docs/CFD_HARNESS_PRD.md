# CFD-AI Workbench System PRD

## Document Metadata

- Project: CFD-AI Workbench
- Document Type: Product Requirements Document
- Version: Direction Reset V2
- Date: 2026-03-29
- Primary Focus: Runtime Harness within a three-layer CFD automation system

---

## 1. Executive Summary

CFD-AI Workbench should no longer be described as "AI doing the full CFD stack" or as a runtime harness plus a separate development harness narrative.

The system is better defined as a three-layer architecture:

1. Geometry Intelligence SDK
2. Runtime Harness
3. LLM Intervention Layer

Within that architecture:

- `aircraft-cad-report` is the upstream producer of geometry intelligence artifacts and priors
- `cfd-ai-workbench` is the downstream runtime harness that consumes those artifacts
- LLMs sit above the physics-critical line and are used for interpretation, attribution, escalation, and recovery guidance, not direct physics-critical mutation
- DrivAerML-PCTR and related datasets are supporting priors assets, not the product itself
- the next delivery target is a simple-geometry intelligent CFD demo, not broad complex-aircraft coverage

The operating style of the system remains:

- artifact-driven
- state-machine-governed
- recoverable-by-default

The immediate product focus of this repository is the Runtime Harness. The other two layers matter because they define the correct boundaries of that harness and prevent the project from drifting into an unsafe or incoherent architecture.

---

## 2. Direction Reset

### 2.1 What This Project Is

This project is a governed execution environment for geometry-aware CFD workflows.

It is not a black-box AI solver. It is a controlled system that:

- ingests structured geometry intelligence
- plans mesh, boundary, and initialization decisions
- generates deterministic solver-ready runtime assets
- validates each stage through explicit reports and artifact lineage
- supports controlled recovery and human escalation when gates fail

### 2.2 What This Project Is Not

This project is not:

- an LLM-native CFD solver
- a free-form agent that edits OpenFOAM dictionaries without guardrails
- a merged monorepo of upstream CAD intelligence and downstream runtime execution
- a standalone ML prediction product built around DrivAerML-PCTR

---

## 3. Product Goal

Create a production-grade runtime harness that can safely consume structured geometry intelligence and run governed CFD preparation, validation, and execution flows with:

- explicit handoff contracts
- deterministic physics-critical execution
- auditable events and artifacts
- recoverable failure handling
- low architectural drift between upstream geometry reasoning and downstream runtime planning

### 3.1 Near-Term MVP Delivery Strategy

The near-term strategy is explicitly MVP-first:

- simple geometries first
- complex aircraft CAD later

The first end-to-end demo target is:

`simple geometry input -> geometry bundle export -> intake -> planning -> generation -> run -> QA -> report`

The initial fixture families should be intentionally simple and repeatable:

- straight pipe
- elbow duct
- nozzle
- simple bluff body
- simple airfoil extrusion

This is not a retreat from the long-term aircraft direction. It is the shortest path to proving that the producer/consumer bundle contract, runtime harness, QA chain, and reporting flow actually work end to end before the system takes on high-entropy aircraft geometry.

---

## 4. System Definition

## 4.1 Layer 1: Geometry Intelligence SDK

Primary home:

- upstream `aircraft-cad-report`

Responsibilities:

- analyze fragmented or noisy CAD/STL geometry
- classify CFD-relevant semantic regions
- encode repair intent without directly mutating runtime-owned assets
- export mesh strategy hints
- export boundary-condition strategy hints
- export initial field priors
- package the above into a versioned artifact bundle

Primary outputs:

- `geometry_semantics`
- `repair_plan`
- `mesh_strategy`
- `bc_strategy`
- `initial_field_priors`

This layer answers:

- What does the geometry appear to contain?
- What geometry repair intent should downstream tools respect?
- Which runtime-relevant priors can be exported safely as structured inputs?

It does not answer:

- Which exact OpenFOAM files should be edited
- Whether the final case is runnable
- Whether numerics, physics, or objectives passed downstream validation

## 4.2 Layer 2: Runtime Harness

Primary home:

- downstream `cfd-ai-workbench`

Responsibilities:

- intake and validate the geometry bundle contract
- convert geometry intelligence into planning artifacts
- generate and persist canonical runtime assets
- enforce state-machine progression
- run validation gates and recovery loops
- maintain audit history through canonical artifacts and events

Primary stages in the current harness direction:

1. Geometry intake
2. Case planning / physics planning
3. Case generation
4. Preflight validation
5. Mesh validation
6. Numerics validation
7. Physics validation
8. Objective / study review
9. Recovery or escalation

This layer owns the executable runtime truth.

## 4.3 Layer 3: LLM Intervention Layer

Primary home:

- logically above the Runtime Harness
- may be implemented through services in `cfd-ai-workbench`, but must remain policy-bounded

Responsibilities:

- interpret user mission intent into non-physics-critical study framing
- summarize intake and validation artifacts
- classify failure modes from deterministic reports
- recommend approved recovery playbooks
- generate escalation reports for human review
- produce attribution and narrative summaries for audit and operations

The LLM Intervention Layer is intentionally advisory and supervisory. It may select from approved actions, but it must not directly mutate physics-critical runtime assets outside deterministic, policy-checked adapters.

---

## 5. Current Reality vs Target Architecture

## 5.1 Current Real Architecture

Today, the real architecture already contains the beginning of this three-layer split:

- `aircraft-cad-report` contains geometry preprocessing, semantic tagging, stitching, and CFD-oriented preprocessing logic
- `cfd-ai-workbench` now contains a formal `GeometryIntakeService`
- case planning already consumes:
  - `geometry_semantics`
  - `repair_plan`
  - `mesh_strategy`
  - `bc_strategy`
  - `initial_field_priors`
- `geometry_intake_report` already exists as a first-class downstream artifact
- Step 5 generation, preflight, and mesh validation have already been pulled into service-owned governance and persistence patterns

This is an important architectural milestone: the geometry bundle is no longer a vague idea, and the runtime harness is no longer relying on hidden upstream logic.

## 5.2 What Is Still Incomplete

The architecture is not yet fully aligned because:

- the overall product narrative still drifts between "runtime harness", "development harness", and "AI full CFD"
- runner-side QA consistency is incomplete for numerics and physics validation
- intervention-layer responsibilities are not yet expressed as first-class artifacts and policies
- upstream bundle production is still more implicit than productized
- priors and data assets are not yet cleanly framed as advisory inputs

## 5.3 Target Evolution Architecture

The target architecture is:

```text
aircraft-cad-report
  -> versioned geometry bundle
  -> cfd-ai-workbench geometry intake
  -> planning artifacts
  -> deterministic case generation
  -> governed validation chain
  -> controlled recovery / escalation
  -> final reports and study outputs

LLM Intervention Layer observes and interprets artifacts across the flow,
but does not directly rewrite physics-critical runtime configuration.
```

### 5.4 MVP Demo Flow

The first architecture milestone should be demonstrated on simple geometry fixtures through one stable path:

1. simple geometry input
2. geometry bundle export from `aircraft-cad-report`
3. geometry intake in `cfd-ai-workbench`
4. case planning and physics planning
5. case generation
6. solver run
7. QA stages
8. final report

This path should be made boring and repeatable before the project optimizes for complex aircraft imports.

---

## 6. Repository Boundaries

| Repository | System Role | Owns | Must Not Own |
| --- | --- | --- | --- |
| `aircraft-cad-report` | Geometry Intelligence SDK / producer | geometry analysis, semantic understanding, repair intent, mesh and BC hints, priors export | runtime orchestration, solver execution, physics QA governance |
| `cfd-ai-workbench` | Runtime Harness / consumer | intake validation, planning, case generation, QA gates, state machine, recovery, reporting | upstream CAD intelligence internals, implicit reliance on producer-side private logic |

This split is intentional. It prevents the downstream runtime system from becoming tightly coupled to upstream implementation details and allows the geometry intelligence producer to evolve through versioned contracts rather than private code reach-through.

---

## 7. Artifact Contract as the System Backbone

The primary integration boundary between the two repositories is the geometry bundle contract.

The runtime harness must consume geometry intelligence as explicit artifacts, not as:

- hidden imports from the upstream repo
- ad hoc dictionaries
- conversational memory
- hand-copied heuristic values with no schema or lineage

### 7.1 Canonical Geometry Bundle Artifacts

- `geometry_semantics`
- `repair_plan`
- `mesh_strategy`
- `bc_strategy`
- `initial_field_priors`

### 7.2 Canonical Consumer-Derived Receipt Artifact

- `geometry_intake_report`

The first five artifacts are exported by the Geometry Intelligence SDK. The intake report is generated by the Runtime Harness as the auditable receipt that records validation results, blocking failures, warnings, and whether planning may proceed.

### 7.3 Why This Boundary Matters

This contract:

- removes hidden coupling between repositories
- allows schema versioning and compatibility checks
- lets planning consume geometry priors as first-class inputs
- creates a stable basis for recovery, escalation, and later intervention artifacts

---

## 8. Runtime Harness Requirements

## 8.1 Mandatory Runtime Behavior

The harness must:

- discover or receive canonical upstream artifacts
- validate schema version and identity consistency
- persist canonical downstream artifacts
- emit auditable started/completed/failed events
- progress through legal state-machine transitions only
- stop downstream stages when blocking artifacts are missing or invalid
- preserve recoverability by routing failures to `needs_review` or equivalent non-terminal states where appropriate

## 8.2 Deterministic Ownership

Physics-critical mutations must be owned by deterministic services and adapters such as:

- case planners
- mesh builders
- OpenFOAM case writers
- validation services

LLMs may interpret and recommend, but may not directly improvise those mutations.

## 8.3 Canonical Discovery

When later stages require prior artifacts, they should discover them from canonical runtime locations first, with compatibility fallbacks only where necessary. This reduces path threading, drift, and route-layer duplication.

---

## 9. LLM Intervention Layer

## 9.1 Why This Layer Exists

The project still benefits from LLMs, but only in the right place.

LLMs are useful when the system needs:

- mission interpretation
- artifact summarization
- failure attribution
- recovery recommendation selection
- escalation narratives for operators
- cross-stage reasoning over many reports

They are not the right tool for direct manipulation of physics-critical runtime configuration.

## 9.2 Allowed Intervention Actions

The LLM Intervention Layer may:

- analyze validation reports and identify likely root causes
- rank approved recovery playbooks
- explain why a case moved to `needs_review`
- produce a human-readable incident or escalation brief
- compare current case artifacts against prior similar runs

## 9.3 Disallowed Intervention Actions

The LLM Intervention Layer may not:

- directly rewrite OpenFOAM dictionaries
- invent unsupported boundary-condition syntax
- change solver numerics outside approved policy adapters
- bypass required QA gates
- override blocking runtime failures by narrative confidence alone

## 9.4 Future Intervention Artifacts

This layer should eventually emit its own governed artifacts, such as:

- `intervention_brief`
- `failure_attribution_report`
- `recovery_recommendation`
- `escalation_report`

These should remain advisory artifacts unless an approved deterministic executor consumes them through a bounded policy.

---

## 10. Role of DrivAerML-PCTR and Related Data Assets

DrivAerML-PCTR is not the primary product.

Its correct role is:

- a supporting data asset
- a source of priors
- a possible calibration input for heuristics or model-assisted recommendations

It may inform:

- mesh priors
- initial field priors
- similarity retrieval
- intervention-layer comparisons

It should not redefine the product into a generic CFD prediction platform or distract the near-term roadmap away from contract-driven runtime execution.

---

## 11. Near-Term Implementation Plan

## Phase 1: Simple-Geometry MVP Demo

Goals:

- prove the full producer-to-consumer runtime path on simple geometry fixtures
- keep the artifact contract stable while reducing geometry complexity
- make at least a small set of repeatable demos succeed end to end

Primary outputs:

- 3-5 simple geometry fixtures
- canonical geometry bundle export for those fixtures
- end-to-end runtime demo path:
  - input
  - export
  - intake
  - planning
  - generation
  - run
  - QA
  - report

## Phase 2: Runtime Harness Consistency on MVP Fixtures

Goals:

- finish service-owned governance and persistence patterns across remaining QA stages
- keep canonical discovery centralized
- remove route and runner duplication where it still exists
- keep the QA chain stable on the simple fixture library

Primary outputs:

- numerics validation cleanup
- physics validation cleanup
- objective/review alignment

## Phase 3: Intervention Layer Formalization Around the Demo

Goals:

- introduce governed advisory artifacts for failure attribution and escalation
- keep intervention above the physics-critical line
- add operator-facing summary outputs without bypassing deterministic gates

Primary outputs:

- intervention artifact schemas
- policy-bounded recommendation flow
- escalation/reporting integration

## Phase 4: Expand Beyond the MVP

Goals:

- extend the now-proven flow to richer geometries only after the simple demo path is stable
- add optional priors and data-assisted recommendations without changing the core product narrative
- move toward complex aircraft CAD only after the contract and runtime path have been proven on lower-entropy inputs

Primary outputs:

- broader geometry fixture coverage
- more capable priors ingestion policy
- a controlled roadmap for later aircraft CAD expansion

---

## 12. Non-Goals

The following remain out of scope for the mainline architecture:

- letting LLMs directly mutate physics-critical OpenFOAM configuration
- merging `aircraft-cad-report` and `cfd-ai-workbench` into one repo
- repositioning the project as a generic CFD ML prediction product
- replacing deterministic solvers, meshers, or validators with LLM text generation
- treating dataset acquisition as the primary product roadmap

---

## 13. Success Criteria

The direction reset is successful when:

- the system is consistently described as Geometry Intelligence SDK + Runtime Harness + LLM Intervention Layer
- upstream/downstream repo boundaries are explicit and stable
- geometry bundle artifacts are the normal handoff mechanism
- runtime stages consume canonical artifacts rather than hidden producer logic
- intervention capabilities are introduced as advisory, governed artifacts rather than direct mutation powers
- at least a small set of simple geometry demos can complete the full path from bundle export through QA and report

---

## 14. Summary

The correct long-term architecture is not "AI runs the whole CFD stack."

It is:

- an upstream Geometry Intelligence SDK that exports structured geometry understanding
- a downstream Runtime Harness that executes governed deterministic workflows
- an LLM Intervention Layer that interprets, explains, and recommends without crossing the physics-critical boundary

The delivery order is now also explicit:

- simple geometry MVP first
- complex aircraft CAD later

That framing matches the current architecture better, reduces product drift, and gives the next implementation rounds a stable target.
