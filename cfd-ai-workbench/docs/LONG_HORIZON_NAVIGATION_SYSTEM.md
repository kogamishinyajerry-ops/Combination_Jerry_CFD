# Long-Horizon Navigation System

> Purpose: establish one durable navigation layer for direction, current state, task completion, recurring audit, and external memory.
> This document is the top-level entry for the project's long-term operating system.

## Why This Exists

The project now has enough moving parts that "remembering by chat thread" is no longer safe.

It already spans:

- dual-repo producer/runtime ownership
- runtime execution and QA governance
- benchmark and paper-reproduction work
- demo and presentation assets
- case-learning ingestion

What is now missing is a stable navigation layer that answers five different questions without mixing them:

1. What is frozen and should not drift casually?
2. What is the current state right now?
3. What does "done" actually mean for each task class?
4. How do we audit drift on a cadence?
5. Where does durable project memory live?

## The Five Components

| Component | Chinese label | Purpose | Canonical document |
|-----------|---------------|---------|--------------------|
| Frozen blueprint | `冻结蓝图` | lock the architectural thesis and hard invariants | [`FROZEN_BLUEPRINT.md`](./FROZEN_BLUEPRINT.md) |
| Status board | `状态板` | record current mainlines, active priorities, and next gates | [`PROJECT_STATUS_BOARD.md`](./PROJECT_STATUS_BOARD.md) |
| Definition of done | `任务完成定义` | define completion criteria by workstream | [`DEFINITION_OF_DONE.md`](./DEFINITION_OF_DONE.md) |
| Periodic audit | `周期审计` | define recurring review cadence and drift checks | [`PERIODIC_AUDIT_SYSTEM.md`](./PERIODIC_AUDIT_SYSTEM.md) |
| External memory | `外置记忆` | define where durable decisions and evidence belong | [`EXTERNAL_MEMORY_SYSTEM.md`](./EXTERNAL_MEMORY_SYSTEM.md) |

## Source-of-Truth Order

When documents conflict, use this order:

1. [`FROZEN_BLUEPRINT.md`](./FROZEN_BLUEPRINT.md) for architecture invariants and strategic thesis
2. [`PROJECT_STATUS_BOARD.md`](./PROJECT_STATUS_BOARD.md) for current reality, priority, and next gates
3. [`DEFINITION_OF_DONE.md`](./DEFINITION_OF_DONE.md) for whether a task or workstream can be called complete
4. [`PERIODIC_AUDIT_SYSTEM.md`](./PERIODIC_AUDIT_SYSTEM.md) for recurring checks and escalation cadence
5. [`EXTERNAL_MEMORY_SYSTEM.md`](./EXTERNAL_MEMORY_SYSTEM.md) for where to write durable decisions and evidence

Supporting documents remain domain-specific and subordinate:

- [`PROJECT_NORTH_STAR_PRD.md`](./PROJECT_NORTH_STAR_PRD.md) for the deepest single-briefing product thesis and new-thread orientation
- [`PROJECT_STRUCTURE_GUIDE.md`](./PROJECT_STRUCTURE_GUIDE.md) for repo and asset boundaries
- [`PAPER_REPRODUCTION_PROGRAM.md`](./PAPER_REPRODUCTION_PROGRAM.md) for paper reproduction lifecycle
- [`CASE_LEARNING_LOOP_MVP.md`](./CASE_LEARNING_LOOP_MVP.md) for case-learning ingestion rules
- [`CFD_PAPER_CANDIDATE_INDEX.md`](./CFD_PAPER_CANDIDATE_INDEX.md) for normalized paper candidate memory
- [`CFD_HARNESS_AGENT_HANDOFF.md`](./CFD_HARNESS_AGENT_HANDOFF.md) for historical thread-level handoff context

## Operating Rules

### Rule 1: Freeze architecture, not activity

The frozen blueprint should change rarely.
The status board should change often.
Do not rewrite strategic architecture just to reflect day-to-day task churn.

### Rule 2: No task is "done" by vibe

A task is only done when its workstream-specific completion criteria are satisfied in [`DEFINITION_OF_DONE.md`](./DEFINITION_OF_DONE.md).

### Rule 3: Audits must update durable state

If an audit discovers drift, the result must be written back into:

- the status board
- the relevant domain document
- and, if the change is durable, the external memory layer

### Rule 4: Handoff is not the long-term brain

`CFD_HARNESS_AGENT_HANDOFF.md` is a useful running log, but it must not be the only place where strategic decisions live.
Durable truths belong in the navigation docs.

### Rule 5: Generated evidence does not replace governed memory

Runtime output, generated PNGs, reports, and workspace evidence are important, but they do not become project memory until the relevant governing document is updated.

## Minimal Operating Rhythm

Use this rhythm as the default:

- Before starting a major thread: read the frozen blueprint and status board
- Before declaring a task complete: check the definition of done
- At weekly/biweekly/monthly checkpoints: run the periodic audit
- After any durable decision: update the external memory home, not just the chat thread

## Immediate Adoption Rule

Starting now:

- strategic direction lives in the frozen blueprint
- current truth lives in the status board
- completion claims must follow the definition of done
- recurring discipline comes from the periodic audit system
- durable project memory must be written into the external memory system

This is the project's long-term navigation standard.
