# Periodic Audit System

> Purpose: define the recurring audit cadence that keeps architecture, evidence, status, and memory from drifting apart.

## Why Audits Matter Here

This project can drift in five different ways:

- architecture drift
- documentation drift
- evidence drift
- learning-loop drift
- demo-over-system drift

Ad hoc checking is not enough.
The project needs a repeatable audit rhythm.

## Audit Cadence

| Cadence | Scope | Main output |
|---------|-------|-------------|
| Weekly | current status and active workstream drift | status-board refresh or "no change" note |
| Biweekly | architecture and workflow drift | explicit architecture-risk snapshot |
| Monthly | evidence, learning, and reproduction progress | strategic review against frozen blueprint |
| Milestone-based | promotion or major roadmap decisions | gated promotion / pause / pivot decision |

## Weekly Audit

Run weekly when the project is active.

Questions:

1. Is the current top priority still the same?
2. Did any workstream change from active to maintenance-only, or vice versa?
3. Did any task claim completion without meeting the definition of done?
4. Did any durable decision live only in handoff and not in the memory system?
5. Are demo/presentation tasks starting to outpace system-deep tasks again?

Required update target:

- [`PROJECT_STATUS_BOARD.md`](./PROJECT_STATUS_BOARD.md)

## Biweekly Audit

Run every two weeks for architecture and governance health.

Questions:

1. Did any thread bypass the frozen producer/runtime boundary?
2. Did any new logic blur advisory-only and execution boundaries?
3. Did any generated asset start functioning as a de facto source of truth?
4. Did paper reproduction, benchmark, and learning start to duplicate each other instead of feeding each other?
5. Is producer extensibility debt getting worse?

Required update targets:

- [`PROJECT_STATUS_BOARD.md`](./PROJECT_STATUS_BOARD.md)
- [`FROZEN_BLUEPRINT.md`](./FROZEN_BLUEPRINT.md) only if an actual invariant changes
- relevant domain doc if the issue is local rather than architectural

## Monthly Audit

Run once per month as the strategy audit.

Questions:

1. Has the project moved closer to a real learning flywheel?
2. Has at least one paper reproduction line progressed meaningfully?
3. Is benchmark work still producing reusable value, or only local polishing?
4. Are we investing in the strongest moat, or in the most visible demo surface?
5. Are the current "not now" decisions still correct?

Required update targets:

- [`PROJECT_STATUS_BOARD.md`](./PROJECT_STATUS_BOARD.md)
- [`EXTERNAL_MEMORY_SYSTEM.md`](./EXTERNAL_MEMORY_SYSTEM.md) if memory routing rules changed
- `CFD_HARNESS_AGENT_HANDOFF.md` summary note for traceability

## Milestone Audit

Run at any major gate such as:

- first new-paper case implementation
- benchmark promotion
- first real learning consumer integration
- major producer/runtime seam change

Questions:

1. Was the milestone actually achieved, or only partially?
2. Which definition of done was applied?
3. What new durable decision must now be written?
4. Does the status board need a state transition?
5. Does the frozen blueprint remain unchanged?

## Red Flags That Trigger An Extra Audit

Run an unscheduled audit if any of these happen:

- a major demo/presentation push starts expanding again
- an "AI" capability is described more strongly than the code supports
- a task is called complete but has no stable artifact
- more than one thread starts using different versions of the project truth
- a case is being reused as knowledge without a formal learning entry

## Audit Writing Rule

Audits should be short and decisive.
They are not essay exercises.

Every audit should result in one of these outcomes:

- no change
- status-board update
- domain-document update
- blueprint escalation

If none of those happened, the audit probably was not concrete enough.
