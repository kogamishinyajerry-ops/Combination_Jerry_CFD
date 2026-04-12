# Definition Of Done

> Purpose: define what "done" means for the project's major workstream types.
> A task is not done because it feels complete. It is done only when the relevant criteria below are satisfied.

## Global Done Rules

Every task class inherits these baseline rules:

1. The output must exist as a real artifact, not just a chat claim.
2. Evidence and scope boundaries must be explicit.
3. Any new durable rule must update the correct memory home.
4. The status board must be updated if the task changes project state.
5. Honesty boundaries must remain visible; partial completion must be labeled as partial.

## Task Classes

### 1. Governance / Architecture Task

Done when:

- the governing document exists in `docs/`
- the affected source-of-truth docs are cross-linked
- the scope boundary is explicit
- the task does not leave contradictory rules behind

Not done when:

- the decision only exists in handoff or chat
- the new rule conflicts with an older doc that was not updated

### 2. Case Blueprint Task

Done when:

- the target case has a clear identity and role
- producer mapping, runtime mapping, validation mapping, and learning potential are written down
- current capabilities vs missing capabilities are separated
- implementation is phased, with clear success gates

Not done when:

- the document is just a paper summary
- the implementation path is still hand-wavy

### 3. Runnable Case Implementation Task

Done when:

- the case has a real execution path in the current runtime
- the run produces traceable runtime artifacts
- QA completes with an explicit outcome
- the case can be rerun from a defined entrypoint

Not done when:

- only geometry or docs exist
- there is no repeatable entry command
- the case ran once but left no stable evidence chain

### 4. Benchmark / Validation Task

Done when:

- current vs reference structure is explicit
- the comparison source is traceable
- the result is labeled as full, partial, or placeholder honestly
- validation outputs are stored in reusable artifacts

Not done when:

- benchmark language is used without traceable reference evidence
- validation claims are only visual and not structured

### 5. Learning Entry Task

Done when:

- the entry is built from real artifacts, not hand-authored fiction
- core fields are populated
- applicability boundaries and limit lessons are explicit
- evidence links point back to auditable artifacts

Not done when:

- the entry has no evidence chain
- the case failed QA but was still "learned"
- only success is written and limits are missing

### 6. Knowledge-Consumer Task

Done when:

- a real system consumer reads learning entries
- the consumer behavior changes in an advisory-only, explainable way
- the output can point back to the supporting knowledge entry
- the integration does not silently mutate physics-critical state

Not done when:

- the learning loop still only writes entries but nobody reads them
- the consumer is only hypothetical or documented

### 7. Demo / Presentation Task

Done when:

- the asset improves understanding of a real system state
- it does not contradict baseline evidence
- the source of the evidence is clear
- the asset is in the correct handwritten/manual/generated class

Not done when:

- the asset is visually polished but semantically wrong
- the asset mixes unrelated cases or fakes validation closure

### 8. Cleanup / Rationalization Task

Done when:

- the ownership and policy decision are explicit
- consumers are checked before any removal or untracking
- the change does not silently break current workflows
- the durable policy is written into governance docs

Not done when:

- the cleanup decision is driven only by aesthetics
- generated-vs-tracked choices remain ambiguous after the task

## Mandatory Completion Questions

Before calling a task done, answer:

1. What real artifact now exists?
2. What evidence proves the task worked?
3. What remains explicitly out of scope?
4. Which durable document was updated?
5. Did this change the project status board?

If any answer is missing, the task is likely not done.
