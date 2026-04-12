# Paper Reproduction Program

## Purpose

This document turns paper reproduction into a formal development mainline for the dual-repo CFD workstream.

The goal is not "collect more papers."
The goal is to build a repeatable chain:

1. select a paper candidate with reproduction value
2. align it to a runnable case contract
3. execute it through the runtime harness
4. validate it against traceable reference data
5. turn the result into reusable project knowledge
6. decide whether it graduates into a benchmark case, a demo case, or stays as a research record

This document is program design, not case implementation.
It does not add a new paper case in this round.

## Navigation Hooks

Paper reproduction is now governed by the long-horizon navigation system rather than by local enthusiasm alone.

Use these linked documents together:

- [`FROZEN_BLUEPRINT.md`](./FROZEN_BLUEPRINT.md) to remember why paper reproduction exists in the first place
- [`PROJECT_STATUS_BOARD.md`](./PROJECT_STATUS_BOARD.md) to see whether paper reproduction is currently a top active mainline
- [`DEFINITION_OF_DONE.md`](./DEFINITION_OF_DONE.md) to decide when a blueprint, runnable case, validation package, or learning payload is actually complete
- [`PERIODIC_AUDIT_SYSTEM.md`](./PERIODIC_AUDIT_SYSTEM.md) to keep reproduction work from drifting into permanent Stage 1 planning
- [`EXTERNAL_MEMORY_SYSTEM.md`](./EXTERNAL_MEMORY_SYSTEM.md) to ensure paper decisions, validation outcomes, and learned lessons land in durable memory

## Why This Is Now A Mainline

The project already has isolated seeds of paper-aligned work:

- candidate screening in [`CFD_PAPER_REPRODUCTION_CANDIDATES.md`](./CFD_PAPER_REPRODUCTION_CANDIDATES.md)
- a paper-aligned benchmark seed in `backward_facing_step_benchmark`
- runtime benchmark execution in `scripts/run_backward_facing_step_benchmark.py`
- comparison logic in `core/benchmark/comparison.py`

What is still missing is the official lifecycle that connects those pieces.

Without a formal mainline:

- paper work stays as one-off experimentation
- validation evidence stays attached to individual scripts
- lessons learned do not become reusable engineering knowledge
- benchmark growth becomes opportunistic instead of governed

With a formal mainline, every paper-aligned effort must produce:

- a traceable case definition
- a repeatable runtime execution path
- an explicit validation result
- a reusable learning payload

## Program Boundary

### Producer repo responsibility

`aircraft-cad-report` owns:

- fixture truth when a paper-aligned case requires a new upstream simple-geometry fixture
- bundle contract changes if the case needs new producer-side schema support
- canonical exporter logic in `services/cad/sdk/`

### Runtime repo responsibility

`cfd-ai-workbench` owns:

- paper reproduction planning and documentation
- runtime execution
- validation
- benchmark comparison outputs
- lesson capture
- knowledge-ingestion drafts
- promotion decisions for benchmark/demo use

This keeps paper reproduction aligned with the established producer/runtime boundary.

## Formal Lifecycle

Paper reproduction work now follows this standard lifecycle.

### Stage 1: Paper Screening

Purpose:

- decide whether a paper is worth entering the pipeline

Minimum entry criteria:

- the reference is scientifically credible and citable
- the geometry can be mapped to current or realistically extensible fixture abstractions
- boundary conditions and target metrics are explicit enough to reproduce
- the case teaches something reusable for the project

Required output:

- candidate decision recorded against a paper shortlist entry
- initial promotion hypothesis:
  - possible benchmark case
  - possible demo case
  - research-only

Exit gate:

- the paper is accepted as a reproduction candidate with a named owner and a target case concept

### Stage 2: Case Alignment

Purpose:

- convert the paper into a runnable case definition without hand-waving

Required alignment work:

- geometry abstraction choice
- paper-to-fixture mapping
- bundle contract implications
- runtime assumptions
- validation metric selection
- known deviations from the paper

Required output:

- `case summary`

Exit gate:

- the team can point to one explicit case definition and one explicit list of paper deviations

### Stage 3: Runtime Execution

Purpose:

- run the aligned case through the normal runtime harness instead of a side script maze

Required runtime path:

- producer-side fixture or bundle export when needed
- runtime intake
- planning
- case generation
- solver execution
- QA capture

Required output:

- `reproduction report`

Exit gate:

- the case has a traceable run artifact set and a stable rerun command

### Stage 4: Validation

Purpose:

- compare runtime outputs against the paper's usable reference layer

Validation must state:

- what reference data is real vs digitized vs inferred
- which metrics are compared
- what tolerances are used
- what assumptions weaken the claim
- whether the result is only directionally aligned or quantitatively credible

Required output:

- `validation report`

Exit gate:

- the reproduction outcome is classified as:
  - failed
  - partial
  - credible benchmark candidate

### Stage 5: Learning Ingestion

Purpose:

- turn reproduction effort into reusable project knowledge instead of leaving it as raw artifacts

Learning ingestion must capture:

- what worked
- what broke
- what changed in assumptions, mesh strategy, BC strategy, or metric extraction
- what this teaches the project about future cases

Required outputs:

- `lesson learned`
- `knowledge entry draft`

Exit gate:

- a future engineer can reuse the outcome without replaying the full investigation from scratch

### Stage 6: Promotion Decision

Purpose:

- decide what operational role the case earns

Possible outcomes:

- `BENCHMARK_CASE`
- `DEMO_CASE`
- `BENCHMARK_AND_DEMO_CASE`
- `RESEARCH_RECORD_ONLY`

Promotion rules:

- benchmark promotion requires quantitative validation value and rerunnable execution
- demo promotion requires stable narrative value and presentation-safe evidence
- research-only is acceptable when the case teaches something useful but is not yet robust enough to promote

## Standard Artifact Pack

Every paper reproduction effort must produce the following artifact pack.

| Artifact | Purpose | Minimum content | Owner repo | Default class |
|---------|---------|-----------------|------------|---------------|
| `case summary` | freeze the paper-to-case mapping | citation, target phenomenon, geometry abstraction, BC mapping, metrics, deviations, promotion hypothesis | runtime | `HANDWRITTEN_DOC` |
| `reproduction report` | capture the actual run | entry command, bundle path, runtime path, solver settings, QA summary, runtime artifacts, rerun notes | runtime | `GENERATED_SNAPSHOT` or `HANDWRITTEN_DOC` wrapper around generated run evidence |
| `validation report` | explain whether the run matches the paper | reference source, metric table, tolerance, error notes, evidence grade, pass/partial/fail | runtime | `HANDWRITTEN_DOC` with referenced generated assets |
| `lesson learned` | preserve reusable engineering learning | failure modes, assumptions, mesh/BC lessons, what to reuse, what not to reuse | runtime | `HANDWRITTEN_DOC` |
| `knowledge entry draft` | prepare future ingestion into benchmark/knowledge systems | distilled rule, applicability boundary, supporting artifacts, confidence level, open questions | runtime | `HANDWRITTEN_DOC` |

## Artifact Quality Standard

### Case Summary

Must answer:

- what paper is being reproduced
- what exact case concept is being built
- what is simplified relative to the paper
- what metrics matter
- why this case is worth doing

### Reproduction Report

Must answer:

- what command or service ran
- what bundle or fixture was used
- what runtime artifacts were produced
- whether the run is rerunnable

### Validation Report

Must answer:

- what reference is being trusted
- what data is direct vs digitized vs inferred
- what comparison is quantitative vs qualitative
- whether the case is benchmark-worthy

### Lesson Learned

Must answer:

- what the project learned technically
- what should change in future case design
- what should not be over-claimed

### Knowledge Entry Draft

Must answer:

- what reusable project knowledge is extracted
- where it applies
- what evidence supports it
- what confidence and caveats remain

## Standard Promotion Logic

### Promote to benchmark case when

- the reference layer is traceable
- the runtime path is rerunnable
- validation is quantitative enough to matter
- the case teaches a reusable verification pattern

### Promote to demo case when

- the case is stable enough to show externally
- the visuals and story are clear
- the claims are bounded and honest

### Keep as research record only when

- the reproduction was still useful
- but reference quality, runtime stability, or validation closure is not yet strong enough

## What Counts As "Learning Ingestion"

Learning ingestion is not raw file accumulation.
It means the paper effort leaves behind a project-usable rule or pattern.

Examples:

- a new validated metric extraction pattern
- a new fixture abstraction that deserves standardization
- a known solver or mesh limitation for a case family
- a paper-to-runtime alignment template that future reproductions can reuse

If the output does not improve future case selection, runtime configuration, validation quality, or benchmark credibility, ingestion is incomplete.

## Current Seed Pattern

`backward_facing_step_benchmark` should now be treated as the seed example of this program, not as a one-off exception.

What it already proves:

- a paper-aligned case can be separated from a demo-oriented case
- runtime can carry a benchmark-specific execution profile
- validation artifacts can be linked to a literature reference

What it still does not provide by itself:

- a full program definition for future papers
- a standard learning-ingestion output
- a consistent promotion workflow for all future reproduction cases

## Non-Goals For This Round

- no new paper case is implemented
- no new demo UI is added
- no runtime or benchmark logic is expanded
- no producer/runtime boundary is changed

## Immediate Operating Rule

Starting now, no new paper-aligned case should be treated as complete unless it closes the full chain:

`paper candidate -> case summary -> runtime run -> validation report -> lesson learned -> knowledge entry draft -> promotion decision`

That chain is now the official development mainline for paper reproduction work.
