# Asset Governance Map

## Purpose

This map answers one question quickly: "What kind of asset is this path, and how should it be maintained?"

## Governance Table

| Path | Asset class | Tracked policy | Edit policy | Current decision |
|------|-------------|----------------|-------------|------------------|
| `docs/*.md` in `cfd-ai-workbench` | `HANDWRITTEN_DOC` | tracked | manual edits allowed | keep as authored docs |
| `docs/*.html` in `cfd-ai-workbench` | `HANDWRITTEN_DOC` | tracked | manual edits allowed | keep as authored presentation/demo pages |
| `docs/demo_assets/manual/` | `MANUAL_EVIDENCE` | tracked | manual capture/update only | keep; this is a real manual-evidence directory |
| `docs/demo_assets/generated/` | `GENERATED_SNAPSHOT` | tracked allowed | never hand-edit generated files in place | keep as generated demo snapshot set |
| `workspace/` | `GENERATED_WORKSPACE` | ignore | runtime/scripts may write; humans should not curate contents | keep ignored |
| `output/` in `aircraft-cad-report` | `GENERATED_WORKSPACE` | ignore | generated only | keep ignored |
| `training_results/` | `GENERATED_SNAPSHOT` | currently tracked | no manual curation | keep tracked for now because current scripts still read phase-level artifacts from it |
| `training_results_v2/` | `GENERATED_WORKSPACE` | currently tracked today, but targeted for future removal from version control | no manual curation | `UNTRACK_AND_REGENERATE` decision made; not executed in this round |
| `training_results_v3/` | `GENERATED_SNAPSHOT` | currently tracked | no manual curation | keep tracked for now because reports/viewers/training scripts still consume it |
| `semantic_teaching_docs_v2/` | `GENERATED_SNAPSHOT` | currently tracked | no manual editing; regenerate from upstream data when needed | keep tracked for now because current honest-training scripts consume it |
| `tests/fixtures/simple_geometry/` | `VERSIONED_FIXTURE` | tracked | deliberate manual maintenance | canonical producer fixture truth |
| `tests/fixtures/geometry_bundle/` | `VERSIONED_FIXTURE` | tracked | deliberate fixture maintenance only | keep separate from transient outputs |
| `.tmp/` | `EPHEMERAL_SCRATCH` | ignore/local | no governance promises | scratch-only |
| `.claude/worktrees/` | `LOCAL_WORKTREE` | ignore/local | local only | non-authoritative |
| `ov.conf` | `LOCAL_ENV` | ignore/local | local setup only | not a repo contract asset |

## Required Path-Level Decisions

### `docs/demo_assets/generated/`

- Classification: `GENERATED_SNAPSHOT`
- Reason: files are produced by scripts such as `generate_demo_visual_assets.py`
- Policy: may remain versioned as reviewable demo-delivery snapshots, but must never be treated as handwritten source

### `workspace/`

- Classification: `GENERATED_WORKSPACE`
- Reason: contains DBs, run directories, logs, regression evidence, benchmark outputs, and interactive demo outputs
- Policy: ignore; regenerate instead of curating

### `aircraft-cad-report/output/`

- Classification: `GENERATED_WORKSPACE`
- Reason: reports/viewers/debug payloads are produced by reporting scripts
- Policy: ignore; not a source directory

### `training_results/`

- Classification: `GENERATED_SNAPSHOT`
- Reason: mixed legacy output directory, but still contains files read directly by current scripts
- Policy: keep tracked for now; split or shrink only after consumers are migrated

### `training_results_v2/`

- Classification: `GENERATED_WORKSPACE`
- Reason: produced by `train_batch_v2.py`, with no current repo readers found
- Policy: treat as the first future `UNTRACK_AND_REGENERATE` target; do not execute removal in this round

### `training_results_v3/`

- Classification: `GENERATED_SNAPSHOT`
- Reason: active consistency/honest-training output surface used by reports, viewer assets, and downstream scripts
- Policy: keep tracked for now; future untracking requires consumer reduction first

### `semantic_teaching_docs_v2/`

- Classification: `GENERATED_SNAPSHOT`
- Reason: derived from V3 consistency results and still consumed by current honest-training scripts
- Policy: keep tracked for now; no manual editing; future untracking requires explicit regeneration plus consumer migration

## How To Distinguish Handwritten HTML/Docs From Generated Assets

Use these tests:

1. If the file is the thing humans are meant to author directly, it is handwritten.
2. If a script can recreate the file from other inputs, it is generated.
3. If the file is an HTML page under `docs/` and the project treats it as authored presentation content, it remains handwritten unless a generator explicitly owns it.
4. If the file is a PNG/JSON/TXT artifact emitted into `docs/demo_assets/generated/`, it is generated even when it looks polished enough for presentation.

Applied to the current repo:

- `CFD_INTERACTIVE_DEMO_MVP.html`
- `CFD_PROJECT_DEMO_20MIN.html`
- `CFD_PROJECT_DEMO_MONITOR.html`
- `CFD_PROJECT_CASE_GALLERY.html`

are handwritten presentation pages.

In contrast, the files under `docs/demo_assets/generated/` are generated evidence or presentation-support payloads.

## Key Corrections Relative To Raw Inventory

### `docs/demo_assets/manual/`

Inventory recorded this as an empty directory. That is no longer true and must not drive cleanup.

Current governance decision:

- keep the directory
- treat it as manual evidence
- do not delete it during structure cleanup

### `.tmp/`

Current governance decision:

- treat as scratch-only research material
- do not elevate it into docs, fixtures, or benchmark truth
- do not require it for any reproducible pipeline

### `.claude/worktrees/...`

Current governance decision:

- treat as local divergent state
- do not use it as evidence that root repo should contain the same generated folders
- inspect only when intentionally recovering local experimental work

### `ov.conf`

Current governance decision:

- treat as local environment wiring only
- never describe it as part of the portable repo contract
- do not encode cleanup decisions around its current absolute-path symlink
