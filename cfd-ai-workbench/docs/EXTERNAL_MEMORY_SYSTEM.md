# External Memory System

> Purpose: define where durable project memory lives so it does not remain trapped in transient threads, generated artifacts, or individual heads.

## Why External Memory Is Needed

The project now has enough artifacts that "I remember we decided that" is no longer a valid operating mode.

Durable memory must be externalized into governed documents and structured artifacts.
Otherwise the project repeats the same reasoning every few weeks.

## Memory Layers

| Memory layer | What it stores | Canonical home |
|--------------|----------------|----------------|
| Strategic memory | core thesis and hard invariants | [`FROZEN_BLUEPRINT.md`](./FROZEN_BLUEPRINT.md) |
| Operational state memory | what is active, blocked, frozen, or deferred right now | [`PROJECT_STATUS_BOARD.md`](./PROJECT_STATUS_BOARD.md) |
| Completion memory | what counts as done | [`DEFINITION_OF_DONE.md`](./DEFINITION_OF_DONE.md) |
| Audit memory | recurring review rhythm and drift triggers | [`PERIODIC_AUDIT_SYSTEM.md`](./PERIODIC_AUDIT_SYSTEM.md) |
| Structure/governance memory | repo boundary, asset classes, cleanup rules | [`PROJECT_STRUCTURE_GUIDE.md`](./PROJECT_STRUCTURE_GUIDE.md), [`REPO_BOUNDARY_RULES.md`](./REPO_BOUNDARY_RULES.md), [`ASSET_GOVERNANCE_MAP.md`](./ASSET_GOVERNANCE_MAP.md) |
| Program memory | how a cross-cutting mainline operates | [`PAPER_REPRODUCTION_PROGRAM.md`](./PAPER_REPRODUCTION_PROGRAM.md), [`CASE_LEARNING_LOOP_MVP.md`](./CASE_LEARNING_LOOP_MVP.md) |
| Research memory | normalized paper candidates and their readiness | [`CFD_PAPER_CANDIDATE_INDEX.md`](./CFD_PAPER_CANDIDATE_INDEX.md), `docs/paper_candidates/` |
| Case experience memory | structured success knowledge from real cases | `docs/examples/case_learning/` |
| Historical thread memory | implementation log and recent thread outcomes | [`CFD_HARNESS_AGENT_HANDOFF.md`](./CFD_HARNESS_AGENT_HANDOFF.md) |

## What Must Not Be Mistaken For Memory

These are valuable evidence, but they are not durable project memory by themselves:

- `workspace/`
- generated demo assets
- standalone runtime reports
- temporary chat context
- one-off screenshots

They become part of durable memory only after the correct governing document or structured entry is updated.

## Write Rules

### Rule 1: Every durable decision gets one canonical home

Do not scatter one decision across multiple places without a clear owner.
If needed, write it once and link to it elsewhere.

### Rule 2: Blueprint changes are rare

If a change is strategic but not architectural, update the status board instead of the frozen blueprint.

### Rule 3: Handoff is for continuity, not for truth ownership

Handoff may mention recent decisions, but long-lived truth must be written into the correct governing doc.

### Rule 4: Learned capability requires a learning artifact

A case is not durable memory until it has a structured learning entry or a governing document update that explains why it matters.

### Rule 5: Promotion requires memory updates

If a case is promoted into a benchmark anchor, a demo support case, or a new mainline, the relevant memory docs must be updated in the same round.

## Event-To-Memory Map

| Event | Primary update target | Secondary update target |
|------|------------------------|-------------------------|
| architecture direction changes | `FROZEN_BLUEPRINT.md` | `PROJECT_STATUS_BOARD.md` |
| current top priority changes | `PROJECT_STATUS_BOARD.md` | handoff summary |
| paper candidate is normalized or reprioritized | `CFD_PAPER_CANDIDATE_INDEX.md` | candidate manifest / paper package |
| paper case becomes runnable | `PROJECT_STATUS_BOARD.md` | `PAPER_REPRODUCTION_PROGRAM.md` or blueprint doc |
| case becomes learned | case learning entry JSON | `CASE_LEARNING_LOOP_MVP.md` if the rule changed |
| cleanup policy changes | governance doc set | status board if strategic impact exists |
| audit finds drift | status board | whichever governing doc is responsible |

## External Memory Minimum Standard

At the end of any substantial thread, check:

1. Did a durable decision happen?
2. If yes, which canonical memory home now contains it?
3. If none, is the decision still only living in handoff or chat?

If the answer to (3) is yes, the thread is not externally memorized yet.
