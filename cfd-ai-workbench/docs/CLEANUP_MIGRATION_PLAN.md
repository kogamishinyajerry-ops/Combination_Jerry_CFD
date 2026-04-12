# Cleanup Migration Plan

## Navigation Hooks

Cleanup work now sits inside the long-horizon navigation system.

Use these documents together:

- [`PROJECT_STATUS_BOARD.md`](./PROJECT_STATUS_BOARD.md) for whether cleanup is still an active strategic line or only limited follow-up
- [`DEFINITION_OF_DONE.md`](./DEFINITION_OF_DONE.md) for when a cleanup/rationalization task can actually be called complete
- [`PERIODIC_AUDIT_SYSTEM.md`](./PERIODIC_AUDIT_SYSTEM.md) for recurring drift checks
- [`EXTERNAL_MEMORY_SYSTEM.md`](./EXTERNAL_MEMORY_SYSTEM.md) for where durable cleanup decisions belong

## Scope Of This Round

This round is a governance landing round, not a repo reshaping round.

### In Scope

- add structure-governance documents
- align handoff text with real directory state
- correct contradictory governance notes in repo entry docs
- add ignore rules for scratch/local-state paths where low-risk
- make explicit decisions for generated vs handwritten boundaries

### Out Of Scope

- moving core code across repositories
- expanding demo or benchmark coverage
- retiring tracked generated history without a regeneration plan
- merging or deleting local `.claude/worktrees/` content

## Immediate Decisions Implemented

| Item | Decision now | Why |
|------|--------------|-----|
| `docs/demo_assets/manual/` | keep | real manual evidence exists and is referenced by presentation materials |
| `.tmp/` | ignore and treat as scratch-only | not a governed project asset |
| `workspace/` | keep ignored | runtime output space, not source |
| `training_results*/` | mark generated; ignore future additions | aligns repo behavior with docs without forcing risky untracking |
| `semantic_teaching_docs_v2/` | keep tracked as `GENERATED_SNAPSHOT` | current scripts still consume it |
| `.claude/worktrees/` | ignore and treat as non-authoritative | avoids local divergence being mistaken for repo truth |
| `ov.conf` | keep as local env concern only | absolute symlink is machine-specific |

## Migration Sequence

### Phase A: Complete In This Round

- Land governance docs in `cfd-ai-workbench/docs/`
- Update handoff with structure-governance decisions
- Align producer-repo entry docs with actual generated-output policy
- Add low-risk ignore rules for scratch and local-state paths

### Phase B: Separate Follow-Up Round

Tracked generated rationalization decisions are now narrowed as follows:

- `training_results_v2/` is the first future `UNTRACK_AND_REGENERATE` target because no current readers were found
- `semantic_teaching_docs_v2/` remains tracked until honest-training consumers are migrated
- `training_results/` remains tracked until phase-level consumers are separated from legacy historical payloads
- `training_results_v3/` remains tracked until report/viewer/training consumers stop reading the directory directly

Precondition for executing any untracking step:

- the current readers for that directory have been eliminated, migrated, or intentionally replaced by a regeneration/bootstrap step

### Phase C: Only If Still Needed

Higher-risk structural migration:

- rename or relocate legacy directories
- promote selected generated snapshots into formal fixtures or manifests
- physically consolidate stale or duplicate generated trees after regeneration paths are proven

## Specific Problem Conclusions

### `docs/demo_assets/manual/` empty-directory question

Conclusion: do not delete it.

Reason:

- inventory was stale on this point
- the directory currently contains manual screenshots and recordings
- runbooks and presentation docs already depend on it

### `.tmp/`

Conclusion: do not treat it as a project asset.

Handling:

- keep local-only
- ignore in repo policy
- manual cleanup is optional and should never be part of the demo or benchmark contract

### `semantic_teaching_docs_v2/`

Conclusion: `GENERATED_SNAPSHOT`, still tracked for now.

Handling:

- no manual editing
- no untracking in this round
- revisit only when training-script consumers are refactored or replaced

### `training_results/`

Conclusion: keep tracked for now.

Handling:

- treat as a tracked snapshot directory, not a disposable output root
- preserve current phase-level consumers
- revisit only after consumed phase artifacts are split from legacy historical outputs

### `training_results_v2/`

Conclusion: future `UNTRACK_AND_REGENERATE` target.

Handling:

- do not remove in this round
- treat as historical intermediate output with no current readers
- prepare a future retirement step around `train_batch_v2.py`
- retirement preflight now closes at `READY_TO_EXECUTE_UNTRACK_AFTER_OWNER_SIGNOFF`
- replay validation may be consciously waived because no repo readers remain and a rerun would mutate tracked history without protecting an active consumer contract
- execute only after explicit owner confirmation that no off-repo/manual workflow still depends on the checked-in files

### `training_results_v3/`

Conclusion: keep tracked for now.

Handling:

- preserve current report/viewer/training consumers
- revisit only after those consumers no longer assume checked-in V3 payloads exist

### `.claude/worktrees/...` divergence

Conclusion: local divergent state, not root truth.

Handling:

- do not merge by default
- do not delete by default
- ignore as local worktree state

### `ov.conf` absolute-path risk

Conclusion: local environment file only.

Handling:

- ignore it
- document it as machine-local setup
- do not rely on repo-stored symlink behavior as part of the structure contract

## Acceptance Criteria For This Round

- four governance docs exist under `cfd-ai-workbench/docs/`
- `TRACKED_GENERATED_RATIONALIZATION.md` exists and records final per-directory decisions for `semantic_teaching_docs_v2/` and `training_results*`
- `CFD_HARNESS_AGENT_HANDOFF.md` records the new governance decisions
- producer-repo entry docs no longer falsely state that historical tracked outputs are already fully ignored
- `.tmp/` and `.claude/worktrees/` are explicitly treated as local-only state
- no core source directories are moved
- current demo, benchmark, and interactive MVP paths remain structurally intact
