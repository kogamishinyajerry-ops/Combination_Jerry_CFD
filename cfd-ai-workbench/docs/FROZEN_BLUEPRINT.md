# Frozen Blueprint

> Purpose: freeze the project's core architecture and long-term thesis so iteration can continue without strategic drift.
> This document should change rarely and only for explicit architecture-level decisions.

## Frozen Thesis

The project's highest-value output is not "CFD automation."
It is a governed system pattern for coupling AI with a physics-critical engineering workflow in a way that remains:

- reliable
- controllable
- auditable
- extensible
- capable of accumulating knowledge

CFD is the first proving ground.
The deeper asset is the architecture and operating logic.

## Frozen System Chain

The core chain is frozen as:

1. geometry understanding
2. contract / bundle export
3. runtime intake and planning
4. mesh and case generation
5. solver execution
6. QA gate chain
7. advisory-only intervention
8. delivery / promotion decision
9. case learning and knowledge accumulation

That chain is the architectural backbone.
Future work may deepen individual stages, but must not casually collapse or bypass them.

## Frozen Architectural Invariants

### 1. Dual-repo boundary stays explicit

- `aircraft-cad-report` is the producer repo
- `cfd-ai-workbench` is the runtime repo

Producer owns geometry-side truth and bundle contract production.
Runtime owns planning, execution, QA, benchmarking, delivery, and learning.

### 2. Bundle contract remains the producer/runtime seam

The producer/runtime handoff stays artifact-driven.
Upstream meaning must arrive through explicit artifacts, not hidden runtime coupling.

### 3. Runtime remains service-owned and stage-governed

Planning, generation, execution, validation, and intervention must remain separable runtime services.
No stage should become a hidden monolith.

### 4. Intervention remains advisory-only by default

AI or policy layers may interpret, prioritize, escalate, and recommend.
They must not silently perform physics-critical mutations.

### 5. QA remains a gate chain, not a cosmetic checklist

The QA stages are part of the runtime control plane.
They are not optional reporting decoration.

### 6. Validation and delivery are not the same thing

Benchmark comparison, QA pass/fail, operator approval, and delivery/promotion are related but distinct decisions.
They must remain distinct in logic and artifacts.

### 7. A case is only learned after structured ingestion

A successful run does not become durable project capability until it is converted into a structured learning entry with boundaries and evidence.

### 8. Demo assets must not overwrite baseline truth

Presentation assets may improve visibility and storytelling.
They must not replace, obscure, or falsify baseline evidence.

### 9. Paper reproduction is a governed mainline, not a side quest

Paper-aligned work must flow through screening, case alignment, runtime execution, validation, and learning.
It should not live forever as disconnected notebooks or one-off scripts.

## What Is Allowed To Change Normally

The following may change without a blueprint rewrite:

- which mainline is currently top priority
- which paper candidate is next
- which benchmark case is active
- which learning entry was most recently added
- whether a workstream is blocked, active, or paused

Those belong in the status board, not here.

## What Requires Explicit Blueprint Change

Only change this document when one of the following changes:

- the core repo boundary
- the core producer/runtime seam
- the intervention execution boundary
- the definition of the system backbone
- the strategic thesis about what the project fundamentally is

## Current Strategic Non-Goals

The blueprint currently rejects these as top-level direction:

- becoming only a demo-and-presentation project
- turning intervention into direct automatic execution
- treating generated workspace evidence as long-term memory by default
- optimizing for more fixtures before the learning loop starts to close
- pretending CFD-specific implementation details are the real long-term moat

## Blueprint Reading Rule

If a future thread wants to do something that feels productive but pushes against any invariant above, that thread should first justify whether the blueprint itself should change.

If not, the blueprint wins.
