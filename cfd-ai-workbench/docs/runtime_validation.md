# Runtime Validation

## Overview

This document describes how CFD-AI Workbench validates operations at runtime to ensure system integrity and result quality.

## Validation Levels

### Level 1: Pre-Flight Checks

Run before any operation starts.

#### Environment Validation

```python
def validate_environment():
    """Check runtime environment is ready."""
    checks = {
        "python_version": sys.version_info >= (3, 10),
        "database_writable": check_db_write(),
        "workspace_exists": Path("workspace").exists(),
        "openfoam_available": check_openfoam(),
    }
    return all(checks.values())
```

#### Input Validation

```python
def validate_input(case_id: int, operation: str):
    """Validate inputs before operation."""
    # Check case exists
    # Check case is in correct state
    # Check required artifacts exist
    pass
```

---

### Level 2: Operation Validation

Run during operation execution.

#### State Machine Guards

```python
VALID_TRANSITIONS = {
    "uploaded": ["cad_checked", "failed"],
    "cad_checked": ["healed", "healed_with_issues", "failed"],
    "healed": ["domain_ready", "failed"],
    "domain_ready": ["meshed", "failed"],
    "meshed": ["case_generated", "failed"],
    "case_generated": ["running", "failed"],
    "running": ["reviewed", "failed"],
    "reviewed": ["completed", "failed"],
}
```

#### Progress Validation

```python
def validate_progress(session_id: str, expected_progress: float):
    """Check operation is making progress."""
    current = get_current_progress(session_id)
    if current < expected_progress * 0.5:
        raise StalledOperationError(session_id)
```

---

### Level 3: Output Validation

Run after operation completes.

#### Artifact Validation

```python
def validate_artifact(artifact_path: Path, artifact_type: ArtifactType):
    """Validate generated artifact."""
    checks = {
        "exists": artifact_path.exists(),
        "readable": os.access(artifact_path, os.R_OK),
        "not_empty": artifact_path.stat().st_size > 0,
        "valid_schema": validate_schema(artifact_path, artifact_type),
    }
    return all(checks.values())
```

#### Result Validation

```python
def validate_result(result: BaseModel):
    """Validate operation result."""
    # Check required fields present
    # Check field values in valid range
    # Check no error flags
    pass
```

---

## Validation Schemas

### Quality Report Schema

```json
{
  "report_type": "cad_quality",
  "generated_at": "2026-03-22T10:00:00Z",
  "case_id": 1,
  "summary": {
    "total_issues": 0,
    "blocking_issues": 0,
    "warnings": 0
  },
  "issues": []
}
```

**Required Fields**:
- `report_type`: Must be "cad_quality"
- `generated_at`: ISO 8601 timestamp
- `case_id`: Integer
- `summary`: Object with issue counts

### Healing Report Schema

```json
{
  "report_type": "geometry_healing",
  "generated_at": "2026-03-22T10:00:00Z",
  "case_id": 1,
  "input_file": "input.step",
  "output_file": "healed.step",
  "summary": {
    "actions_applied": 1,
    "actions_successful": 1,
    "remaining_issues": 0
  }
}
```

### Mesh Report Schema

```json
{
  "report_type": "mesh_generation",
  "generated_at": "2026-03-22T10:00:00Z",
  "case_id": 1,
  "cell_count": 100000,
  "quality_metrics": {
    "max_skewness": 45.5,
    "non_orthogonal_count": 0,
    "min_quality": 0.8
  }
}
```

### Run Session Schema

```json
{
  "session_id": "run-20260322-001",
  "case_id": 1,
  "solver_name": "simpleFoam",
  "status": "completed",
  "started_at": "2026-03-22T10:00:00Z",
  "completed_at": "2026-03-22T12:00:00Z",
  "final_residuals": {
    "Ux": 1e-08,
    "Uy": 1e-08,
    "k": 1e-09
  }
}
```

### Sanity Report Schema

```json
{
  "report_type": "physical_sanity",
  "generated_at": "2026-03-22T10:00:00Z",
  "case_id": 1,
  "overall_passed": true,
  "risk_level": "low",
  "checks": [
    {
      "check_id": "SC-001",
      "category": "mass_conservation",
      "passed": true,
      "value": 0.001,
      "threshold": 0.01
    }
  ]
}
```

---

## Validation Utilities

### Artifact Validator

```python
from core.validation import ArtifactValidator

validator = ArtifactValidator()

# Validate a quality report
result = validator.validate(
    artifact_type=ArtifactType.QUALITY_REPORT,
    path=Path("reports/quality_report.json")
)

if not result.valid:
    print(f"Validation errors: {result.errors}")
```

### State Validator

```python
from core.validation import StateValidator

validator = StateValidator()

# Check if transition is valid
if validator.can_transition("uploaded", "cad_checked"):
    print("Transition is valid")

# Validate case is in expected state
validator.assert_state(case_id=1, expected_state="cad_checked")
```

### Result Validator

```python
from core.validation import ResultValidator

validator = ResultValidator()

# Validate run result
result = validator.validate_run_result(run_session)
if not result.valid:
    print(f"Run issues: {result.issues}")
```

---

## Validation Failures

### Handling Validation Failures

```python
class ValidationFailure(Exception):
    """Raised when validation fails."""
    def __init__(self, errors: List[str]):
        self.errors = errors
        super().__init__(f"Validation failed: {errors}")

# In service code:
try:
    validator.validate_artifact(artifact_path, artifact_type)
except ValidationFailure as e:
    logger.error(f"Validation failed: {e.errors}")
    # Record event
    events.record_event(
        case_id=case.id,
        event_type=EventType.VALIDATION_FAILED,
        message=f"Validation failed: {e.errors}",
        metadata={"errors": e.errors}
    )
    raise
```

---

## Runtime Assertions

### Critical Assertions

These assertions must pass for the system to function:

1. **Database Connection**: Must be able to read/write
2. **Workspace Writable**: Must be able to create files
3. **State Machine Consistency**: Case state must match events
4. **Artifact Integrity**: Referenced artifacts must exist

### Non-Critical Assertions

These are checked but don't block operation:

1. **OpenFOAM Available**: Checked at runtime start
2. **GMSH Available**: Checked when mesh is needed
3. **OCC Available**: Checked when geometry is needed

---

## Monitoring

### Health Check Endpoint

```
GET /api/v1/health
```

Response:
```json
{
  "status": "healthy",
  "checks": {
    "database": "ok",
    "workspace": "ok",
    "openfoam": "available"
  }
}
```

### Validation Metrics

Track these metrics for system health:

| Metric | Description | Alert Threshold |
|--------|-------------|-----------------|
| `validation_failures_total` | Count of validation failures | > 10/hour |
| `artifact_schema_errors` | Schema validation failures | > 5/hour |
| `state_inconsistencies` | State machine violations | Any |

---

## Best Practices

1. **Always validate inputs** before processing
2. **Validate outputs** before recording success
3. **Log validation failures** with full context
4. **Use schema validation** for all JSON artifacts
5. **Check environment** before long-running operations
6. **Implement timeouts** for all validation checks
