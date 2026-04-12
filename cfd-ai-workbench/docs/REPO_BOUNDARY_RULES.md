# Repo Boundary Rules

## Purpose

This document defines the operational boundary between the producer repo and the runtime repo.
If a future change conflicts with these rules, the change must be treated as a migration proposal, not as a casual cleanup.

## Boundary Summary

| Concern | Producer repo: `aircraft-cad-report` | Runtime repo: `cfd-ai-workbench` |
|--------|--------------------------------------|----------------------------------|
| Geometry bundle contract | Owns canonical schema/models in `services/cad/sdk/` | Consumes the contract |
| Simple-geometry fixture source | Owns `tests/fixtures/simple_geometry/` | Must not fork fixture truth into runtime docs/workspace |
| Versioned bundle fixtures | Owns `tests/fixtures/geometry_bundle/` | May consume for validation, but does not own their canonical shape |
| Bundle export entrypoint | Owns `scripts/export_simple_geometry_bundle.py` | Calls producer entrypoint, does not replace it |
| Runtime intake/planning/generation | Does not own | Owns |
| Solver execution and QA | Does not own | Owns |
| Benchmark replay evidence | Does not own | Owns |
| Demo docs and presentation assets | Does not own | Owns |

## Canonical Flow

1. The producer repo exports the canonical bundle.
2. The runtime repo consumes that bundle and runs intake, planning, case generation, execution, and QA.
3. Runtime evidence is written to runtime-owned workspace and demo asset locations.
4. Presentation layers are assembled from runtime-owned docs plus selected generated or manual evidence.

## Rules That Must Hold

### 1. Producer fixtures stay upstream

- `aircraft-cad-report/tests/fixtures/simple_geometry/` is the source of truth for named simple-geometry fixtures.
- `aircraft-cad-report/tests/fixtures/geometry_bundle/` remains the source of truth for versioned bundle fixtures used by producer-side tests.
- Runtime outputs must never be promoted into these directories without an explicit fixture-promotion change.

### 2. Runtime evidence stays downstream

- `cfd-ai-workbench/workspace/` is runtime evidence only.
- `workspace/simple_geometry_regression/` is run evidence, not fixture source.
- `workspace/simple_geometry_benchmarks/` is benchmark evidence, not contract truth.
- `workspace/interactive_demo/` is runtime/demo output, not producer-owned source.

### 3. Runtime overlays are allowed only on runtime copies

The runtime repo may apply replay- or demo-specific overlays to a bundle copy created under a run directory, for example mesh-strategy tuning used by regression or benchmark replay.

Those overlays:

- must happen on runtime-owned bundle copies
- must not rewrite producer-owned fixture sources
- must not be backfilled into producer fixtures implicitly

### 4. External-domain ownership belongs to runtime

For external-flow simple-geometry cases, the upstream bundle owns body-wall and semantic intent, while runtime owns downstream execution concerns such as outer-domain patches needed for OpenFOAM case generation and QA.

### 5. Docs and presentation assets belong in runtime

The following stay in `cfd-ai-workbench`:

- stakeholder-facing docs
- authored HTML presentation pages
- live-demo runbooks
- manual screenshots and recordings
- generated demo evidence boards or monitor payloads

These are delivery-layer artifacts, not producer contract assets.

### 6. Producer-side derived assets do not become downstream contract truth

`semantic_teaching_docs_v2/`, `training_results*/`, and `output/` are producer-side derived outputs.
They may support training, review, or reporting, but they are not part of the runtime bundle contract.

### 7. Local worktree state is never authoritative

`.claude/worktrees/...` may contain useful local experiments or divergent generated directories.
It must never be treated as proof that root repo structure should match it.

### 8. Local environment files are never contractual

`ov.conf` and similar machine-local symlinks are environment setup concerns.
They must not be used to encode cross-repo structure decisions.

## Explicit No-Go Actions

- Do not move runtime `workspace/` content into the producer repo.
- Do not copy producer fixture truth into runtime docs or workspace and then maintain the copies manually.
- Do not delete `docs/demo_assets/manual/` because an inventory or stale note called it empty.
- Do not untrack `semantic_teaching_docs_v2/` until training-script consumers are deliberately migrated.
- Do not merge `.claude/worktrees/` content into root structure by inspection alone.

## This Round's Boundary Decisions

- Keep producer and runtime core code where it already lives.
- Land governance rules first.
- Treat tracked generated snapshots separately from disposable generated workspaces.
- Defer any high-risk directory migration until after these rules have been stable in use.
