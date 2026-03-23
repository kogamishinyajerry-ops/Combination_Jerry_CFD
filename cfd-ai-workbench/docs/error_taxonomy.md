# Error Taxonomy

## Overview

This document categorizes all known error types in CFD-AI Workbench, their causes, detection methods, and remediation strategies.

## Error Categories

### 1. CAD Geometry Errors

#### 1.1 Non-Manifold Geometry

**Code**: `GEOM_NON_MANIFOLD`

**Detection**:
- Service: `cad_quality_gate`
- Detector: `NonManifoldDetector`

**Symptoms**:
- Edges shared by more than 2 faces
- Inconsistent topology

**Remediation**:
| Auto-Fixable | Method | Success Rate |
|-------------|--------|--------------|
| Yes | `sew_faces` | 80% |
| Yes | `tolerance_repair` | 60% |
| No | Manual review | 100% |

**Impact**: Blocking - prevents mesh generation

---

#### 1.2 Open Edges

**Code**: `GEOM_OPEN_EDGES`

**Detection**:
- Service: `cad_quality_gate`
- Detector: `OpenEdgesDetector`

**Symptoms**:
- Boundary edges not forming closed loops
- Gaps in geometry

**Remediation**:
| Auto-Fixable | Method | Success Rate |
|-------------|--------|--------------|
| Yes | `sew_faces` | 70% |
| Partial | `small_feature_cleanup` | 40% |

**Impact**: Warning - may affect mesh quality

---

#### 1.3 Duplicate Faces

**Code**: `GEOM_DUPLICATES`

**Detection**:
- Service: `cad_quality_gate`
- Detector: `DuplicateDetector`

**Symptoms**:
- Multiple faces at same location
- Overlapping geometry

**Remediation**:
| Auto-Fixable | Method | Success Rate |
|-------------|--------|--------------|
| Yes | `remove_duplicates` | 95% |

**Impact**: Warning - affects mesh quality

---

#### 1.4 Small Faces

**Code**: `GEOM_SMALL_FACES`

**Detection**:
- Service: `cad_quality_gate`
- Detector: `SmallFacesDetector`

**Symptoms**:
- Faces with area below threshold
- May cause mesh quality issues

**Remediation**:
| Auto-Fixable | Method | Success Rate |
|-------------|--------|--------------|
| Partial | `small_feature_cleanup` | 50% |
| No | Manual review | 100% |

**Impact**: Warning - may affect mesh quality

---

### 2. Mesh Generation Errors

#### 2.1 Mesh Quality Failure

**Code**: `MESH_QUALITY_FAILURE`

**Detection**:
- Service: `mesh_builder`
- Check: `quality_evaluator`

**Symptoms**:
- High skewness (>85°)
- Negative volume cells
- Non-orthogonal faces

**Remediation**:
| Action | Parameter Change |
|--------|-----------------|
| Reduce cell size | `characteristic_length_min *= 0.5` |
| Increase refinement | Add refinement zones |
| Switch algorithm | Try `snappy_hex_mesh` |

**Impact**: Blocking - prevents case generation

---

#### 2.2 Mesh Conversion Failure

**Code**: `MESH_CONVERSION_FAILURE`

**Detection**:
- Service: `mesh_builder`
- Check: `export_validation`

**Symptoms**:
- `gmshToFoam` fails
- Missing boundary patches

**Remediation**:
1. Check boundary naming
2. Verify physical groups
3. Re-run with verbose logging

---

### 3. Case Generation Errors

#### 3.1 Boundary Condition Mapping Failure

**Code**: `BC_MAPPING_FAILURE`

**Detection**:
- Service: `foam_case_generator`
- Check: `boundary_mapper`

**Symptoms**:
- Unmatched boundaries
- Missing required BC types (inlet, outlet)

**Remediation**:
1. Review boundary naming in mesh
2. Update boundary mapping rules
3. Manual BC assignment

---

#### 3.2 Solver Not Found

**Code**: `SOLVER_NOT_FOUND`

**Detection**:
- Service: `foam_case_generator`
- Check: `readiness_evaluator`

**Symptoms**:
- Invalid solver name
- Missing solver configuration

**Remediation**:
1. Check solver availability
2. Verify OpenFOAM installation
3. Use alternative solver

---

### 4. Runtime Errors

#### 4.1 Divergence

**Code**: `SOLVER_DIVERGENCE`

**Detection**:
- Service: `reviewer_corrector`
- Classifier: `LogClassifier`

**Symptoms**:
- Residuals increasing
- NaN values in solution

**Remediation**:
| Patch Type | Applicability |
|-----------|---------------|
| `under_relaxation` | Mild divergence |
| `limit_increase` | Constraint issues |
| `scheme_change` | Numerical instability |

**Retry Limit**: 3 attempts

---

#### 4.2 Stability Issues

**Code**: `SOLVER_STABILITY`

**Detection**:
- Service: `reviewer_corrector`
- Classifier: `LogClassifier`

**Symptoms**:
- Oscillating residuals
- Non-monotonic convergence

**Remediation**:
1. Reduce relaxation factors
2. Increase sub-iterations
3. Change discretization scheme

---

#### 4.3 Boundary Condition Errors

**Code**: `BC_ERROR`

**Detection**:
- Service: `reviewer_corrector`
- Classifier: `LogClassifier`

**Symptoms**:
- "keyword ... is undefined"
- "cannot find patch"

**Remediation**:
| Patch Type | Error Pattern |
|-----------|---------------|
| `boundary_patch` | Missing patch definitions |
| `dictionary_patch` | Wrong keyword values |

---

### 5. Physical Sanity Errors

#### 5.1 Mass Imbalance

**Code**: `SANITY_MASS_IMBALANCE`

**Detection**:
- Service: `physical_sanity_checker`
- Check: `mass_conservation`

**Symptoms**:
- Inlet/outlet mass difference > threshold

**Remediation**:
1. Check boundary condition values
2. Verify mesh quality at boundaries
3. Review turbulence model

**Impact**: Warning - results may be unreliable

---

#### 5.2 Non-Physical Values

**Code**: `SANITY_NON_PHYSICAL`

**Detection**:
- Service: `physical_sanity_checker`
- Check: `value_ranges`

**Symptoms**:
- Negative pressure
- Supersonic velocities
- Negative temperature

**Remediation**:
1. Check initial conditions
2. Review boundary conditions
3. Verify material properties

**Impact**: Error - results are invalid

---

### 6. System Errors

#### 6.1 Database Error

**Code**: `SYSTEM_DATABASE`

**Detection**: All services

**Symptoms**:
- Connection failure
- Constraint violation
- Transaction deadlock

**Remediation**:
1. Retry with exponential backoff
2. Check database logs
3. Verify disk space

---

#### 6.2 File System Error

**Code**: `SYSTEM_FILESYSTEM`

**Detection**: All services

**Symptoms**:
- Disk full
- Permission denied
- File not found

**Remediation**:
1. Clean up workspace
2. Check permissions
3. Verify paths

---

#### 6.3 OpenFOAM Not Available

**Code**: `SYSTEM_OPENFOAM`

**Detection**:
- Service: `runner`
- Check: `environment_wrapper`

**Symptoms**:
- Command not found
- Wrong version

**Remediation**:
1. Source OpenFOAM environment
2. Check WSL/Linux configuration
3. Verify installation path

---

## Error Severity Levels

| Level | Description | Action |
|-------|-------------|--------|
| **Blocking** | Prevents workflow continuation | Must fix before proceeding |
| **Warning** | May affect results quality | Review recommended |
| **Info** | Informational, no action needed | Logged for audit |

## Error Code Format

```
[CATEGORY]_[SUBCATEGORY]_[SPECIFIC]

Examples:
- GEOM_NON_MANIFOLD_EDGE
- MESH_QUALITY_HIGH_SKEW
- SOLVER_DIVERGENCE_RESIDUAL
- SYSTEM_DATABASE_CONNECTION
```

## Error Reporting

All errors are logged to:
1. Database: `CaseEvent` table with error metadata
2. Filesystem: `workspace/logs/error_log.json`
3. Reports: Included in relevant JSON reports
