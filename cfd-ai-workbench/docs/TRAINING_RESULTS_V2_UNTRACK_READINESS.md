# Training Results V2 Untrack Readiness

## Purpose

This document answers one narrow question only:

Is `aircraft-cad-report/training_results_v2/` ready to be untracked from version control?

This is not an execution document.
No `git rm`, no delete, and no training logic changes are performed in this round.

## Current Conclusion

**Readiness status:** `READY_TO_EXECUTE_UNTRACK_AFTER_OWNER_SIGNOFF`

**Long-term policy remains:** `UNTRACK_AND_REGENERATE`

That means the target direction is still to remove `training_results_v2/` from version control in a future round, and the technical preflight is now closed tightly enough that only owner sign-off should block execution.

## Why the conclusion is now stronger

Repo-internal evidence is favorable:

- no repo readers were found
- no tests were found
- no doc/viewer/report entrypoints were found
- a single writer path is identifiable
- the regeneration command is explicit
- the current output shape is explicit
- `.gitignore` already blocks future re-addition of the directory by default

That shifts the remaining risk away from code and toward human workflow.
The only material unknown now is whether someone still uses the checked-in V2 payloads manually outside repo-traceable paths.

## Evidence Summary

## What writes `training_results_v2/`

Primary writer:

- `train_batch_v2.py`

Observed write pattern:

- creates `training_results_v2/`
- writes one `*_semantic_results.json` file per model

## What reads `training_results_v2/`

Repo-wide search found:

- no script readers
- no test readers
- no viewer readers
- no report-generator readers
- no user-facing project-doc entrypoints

The only non-directory reference found in code is:

- `config/constants.py` defines `TRAINING_RESULTS_V2_DIR = 'training_results_v2'`

This constant definition alone is not evidence of an active consumer.

## Current contents

The directory currently contains 9 tracked files:

- `ah-64_apache_semantic_results.json`
- `f-22_raptor_semantic_results.json`
- `f-35_lightning_ii_semantic_results.json`
- `f_a-18f_super_hornet_semantic_results.json`
- `sh-60b_seahawk_helicopter_semantic_results.json`
- `su-57_felon_semantic_results.json`
- `turbine_turbofan_engine_semantic_results.json`
- `turbofan_engine_v2_semantic_results.json`
- `turbofan_jet_engine_semantic_results.json`

These appear to be Phase 4 semantic-understanding outputs, not active contract fixtures.

## Regeneration Path

## Regeneration entrypoint

Run from the producer repo root:

```bash
cd /Users/Zhuanz/Desktop/aircraft-cad-report
python train_batch_v2.py
```

## Generation sequence

1. `train_batch_v2.py` loads the model registry from `config/models.py`
2. for each model, it opens the configured CAD asset under `data/cad_samples/sketchfab/*.glb`
3. it runs the Phase 4 semantic-understanding flow
4. it writes one JSON result file to `training_results_v2/`

## Minimum required inputs

- Python environment able to run `train_batch_v2.py`
- script dependencies used by the script:
  - `numpy`
  - `trimesh`
  - project-local `services/cad/preprocessing/*`
- model registry in `config/models.py`
- source CAD files referenced by that registry under `data/cad_samples/sketchfab/`

## Regeneration output shape

Expected output pattern:

- directory: `training_results_v2/`
- filename pattern: `<safe_model_name>_semantic_results.json`
- current known count: 9 files, matching the 9 entries in `config/models.py`

## Readiness Checklist

| Check | Status | Notes |
|-------|--------|-------|
| repo-internal script readers absent | pass | none found in scoped repo-wide search |
| test dependencies absent | pass | no tests reference the directory |
| doc/viewer/report entrypoints absent | pass | no project-doc or report-generator references found |
| writer path identified | pass | `train_batch_v2.py` is the clear writer |
| regeneration command documented | pass | documented in this file |
| minimum inputs documented | pass | registry + CAD data + Python deps identified |
| output shape documented | pass | 9 model outputs with stable naming pattern |
| off-repo/manual dependency ruled out | pending owner confirmation | repo search cannot prove this by itself |
| replay regeneration validated in a dedicated round | waived | replay is not required for this directory because no active readers remain and rerunning would mutate tracked history without protecting a live contract |
| explicit owner sign-off for isolated untrack | pending | still required before execution |

## What still blocks execution

This is the only blocker for actually untracking the directory:

1. **No execution sign-off has been recorded**
   - repo search shows no internal readers, but cannot prove nobody uses the checked-in files manually
   - untracking should happen only after an explicit "safe to remove tracked copy" owner checkpoint

## What would make it truly ready

`training_results_v2/` becomes ready to untrack when all of the following are true:

- no repo-internal readers exist
- regeneration command and required inputs are documented
- expected output count/shape are documented
- replay validation is consciously waived or explicitly requested as an extra confidence step
- owner confirms there is no off-repo/manual dependency that requires the tracked copy
- the untrack action is approved as an isolated change, not bundled with other generated-directory cleanup

## Recommended future execution order

1. Confirm with project owner that no manual/off-repo workflow still depends on the tracked V2 files
2. Record replay validation as waived unless the owner explicitly wants an additional confidence replay
3. Execute the untrack for `training_results_v2/` only
4. Leave `semantic_teaching_docs_v2/`, `training_results/`, and `training_results_v3/` untouched

## Final Decision

`training_results_v2/` is the strongest untracking candidate in the repo and is now **ready for isolated untracking after owner sign-off**.

Replay validation is intentionally **waived by default** for this directory because:

- no live repo consumers remain
- the writer and regeneration path are already clear
- the current output shape is already documented
- rerunning `train_batch_v2.py` would mutate tracked historical outputs without protecting a currently active contract

If the owner confirms there is no manual/off-repo dependency, the next round can untrack `training_results_v2/` as a single-directory change.
