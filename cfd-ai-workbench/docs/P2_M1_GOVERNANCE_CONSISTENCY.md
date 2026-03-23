# P2-M1: Event and Artifact Governance Consistency

## Status: COMPLETED

## Overview

P2-M1 implements unified event emission and Artifact registration across all CFD workflow services.

## Implementation Summary

All 10 core services now use `ServiceGovernance` for consistent event/artifact handling:

| Service | Events Emitted | Artifacts Registered |
|--------|----------------|---------------------|
| `cad_quality_gate` | CAD_CHECK_STARTED/COMPLETED/FAILED | QUALITY_REPORT |
| `geometry_healer` | HEALING_STARTED/COMPLETED/FAILED/PARTIAL | HEALING_REPORT, GEOMETRY_HEALED |
| `domain_builder` | DOMAIN_BUILD_STARTED/COMPLETED/FAILED | DOMAIN_REPORT, FLUID_DOMAIN, BOUNDARY_CANDIDATES, REGION_MAP |
| `mesh_builder` | MESHING_STARTED/COMPLETED/FAILED | MESH_REPORT, MESH_QUALITY, PATCH_MAP, MESH_FILE |
| `foam_case_generator` | CASE_GEN_STARTED/COMPLETED/FAILED | CASE_GENERATION_REPORT, BOUNDARY_MAPPING_REPORT, SOLVER_READINESS |
| `runner` | RUN_STARTED/COMPLETED/FAILED | RUN_SESSION, RUNTIME_STATUS, RESIDUAL_SUMMARY, SOLVER_LOG |
| `reviewer_corrector` | REVIEW_STARTED/COMPLETED/FAILED | REVIEW_REPORT, PATCH_RECORD |
| `postprocessor` | POSTPROCESS_STARTED/COMPLETED/FAILED | RESULTS_SUMMARY, KEY_METRICS, RESIDUAL_PLOT |
| `physical_sanity_checker` | SANITY_CHECK_STARTED/COMPLETED/FAILED | SANITY_REPORT, RISK_FLAGS |
| `reporter` | REPORT_GENERATION_STARTED/COMPLETED/FAILED | CASE_REPORT_MD, CASE_REPORT_HTML, EXECUTIVE_SUMMARY |

## Core Components

### ServiceGovernance (core/persistence/governance.py)

Unified helper for consistent event emission and artifact registration:

```python
from core.persistence import get_governance

def process(self, case_id: int, db: Session):
    gov = get_governance(db, "service_name")

    gov.emit_started(case_id, "Starting...")
    try:
        result = self._do_work()
        gov.emit_completed(
            case_id,
            "Completed",
            artifacts=[{
                "artifact_type": ArtifactType.SOME_RESULT,
                "content": result,
                "relative_path": "results/result.json",
            }]
        )
        return result
    except Exception as e:
        gov.emit_failed(case_id, f"Failed: {e}", error=e)
        raise
```

### STEP_EVENT_MAPPING

Maps service names to their corresponding EventType enums:

```python
STEP_EVENT_MAPPING = {
    "cad_quality_gate": {
        "started": EventType.CAD_CHECK_STARTED,
        "completed": EventType.CAD_CHECK_COMPLETED,
        "failed": EventType.CAD_CHECK_FAILED,
    },
    # ... (all 11 services mapped)
}
```

### PersistenceHelper (core/persistence/helpers.py)

Combined helper providing:
- `ArtifactWriter` - Dual-write to filesystem and database
- `EventRecorder` - Consistent event recording
- `SessionManager` - Session state persistence

## Testing

### Unit Tests

Located in `tests/unit/core/test_governance.py`:

```bash
python -m pytest tests/unit/core/test_governance.py -v
```

### Smoke Tests

```bash
python -m pytest tests/smoke/ -v
```

## Key Design Decisions

1. **Dual-Write Pattern**: All artifacts written to both filesystem and database
2. **Consistent Metadata**: All events include `step`, `duration_ms`, `artifact_ids`
3. **Error Handling**: Governance methods handle serialization and database errors gracefully
4. **No Business Logic Changes**: Only added event/artifact emission, no changes to business state machine

## Files Modified

- `core/persistence/__init__.py` - Export governance utilities
- `core/persistence/governance.py` - ServiceGovernance implementation
- `core/persistence/helpers.py` - PersistenceHelper, ArtifactWriter, EventRecorder
- `services/cad_quality_gate/service.py` - Added governance
- `services/geometry_healer/service.py` - Added governance
- `services/domain_builder/service.py` - Added governance
- `services/mesh_builder/service.py` - Added governance
- `services/foam_case_generator/service.py` - Added governance
- `services/runner/service.py` - Added governance
- `services/reviewer_corrector/service.py` - Added governance
- `services/postprocessor/service.py` - Added governance
- `services/physical_sanity_checker/service.py` - Added governance
- `services/reporter/service.py` - Added governance

## Files Added

- `core/persistence/governance.py` - Unified governance helper
- `tests/unit/core/test_governance.py` - Governance unit tests

## Verification Results

| Test Suite | Status |
|------------|--------|
| Smoke Tests | 28/28 PASSED |
| Governance Tests | 15/15 PASSED |

## Known Limitations

1. Some services still use manual `_write_event` calls (runner) - can be refactored in future phase
2. Integration tests require database setup - skipped in unit tests

## Next Steps (P2-M2+)

- Add retry logic with governance events
- Add metrics collection
- Add API endpoint integration
