# P2-M2B: Real Fixtures & Integration/Regression Strengthening

## Status: IN_PROGRESS

## Overview

P2-M2B strengthens the test infrastructure with realistic fixtures and comprehensive integration/reg regression tests.

## Goals
1. Make fixtures more realistic and closer to real CFD engineering workflows
2. Add integration tests for service-level interactions
3. Add regression tests for schema stability and4. Define golden artifacts and comparison strategies
5. Establish fixture organization standards

## Current State Analysis
### Existing Test Structure
```
tests/
├── conftest.py          # Basic fixtures (sample_project, sample_case, db_session)
├── fixtures/
│   ├── __init__.py        # Empty placeholder
│   └── cad/
│       └── __init__.py    # Empty placeholder
├── smoke/               # 28 tests, API health + import checks
├── integration/           # 1 test (end-to-end)
├── regression/            # 1 test (artifact schema)
├── unit/
│   └── core/
│       └── test_governance.py  # Governance unit tests
└── services/
    ├── cad_quality_gate/
    ├── geometry_healer/
    ├── domain_builder/
    ├── mesh_builder/
    ├── case_planner/
    ├── foam_case_generator/
    └── ...
```

### Current Fixture Gaps
| Fixture Type | Current State | Gap |
|-------------|---------------|-----|
| CAD Files | Only empty `__init__.py` | No actual STEP/STL files |
| Healed Geometry | Not present | No healed geometry fixtures |
| Domain Files | Not present | No boundary/region fixtures |
| Mesh Files | Not present | No mesh fixtures |
| OpenFOAM Cases | Not present | No case directory fixtures |
| Log Files | Not present | No solver log fixtures |
| Report Files | Not present | No report templates |
| Error Cases | Not present | No broken/error state fixtures |

## Required Fixtures for P2-M2B

### 1. CFD Workflow Fixtures
```
tests/fixtures/
├── cad/
│   ├── simple_external_flow.step    # Simple external flow geometry
│   ├── simple_internal_flow.step    # Simple internal flow geometry
│   └── broken_geometry.step        # Geometry with known issues
├── healed/
│   ├── simple_external_flow_healed.step
│   └── simple_internal_flow_healed.step
├── domains/
│   ├── simple_external_flow_domain.json
│   └── simple_internal_flow_domain.json
├── meshes/
│   ├── simple_external_flow_mesh.tar.gz
│   └── quality_mesh_sample.tar.gz
├── openfoam_cases/
│   ├── simple_external_flow_case/
│   │   ├── 0/
│   │   ├── constant/
│   │   ├── system/
│   │   └── README.md
│   └── broken_case/
│       └── missing_files/
├── logs/
│   ├── simplefoam_converged.log
│   ├── simplefoam_diverged.log
│   └── simplefoam_timeout.log
├── reports/
│   ├── quality_report.json
│   ├── healing_report.json
│   ├── mesh_report.json
│   ├── case_plan.json
│   ├── solver_readiness.json
│   ├── sanity_report.json
│   └── final_report.md
└── error_cases/
    ├── broken_mesh/
    ├── broken_boundary_conditions/
    ├── runtime_divergence/
    └── high_risk_sanity/
```

### 2. Database Fixtures
```python
# In tests/conftest.py or tests/fixtures/database.py
@pytest.fixture
def sample_project_with_cases(db_session) -> Project:
    """Project with multiple cases in different states."""

@pytest.fixture
def case_with_artifacts(db_session, sample_case) -> Case:
    """Case with pre-created artifacts."""
```

### 3. API Request/Response Fixtures
```python
# In tests/fixtures/api.py
@pytest.fixture
def quality_check_request():
    """Sample quality check request."""

@pytest.fixture
def healing_request():
    """Sample healing request."""
```

## Test Layer Definitions

### Smoke Tests (P0)
**Purpose**: Verify basic functionality works
**Location**: `tests/smoke/`
**Scope**: Single endpoint/service, happy path only
**Fixtures**: Minimal, in-memory only
**Speed**: Fast (<1s per test)

### Integration Tests (P1)
**Purpose**: Verify service interactions work
**Location**: `tests/integration/`
**Scope**: Multi-service workflows, real file I/O
**Fixtures**: Real files from `tests/fixtures/`
**Speed**: Medium (1-10s per test)

### Regression Tests (P2)
**Purpose**: Verify schemas/behaviors remain stable
**Location**: `tests/regression/`
**Scope**: Schema validation, enum stability, state transitions
**Fixtures**: JSON schemas, expected values
**Speed**: Fast (<1s per test)

## Golden Artifact Strategy

### What are Golden Artifacts?
Golden artifacts are expected outputs that tests compare against. They serve as "snapshots" of correct behavior.

### Comparison Approaches
1. **Exact Match**: For deterministic outputs (JSON schemas, enum values)
2. **Structural Match**: For outputs with timestamps/IDs (check required fields, types)
3. **Semantic Match**: For reports (check key metrics, overall status)
4. **Tolerance Match**: For numerical results (within acceptable range)

### Golden Artifact Files
```
tests/fixtures/golden/
├── quality_reports/
│   ├── simple_external_flow_expected.json
│   └── broken_geometry_expected.json
├── healing_reports/
│   └── simple_external_flow_expected.json
├── mesh_reports/
│   └── simple_external_flow_expected.json
└── sanity_reports/
    ├── low_risk_expected.json
    └── high_risk_expected.json
```

## P2-M2B Task Breakdown

### B1: Create Core Fixtures
- [ ] Create `tests/fixtures/cad/simple_external_flow.step` (or mock if OCC unavailable)
- [ ] Create `tests/fixtures/cad/simple_internal_flow.step`
- [ ] Create `tests/fixtures/cad/broken_geometry.step`
- [ ] Create fixture loading utilities in `tests/fixtures/__init__.py`

### B2: Create Healed Geometry Fixtures
- [ ] Create `tests/fixtures/healed/simple_external_flow_healed.step`
- [ ] Create `tests/fixtures/healed/simple_internal_flow_healed.step`
- [ ] Add healed geometry loading helpers

### B3: Create Domain Fixtures
- [ ] Create `tests/fixtures/domains/simple_external_flow_domain.json`
- [ ] Create `tests/fixtures/domains/simple_internal_flow_domain.json`
- [ ] Add domain fixture loading helpers

### B4: Create Mesh Fixtures
- [ ] Create `tests/fixtures/meshes/quality_mesh_sample.tar.gz` (or mock)
- [ ] Create `tests/fixtures/meshes/broken_mesh.tar.gz`
- [ ] Add mesh loading helpers

### B5: Create OpenFOAM Case Fixtures
- [ ] Create minimal `tests/fixtures/openfoam_cases/simple_external_flow_case/`
- [ ] Create `tests/fixtures/openfoam_cases/broken_case/`
- [ ] Add case loading helpers

### B6: Create Log File Fixtures
- [ ] Create `tests/fixtures/logs/simplefoam_converged.log`
- [ ] Create `tests/fixtures/logs/simplefoam_diverged.log`
- [ ] Create `tests/fixtures/logs/simplefoam_timeout.log`
- [ ] Add log parsing test helpers

### B7: Create Report Fixtures
- [ ] Create `tests/fixtures/reports/quality_report.json`
- [ ] Create `tests/fixtures/reports/healing_report.json`
- [ ] Create `tests/fixtures/reports/mesh_report.json`
- [ ] Create `tests/fixtures/reports/case_plan.json`
- [ ] Create `tests/fixtures/reports/sanity_report.json`

### B8: Create Error Case Fixtures
- [ ] Create `tests/fixtures/error_cases/broken_mesh/`
- [ ] Create `tests/fixtures/error_cases/broken_boundary_conditions/`
- [ ] Create `tests/fixtures/error_cases/runtime_divergence/`
- [ ] Create `tests/fixtures/error_cases/high_risk_sanity/`

### B9: Create Database Fixtures
- [ ] Add `sample_project_with_cases` fixture to conftest.py
- [ ] Add `case_with_artifacts` fixture to conftest.py
- [ ] Add `case_in_running_state` fixture

### B10: Create Integration Tests
- [ ] Create `tests/integration/test_cad_to_healer.py`
- [ ] Create `tests/integration/test_healer_to_domain.py`
- [ ] Create `tests/integration/test_domain_to_mesh.py`
- [ ] Create `tests/integration/test_mesh_to_case_gen.py`
- [ ] Create `tests/integration/test_case_gen_to_runner.py`
- [ ] Create `tests/integration/test_runner_to_reviewer.py`

### B11: Create Regression Tests
- [ ] Expand `tests/regression/test_artifact_schema.py`
- [ ] Create `tests/regression/test_enum_stability.py`
- [ ] Create `tests/regression/test_state_transitions.py`

### B12: Create Golden Artifacts
- [ ] Create `tests/fixtures/golden/` directory
- [ ] Add golden artifact comparison utilities
- [ ] Create initial golden artifacts from known good outputs

## Verification Commands
```bash
# Run all tests
python -m pytest tests/ -v

# Run only smoke tests
python -m pytest tests/smoke/ -v

# Run only integration tests
python -m pytest tests/integration/ -v

# Run only regression tests
python -m pytest tests/regression/ -v

# Verify fixture count
find tests/fixtures -type f | wc -l

# Check test coverage
python -m pytest tests/ --cov=services --cov=core --cov-report=term-missing
```

## Success Criteria
1. All smoke tests pass (28+)
2. All integration tests pass
3. All regression tests pass
4. Fixture files are realistic and representative
5. Golden artifact comparisons work correctly
6. No business logic changes required
7. Test execution time remains reasonable

## Notes
- Some fixtures (STEP files, mesh files) may require external tools (OCC, OpenFOAM) to create. Mock versions are acceptable for CI environments.
- Golden artifacts should be generated from known-good runs, not hand-crafted
- Integration tests should be skippable if external dependencies (OCC, OpenFOAM) are unavailable
