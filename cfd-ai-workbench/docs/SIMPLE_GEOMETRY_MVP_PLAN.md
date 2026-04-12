# Simple Geometry MVP Plan

## Purpose

This document defines the smallest end-to-end demo scope the project should optimize for next.

The goal is not broad geometry coverage.

The goal is to make one repeatable path work:

`simple geometry input -> geometry bundle export -> intake -> planning -> generation -> run -> QA -> report`

That path should be proven on simple fixtures first, then expanded later to complex aircraft CAD.

---

## 1. MVP Scope

The MVP should focus on a small fixture library that is:

- simple enough to debug quickly
- diverse enough to exercise both internal and external flow patterns
- compatible with the geometry bundle contract
- useful for showing the value of geometry intelligence rather than only raw meshing

The first target is a demo, not broad coverage. A successful MVP is one where the system can show artifact-driven, state-machine-governed execution on a handful of well-defined cases.

---

## 2. End-to-End Demo Flow

The MVP demo flow should be:

1. Provide a simple geometry fixture.
2. Export a canonical geometry bundle from `aircraft-cad-report`.
3. Run geometry intake in `cfd-ai-workbench`.
4. Convert bundle artifacts into planning inputs.
5. Generate the runtime case.
6. Run the solver with a bounded, deterministic setup.
7. Run QA stages and capture verdicts.
8. Produce a report that references the consumed bundle and runtime artifacts.

The demo is successful when this flow is repeatable and auditable, not when every possible geometry family is supported.

---

## 3. Recommended Demo Fixtures

| Fixture | Geometry Type | Required Semantic Tags | BC Strategy Suggestion | Solver / Solve Type Suggestion | Why It Matters |
| --- | --- | --- | --- | --- | --- |
| Straight Pipe | Internal flow | `inlet`, `outlet`, `wall` | velocity inlet, pressure outlet, no-slip wall | steady incompressible internal flow | Simplest proof that bundle export, intake, planning, and run all line up |
| Elbow Duct | Internal flow with turn | `inlet`, `outlet`, `wall`, `duct` | velocity inlet, pressure outlet, no-slip wall | steady incompressible internal flow | Exercises geometry-aware turning region and duct semantics |
| Nozzle | Internal flow with area change | `inlet`, `outlet`, `wall`, `duct` | velocity or total-pressure inlet, pressure outlet, no-slip wall | steady internal flow, low-complexity setup first | Exercises acceleration and varying cross-section without aircraft complexity |
| Simple Bluff Body | External flow around a primitive body | `structure`, `wall`, plus runtime-owned domain boundaries | velocity inlet, pressure outlet, farfield or symmetry outer boundaries, no-slip body wall | steady incompressible external flow | Introduces wake behavior and shows that geometry intelligence can coexist with runtime-owned domain setup |
| Simple Airfoil Extrusion | External lifting shape | `structure`, `wall`, plus runtime-owned domain boundaries | velocity inlet, pressure outlet, farfield or symmetry outer boundaries, no-slip airfoil wall | steady incompressible external flow | Closest MVP bridge toward later aerodynamics without jumping into complex aircraft CAD |

---

## 4. Fixture Notes

## 4.1 Straight Pipe

Required producer behavior:

- clear inlet and outlet identification
- wall coverage in `bc_strategy`
- simple internal-flow initialization priors

Suggested success signal:

- pressure drop is physically plausible
- QA chain passes without manual review

## 4.2 Elbow Duct

Required producer behavior:

- same tags as straight pipe plus `duct`
- mesh strategy highlights the bend region
- repair plan preserves continuity through the turn

Suggested success signal:

- runtime plan uses duct-aware refinement intent
- QA passes with geometry-aware traceability

## 4.3 Nozzle

Required producer behavior:

- inlet/outlet separation remains explicit
- duct and wall semantics remain stable through changing area
- initialization priors reflect primary flow direction

Suggested success signal:

- generated case shows expected acceleration trend
- report can explain nozzle-specific planning assumptions

## 4.4 Simple Bluff Body

Required producer behavior:

- object body is exported as `structure` and `wall`
- outer-domain boundaries may remain runtime-owned rather than producer-owned

Suggested success signal:

- body wall BCs are clear
- runtime harness can still plan external flow cleanly even when some domain boundaries are created downstream

## 4.5 Simple Airfoil Extrusion

Required producer behavior:

- airfoil surface is exported as `structure` and `wall`
- bundle remains simple and does not depend on aircraft assembly logic

Suggested success signal:

- runtime demo can show a lifting-shape case without needing full aircraft CAD preprocessing

---

## 5. MVP Must-Have vs Later

## 5.1 MVP Must-Have

- canonical bundle export for simple fixtures
- geometry intake validation against the bundle contract
- planning that consumes `mesh_strategy`, `bc_strategy`, and `initial_field_priors`
- deterministic case generation
- bounded solver run on at least a small internal-flow path and a small external-flow path
- QA and final reporting with artifact lineage
- fixture-based repeatability

## 5.2 Delayed Until After MVP

- complex aircraft CAD ingestion as a primary demo surface
- rotating machinery and blade-row runtime coverage
- rich multi-region or conjugate heat transfer workflows
- broad compressible or high-fidelity turbulence coverage
- new LLM runtime intervention features
- large-scale priors or dataset integration work

---

## 6. Recommended Implementation Order

The next implementation rounds should optimize for demo success in this order:

1. Straight pipe
2. Elbow duct
3. Nozzle
4. Simple bluff body
5. Simple airfoil extrusion

Why this order:

- the first three are internal-flow fixtures and can share a simpler runtime template
- the fourth introduces external-flow domain handling
- the fifth provides a meaningful aerodynamic bridge without jumping to complex aircraft geometry

---

## 7. What Each Repository Should Do for the MVP

## 7.1 `aircraft-cad-report`

Should focus on:

- exporting stable bundles for the simple fixtures
- keeping semantics and BC hints explicit
- producing fixtures that are easy to debug

Should not focus on yet:

- broad aircraft coverage
- data-heavy priors work
- complex ML-driven geometry reasoning

## 7.2 `cfd-ai-workbench`

Should focus on:

- making the intake-to-report path succeed on the fixture library
- keeping planning/generation/run/QA artifacts canonical
- keeping governance and recoverability visible in the demo

Should not focus on yet:

- expanding every advanced QA branch
- optimizing for complex aircraft assemblies before the demo works

---

## 8. MVP Success Definition

The MVP is successful when:

- the same small set of simple fixtures can be exported into canonical bundles
- those bundles can flow through intake, planning, generation, run, QA, and report
- the demo can explain what geometry intelligence contributed at each stage
- failures are auditable and recoverable rather than opaque

The MVP is not successful merely because the project has many geometry ambitions on paper.

---

## 9. Bottom Line

The project should now prioritize:

- simple geometry fixtures that prove the full path
- clean producer/consumer artifact flow
- boring, repeatable demo success

Complex aircraft CAD remains important, but it is the next expansion stage, not the first MVP target.
