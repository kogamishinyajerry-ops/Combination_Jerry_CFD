# Architecture Direction V2

## Purpose

This document is the architecture reset for the combined `aircraft-cad-report` and `cfd-ai-workbench` effort.

It exists to correct three kinds of drift:

1. product drift toward "AI does the full CFD stack"
2. repository drift where upstream and downstream responsibilities blur together
3. implementation drift where LLM behavior expands into physics-critical execution

The intended architecture is a three-layer system:

1. Geometry Intelligence SDK
2. Runtime Harness
3. LLM Intervention Layer

The implementation order is now also explicit:

- simple-geometry MVP first
- complex aircraft CAD later

---

## 1. Current Real Architecture

The current codebase already supports part of this direction:

- `aircraft-cad-report` performs geometry preprocessing, semantics, stitching, and CFD-oriented inference
- `cfd-ai-workbench` consumes a structured geometry bundle through `GeometryIntakeService`
- planning in `cfd-ai-workbench` already consumes:
  - `geometry_semantics`
  - `repair_plan`
  - `mesh_strategy`
  - `bc_strategy`
  - `initial_field_priors`
- `geometry_intake_report` is already a real downstream orchestration artifact
- Step 5 generation, preflight, and mesh validation already follow a service-owned governance and persistence pattern

This means the system has already moved away from implicit coupling. The direction reset makes that change explicit and keeps future work on that path.

What is still missing is a narrower execution priority. The next milestone should not be "cover all geometry types." It should be "prove the full flow on simple geometries first."

---

## 2. Target Architecture

```text
Geometry Intelligence SDK
  -> produces versioned geometry bundle artifacts

Runtime Harness
  -> validates intake
  -> plans runtime actions
  -> generates deterministic case assets
  -> runs governed QA and recovery

LLM Intervention Layer
  -> interprets artifacts
  -> explains failures
  -> recommends approved responses
  -> escalates when automation should stop
```

The system should always be read from left to right:

- upstream produces structured understanding
- runtime consumes and governs execution
- intervention layer interprets and supervises

For near-term execution, it should also be read from low-entropy to high-entropy geometry:

- simple geometries first
- complex aircraft assemblies later

---

## 2.1 MVP-First Delivery Strategy

The next meaningful product milestone is a simple-geometry intelligent CFD demo.

The target flow is:

`simple geometry input -> geometry bundle export -> intake -> planning -> generation -> run -> QA -> report`

Recommended first fixture families:

- straight pipe
- elbow duct
- nozzle
- simple bluff body
- simple airfoil extrusion

The point of this phase is not geometry breadth. The point is to make the producer/consumer boundary, runtime orchestration, and audit path succeed repeatedly on fixtures that are simple enough to debug quickly.

---

## 3. Layer Boundaries

## 3.1 Geometry Intelligence SDK

Primary repository:

- `aircraft-cad-report`

Owns:

- geometry semantics
- repair intent
- mesh hints
- boundary hints
- initial field priors
- bundle export packaging

Does not own:

- case state machine
- canonical runtime artifact persistence
- solver execution
- preflight, numerics, or physics QA governance

## 3.2 Runtime Harness

Primary repository:

- `cfd-ai-workbench`

Owns:

- geometry intake validation
- case planning and physics planning
- case generation
- canonical artifact persistence
- governance events
- state transitions
- QA stages and recovery flow

Does not own:

- upstream geometry implementation internals
- unbounded LLM freedom to alter runtime files

## 3.3 LLM Intervention Layer

Logical position:

- above runtime execution, below operator intent

Owns:

- interpretation
- attribution
- escalation narrative
- approved recovery recommendation selection

Does not own:

- direct physics-critical mutations
- bypass of deterministic gates
- override of blocking failures through text alone

---

## 4. Why the Artifact Contract Matters

The geometry bundle contract is the architectural seam between the two repositories.

Without that seam, the system would drift back toward:

- private code reach-through
- hidden dict passing
- inconsistent assumptions about geometry meaning
- non-auditable downstream planning behavior

With that seam, the runtime harness can:

- validate bundle integrity
- persist an intake receipt
- consume mesh, BC, and initialization priors as first-class planning inputs
- remain resilient when the upstream implementation evolves

For the MVP, that seam should first be proven on simple fixtures. The contract shape stays the same; only the geometry family is intentionally narrowed.

---

## 5. Correct Place for MiniMax / LLM Intervention

MiniMax or any similar LLM capability belongs in the Intervention Layer, not inside physics-critical mutation paths.

Correct uses:

- summarize `geometry_intake_report`
- explain why a case is blocked at preflight or mesh validation
- compare current artifacts with prior runs or known patterns
- recommend which approved recovery playbook to try next
- draft escalation notes for a human engineer

Incorrect uses:

- directly editing `fvSchemes`, `fvSolution`, turbulence dictionaries, or boundary files
- inventing solver parameters outside policy
- altering a case from failed to passed without deterministic evidence

The right mental model is:

`LLM = interpreter and recommender`

not:

`LLM = physics-critical runtime mutator`

---

## 6. Implementation Phases

## Phase 1: Simple-Geometry Demo First

Focus:

- make the geometry bundle the normal producer output on simple fixtures
- prove the full producer-to-consumer runtime path end to end
- optimize for demo success, not broad geometry coverage

## Phase 2: Runtime Harness Consistency on the MVP Path

Focus:

- finish service-owned governance and persistence cleanup across remaining QA stages
- centralize canonical artifact discovery
- reduce drift between route, runner, and service layers
- keep the QA chain stable on the small fixture library

## Phase 3: Intervention Artifact Formalization

Focus:

- add governed advisory artifacts such as attribution and escalation reports
- connect intervention to existing validation reports
- keep policy-bounded execution semantics

## Phase 4: Complex Geometry Expansion and Priors

Focus:

- extend only after the simple-geometry path is stable
- bring in external data and retrieval only as advisory priors
- attach provenance and confidence
- avoid repositioning the product as a standalone dataset or ML platform
- delay complex aircraft CAD coverage until the demo path is routine

---

## 7. Non-Goals

The direction reset explicitly rejects the following paths:

- "LLM writes OpenFOAM directly"
- "merge both repos and let boundaries disappear"
- "turn the project into a generic CFD surrogate-model platform"
- "treat DrivAerML-PCTR acquisition as the mainline product roadmap"
- "hide planning decisions in prompts or transient agent memory"

---

## 8. Decision Rules for Future Work

Future implementation work should pass the following checks:

1. Does this change strengthen the producer/consumer artifact boundary?
2. Does it keep physics-critical mutations inside deterministic services?
3. Does it improve auditability through canonical artifacts and events?
4. Does it preserve recoverability instead of collapsing failures into terminal states?
5. Does it keep LLM behavior advisory unless an approved deterministic executor consumes it?

If the answer to one of these is "no", the change is likely off-direction.

---

## 9. Bottom Line

The stable architecture is:

- upstream geometry intelligence
- downstream governed runtime execution
- bounded LLM intervention

The stable delivery order is:

- simple-geometry MVP first
- complex aircraft CAD later

That is the product direction the next implementation rounds should reinforce.
