# Tracked Generated Rationalization

## Purpose

This document closes one specific governance question:

How should the producer-side generated directories below be treated going forward?

- `semantic_teaching_docs_v2/`
- `training_results/`
- `training_results_v2/`
- `training_results_v3/`

This is a decision document, not a delete script.
No directory is removed or untracked in this round.

## Decision Summary

| Directory | Current role | Current consumers | Final decision now | Why |
|-----------|--------------|-------------------|--------------------|-----|
| `semantic_teaching_docs_v2/` | derived teaching-doc snapshots from V3 consistency results | `train_f35.py`, `train_ah64_apache.py`; written by `cad_semantic_analyzer.py` | `KEEP_AS_TRACKED_SNAPSHOT` | still an active input surface for current honest-training flows |
| `training_results/` | mixed early-phase outputs and historical per-model results | `phase2_training.py`, `adversarial_training.py`; written by legacy training scripts | `KEEP_AS_TRACKED_SNAPSHOT` | contains phase-level inputs still read directly by current scripts |
| `training_results_v2/` | V2 semantic-stage outputs | no current readers found; written by `train_batch_v2.py` | `UNTRACK_AND_REGENERATE` | currently behaves like a historical intermediate output, not an active shared input; execution readiness is tracked separately |
| `training_results_v3/` | active consistency and honest-training output set | `cad_semantic_analyzer.py`, `generate_combined_reports.py`, `generate_phase5_reports.py`, `generate_assembly_reports.py`, `generate_f35_report.py`, `generate_ah64_report.py`, `generate_turbine_report.py`, `train_turbine_turbofan.py`, `viewers/turbofan_viewer.html`; written by `train_semantic_v3.py` and honest-training scripts | `KEEP_AS_TRACKED_SNAPSHOT` | it is still the active reporting/training input surface |

## Consumer Inventory

### `semantic_teaching_docs_v2/`

- Writer:
  - `cad_semantic_analyzer.py`
- Readers:
  - `train_f35.py`
  - `train_ah64_apache.py`
- Relationship:
  - one-to-one derived from `training_results_v3/*_consistency_results.json`
  - currently consumed as direct input, not as optional history

### `training_results/`

- Writers:
  - `train_batch.py`
  - `train_apache.py`
  - `train_turbofan_v2.py`
- Readers:
  - `phase2_training.py` reads `phase1_training_results.json`
  - `adversarial_training.py` reads `phase1_initial_drawing.json`
- Interpretation:
  - the directory is too broad, but it still contains files that function as pipeline inputs

### `training_results_v2/`

- Writer:
  - `train_batch_v2.py`
- Readers:
  - none found in repo-wide search outside the directory itself
- Interpretation:
  - this is the clearest candidate for future untracking because it currently behaves as a historical intermediate result set
  - readiness closure is recorded separately in `TRAINING_RESULTS_V2_UNTRACK_READINESS.md`
  - current execution recommendation is `READY_TO_EXECUTE_UNTRACK_AFTER_OWNER_SIGNOFF`

### `training_results_v3/`

- Writers:
  - `train_semantic_v3.py`
  - `train_f35.py`
  - `train_ah64_apache.py`
  - `train_turbine_turbofan.py`
- Readers:
  - `cad_semantic_analyzer.py`
  - `generate_combined_reports.py`
  - `generate_phase5_reports.py`
  - `generate_assembly_reports.py`
  - `generate_f35_report.py`
  - `generate_ah64_report.py`
  - `generate_turbine_report.py`
  - `viewers/turbofan_viewer.html`
- Interpretation:
  - this is still an active shared input/output plane, not just frozen history

## Decision Rationale

## Why generated does not automatically mean "delete"

Generated content falls into at least three materially different buckets:

1. active tracked snapshots still consumed by current scripts
2. curated fixtures that are intentionally versioned
3. disposable outputs that can be regenerated on demand

Only the third bucket is a safe untracking target by default.

## Why these directories do not all get the same policy

### `semantic_teaching_docs_v2/`

This directory is derived, but it is not dead.
Current honest-training scripts still load specific files from it directly, so the lowest-risk choice is to keep it tracked until those consumers are migrated.

### `training_results/`

This directory is messy, but not dead.
It mixes legacy model outputs with phase-level files that are still read directly by downstream scripts.
That means it cannot be treated as pure historical noise yet.

### `training_results_v2/`

This is the only directory with a clean "writer but no reader" profile.
That makes it the best candidate for future untracking and regeneration.
It should not stay permanently ambiguous.

### `training_results_v3/`

This directory is still part of the current reporting and honest-training path.
Even though it is generated, it is not yet safe to treat as disposable runtime output.

## Preconditions For Future Untracking

### Before untracking `semantic_teaching_docs_v2/`

- honest-training consumers must stop reading files from the tracked directory directly
- a documented regeneration step must exist from `training_results_v3/` to the required teaching-doc payloads
- the expected snapshot shape must be captured in docs or fixtures

### Before untracking `training_results/`

- `phase1_training_results.json` and `phase1_initial_drawing.json` must either:
  - move behind a documented regeneration step, or
  - be intentionally promoted into a smaller fixture/snapshot location
- historical per-model outputs must be separated from still-consumed phase inputs

### Before untracking `training_results_v2/`

- record the regeneration entrypoint (`train_batch_v2.py`)
- confirm no hidden operational workflow depends on checked-in V2 payloads
- record whether replay validation is waived or explicitly requested
- optionally preserve one minimal semantic-results fixture if future regression coverage needs it

### Before untracking `training_results_v3/`

- report generators, viewer assets, and honest-training scripts must stop assuming tracked V3 files already exist
- a reproducible bootstrap sequence must be documented
- the consumer graph must be narrowed or stabilized first

## Future Desired End State

| Directory | Desired long-term state |
|-----------|-------------------------|
| `semantic_teaching_docs_v2/` | eventually `UNTRACK_AND_REGENERATE`, but only after consumer migration |
| `training_results/` | split decision later: keep a minimal consumed snapshot or fixture, move the rest toward archive/untracking |
| `training_results_v2/` | `UNTRACK_AND_REGENERATE` |
| `training_results_v3/` | keep tracked until its consumer surface is intentionally reduced |

## This Round's Non-Actions

- no directory deletion
- no bulk untracking
- no training logic edits
- no report-generation changes
- no demo/runtime/benchmark changes

## Final Conclusion

The rationalization decision is now explicit:

- keep `semantic_teaching_docs_v2/` tracked for now
- keep `training_results/` tracked for now
- mark `training_results_v2/` as the first future untracking target
- keep `training_results_v3/` tracked for now

This closes the ambiguity without taking on the risk of breaking the current training and reporting chain.
