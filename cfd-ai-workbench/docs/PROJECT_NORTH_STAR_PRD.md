# Project North Star PRD

> Purpose: define the deepest north-star product requirement for the project at its current stage.
> This document is the best single briefing document for a new session thread that needs to take over command without re-deriving the project's value proposition.
> Last updated: 2026-03-30

## 1. North-Star Thesis

The project's highest-value output is not "automatic CFD."

The real product is a governed architecture for coupling AI with a physics-critical engineering workflow so that the system becomes:

- reliable enough to trust stage-by-stage evidence
- controllable enough to keep AI above the physics-critical boundary
- extensible enough to absorb new case families and new engineering domains
- auditable enough to explain why a result can or cannot proceed
- capable of continuous growth through structured case learning

CFD is the first proving ground, not the final boundary of the product idea.

## 2. Product Vision

Build a governed engineering-intelligence system that can:

1. understand upstream geometry intent through explicit artifacts
2. turn that intent into executable runtime planning and case generation
3. validate execution through explicit QA gate chains
4. support advisory-only escalation and operator-visible recovery guidance
5. decide whether results are ready for promotion, delivery, or further review
6. convert successful cases into durable structured knowledge
7. use accumulated knowledge to improve future planning and governance decisions

This is the long-term flywheel.

## 3. What The Project Is

At its current deepest level, the project is:

- a governed AI x CFD methodology prototype
- moving toward a platform embryo
- centered on the chain:
  - geometry understanding
  - bundle contract
  - runtime planning
  - solver execution
  - QA gating
  - advisory intervention
  - delivery / promotion judgment
  - case learning

It is not just:

- an OpenFOAM automation wrapper
- a benchmark gallery
- a collection of demos
- a generic LLM agent that edits physics files directly

## 4. Primary System Value

### Value layer A: immediate CFD value

- repeatable producer -> consumer -> runtime pipeline
- governed runtime execution
- benchmark-aware validation
- explicit case-learning artifacts

### Value layer B: deeper transferable value

- producer/runtime separation via contract bundle
- QA as a state machine instead of a loose checklist
- advisory-only AI boundary in a physics-critical system
- delivery and promotion as governed decisions
- case learning as structured memory, not chat residue

Layer B is the true moat candidate.

## 5. Primary Users And Beneficiaries

### Engineering builder / maintainer

Needs:

- a stable architecture
- clear repo boundaries
- replayable cases
- no hidden physics mutations

### Reviewer / operator

Needs:

- traceable artifacts
- explicit QA outcomes
- bounded intervention guidance
- promotion/delivery clarity

### Strategic evaluator

Needs:

- evidence that the project is more than a demo
- proof that the system can learn and improve
- proof that the architecture can transfer beyond CFD

## 6. Core Product Requirements

### R1. Governed dual-repo architecture

The system must preserve:

- `aircraft-cad-report` as producer
- `cfd-ai-workbench` as runtime
- explicit artifact seam between them

### R2. Artifact-driven producer/runtime handoff

The runtime must consume structured upstream meaning through a contract bundle rather than hidden coupling.

### R3. Service-owned runtime chain

Planning, generation, execution, QA, intervention, benchmarking, and learning must remain explicit stages with clear ownership.

### R4. QA must remain gate-bearing

QA cannot degrade into post-hoc reporting only.
It must remain part of the runtime control logic.

### R5. Intervention must remain advisory-only

AI/policy layers may interpret and guide.
They must not directly perform physics-critical execution changes as the default pattern.

### R6. Validation and benchmark logic must stay honest

The project must distinguish:

- raw solver success
- QA success
- benchmark comparison
- partial validation
- delivery/promotion readiness

### R7. Paper reproduction must be a governed mainline

New paper-aligned work must move through:

- candidate screening
- case blueprinting
- implementation
- validation
- learning ingestion

### R8. Case learning must become a real flywheel

The system must not stop at writing learning entries.
At least one real consumer must read them and influence future behavior in an advisory-only way.

### R9. Demo assets must remain subordinate to truth

Presentation and visibility assets may help understanding, but they must never outrank baseline evidence or invent validation.

## 7. Current Maturity Read

The project currently sits at:

- methodology prototype
- approaching platform embryo

What is already strong:

- dual-repo split
- governed runtime logic
- benchmark anchor
- paper candidate normalization
- case learning ingestion MVP
- navigation/governance layer

What is still incomplete:

- first real learning consumer
- first new-paper implementation beyond BFS
- producer-side extensibility refactor

## 8. Current Strategic Priorities

### Priority 1

Close the first real learning loop by making planning consume case learning entries as advisory hints.

### Priority 2

Implement the first new 2020+ paper reproduction, starting from the lid-driven cavity blueprint.

### Priority 3

Reduce fixture-specific producer hardcoding so the system can absorb new case families without architectural debt exploding.

## 9. Explicit Non-Goals Right Now

Do not treat these as current primary goals:

- more demo pages for their own sake
- over-polishing presentation surfaces
- claiming LLM-native intervention before the code supports it
- broadening to many new papers before the first new paper is implemented
- pushing into high-complexity geometry before current producer patterns are stabilized

## 10. Success Conditions

The project is moving in the right direction when:

- a new session can orient itself from docs rather than thread memory
- a new paper can move from normalized candidate -> blueprint -> implementation -> validation -> learning
- knowledge entries are not only written but read by planning or another governed consumer
- benchmark and demo lines stay honest and distinct
- architecture remains stable while workstreams continue to expand

## 11. New-Thread Reading Order

If a new session thread is taking over command, read in this order:

1. [`PROJECT_NORTH_STAR_PRD.md`](./PROJECT_NORTH_STAR_PRD.md)
2. [`FROZEN_BLUEPRINT.md`](./FROZEN_BLUEPRINT.md)
3. [`PROJECT_STATUS_BOARD.md`](./PROJECT_STATUS_BOARD.md)
4. [`DEFINITION_OF_DONE.md`](./DEFINITION_OF_DONE.md)
5. whichever domain doc matches the current mission:
   - [`PAPER_REPRODUCTION_PROGRAM.md`](./PAPER_REPRODUCTION_PROGRAM.md)
   - [`CASE_LEARNING_LOOP_MVP.md`](./CASE_LEARNING_LOOP_MVP.md)
   - [`CFD_PAPER_CANDIDATE_INDEX.md`](./CFD_PAPER_CANDIDATE_INDEX.md)
   - [`LID_DRIVEN_CAVITY_CASE_BLUEPRINT.md`](./LID_DRIVEN_CAVITY_CASE_BLUEPRINT.md)
6. [`CFD_HARNESS_AGENT_HANDOFF.md`](./CFD_HARNESS_AGENT_HANDOFF.md) only after the above

## 12. Command Handoff Rule

When command is handed to a new session, that session should:

1. restate the current north-star in one paragraph
2. restate the current active priority from the status board
3. explicitly name what it will not touch this round
4. then execute one bounded mainline task

That is the current project command standard.
