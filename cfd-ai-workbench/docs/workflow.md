# CFD-AI Workbench - Workflow Documentation

## Overview

CFD-AI Workbench implements a step-by-step CFD simulation workflow, from CAD import to final report generation.

## Workflow Steps

### Step 1: Project & Case Setup

**Purpose**: Initialize project and case with proper tracking.

**Status**: `uploaded`

**Inputs**:
- CAD file (STEP, IGES, BREP)
- Project metadata (name, description)
- Case configuration (simulation type)

**Outputs**:
- Project record in database
- Case record with initial state
- Uploaded CAD file in workspace

**Events**:
- `UPLOAD_STARTED`
- `UPLOAD_COMPLETED`

---

### Step 2: CAD Quality Gate

**Purpose**: Validate CAD geometry quality before processing.

**Status Transition**: `uploaded` → `cad_checked`

**Checks Performed**:
1. **Duplicate Geometry** - Detect and flag duplicate faces/edges
2. **Fluid Domain** - Verify enclosed fluid volume exists
3. **Non-Manifold Edges** - Find edges shared by >2 faces
4. **Open Edges** - Detect boundary edges not properly closed
5. **Small Faces** - Flag faces below size threshold

**Outputs**:
- `quality_report.json` - Detailed quality assessment
- `issues.json` - List of detected issues

**Events**:
- `CAD_CHECK_STARTED`
- `CAD_CHECK_COMPLETED` / `CAD_CHECK_FAILED`

**Next Steps**:
- If blocking issues → Step 3a (Geometry Healing)
- If warnings only → Step 3b (Domain Builder)

---

### Step 3a: Geometry Healing

**Purpose**: Fix detected geometry issues automatically or flag for manual review.

**Status Transition**: `cad_checked` → `healed` / `healed_with_issues`

**Healing Actions**:
1. **Remove Duplicates** - Remove duplicate faces/edges
2. **Sew Faces** - Connect open faces to close gaps
3. **Tolerance Repair** - Fix geometry tolerance issues
4. **Small Feature Cleanup** - Remove or fix small features

**Outputs**:
- `healed_geometry.step` - Fixed geometry file
- `healing_report.json` - Actions taken and remaining issues

**Events**:
- `HEALING_STARTED`
- `HEALING_COMPLETED` / `HEALING_PARTIAL`

---

### Step 3b: Domain Builder

**Purpose**: Extract fluid domain and identify boundary conditions.

**Status Transition**: `healed` → `domain_ready`

**Operations**:
1. **Extract Fluid Domain** - Boolean cut to create fluid region
2. **Identify Boundaries** - Detect inlet, outlet, walls
3. **Region Mapping** - Create region-to-patch mapping

**Outputs**:
- `fluid_domain.step` - Extracted fluid domain
- `domain_report.json` - Domain building report
- `boundary_candidates.json` - Detected boundary surfaces
- `region_map.json` - Region mapping

**Events**:
- `DOMAIN_BUILD_STARTED`
- `DOMAIN_BUILD_COMPLETED` / `DOMAIN_BUILD_FAILED`

---

### Step 4: Mesh Builder

**Purpose**: Generate high-quality mesh for CFD simulation.

**Status Transition**: `domain_ready` → `meshed`

**Meshing Pipeline**:
1. **Load Domain** - Import geometry
2. **Generate Mesh** - Create volume mesh
3. **Quality Assessment** - Check mesh quality
4. **Export** - Convert to OpenFOAM format

**Outputs**:
- `mesh.msh` - Generated mesh file
- `polyMesh/` - OpenFOAM mesh directory
- `mesh_report.json` - Mesh statistics
- `mesh_quality.json` - Quality metrics

**Events**:
- `MESHING_STARTED`
- `MESHING_COMPLETED` / `MESHING_FAILED`

---

### Step 5a: Case Planner

**Purpose**: Generate simulation configuration plan.

**Status Transition**: `meshed` → `planned`

**Planning**:
1. Analyze geometry characteristics
2. Select appropriate solver
3. Configure turbulence model
4. Define boundary condition types

**Outputs**:
- `case_plan.json` - Complete case plan

**Events**:
- `PLANNING_STARTED`
- `PLANNING_COMPLETED`

---

### Step 5b: Foam Case Generator

**Purpose**: Generate complete OpenFOAM case files.

**Status Transition**: `planned` → `case_generated`

**Generated Files**:
```
case/
├── 0/              # Initial conditions
│   ├── U           # Velocity field
│   ├── p           # Pressure field
│   ├── k           # Turbulent kinetic energy
│   ├── epsilon     # Dissipation rate
│   └── nut         # Turbulent viscosity
├── constant/
│   ├── polyMesh/   # Mesh files
│   └── transportProperties
└── system/
    ├── controlDict
    ├── fvSchemes
    └── fvSolution
```

**Outputs**:
- Complete OpenFOAM case directory
- `case_generation_report.json`

**Events**:
- `CASE_GEN_STARTED`
- `CASE_GEN_COMPLETED`

---

### Step 6: Runner + Reviewer/Corrector

**Purpose**: Execute simulation and handle errors.

**Status Transition**: `case_generated` → `running` → `reviewed`

**Execution Phases**:
1. **checkMesh** - Validate mesh quality
2. **Solver** - Run CFD simulation
3. **Review** - Analyze solver output
4. **Correct** - Apply fixes if needed

**Review Actions**:
- Classify errors from logs
- Recommend patches
- Apply safe patches (whitelist)
- Track retry attempts

**Outputs**:
- `run_session.json` - Run session record
- `solver.log` - Solver output
- `review_report.json` - Error classification
- `patch_records.json` - Applied patches

**Events**:
- `RUN_STARTED`
- `RUN_COMPLETED` / `RUN_FAILED`
- `REVIEW_STARTED`
- `REVIEW_COMPLETED`

---

### Step 7a: Postprocessor

**Purpose**: Extract and visualize simulation results.

**Status Transition**: `reviewed` → (internal processing)

**Processing**:
1. Parse residual data
2. Extract key metrics
3. Generate convergence plots
4. Create summary tables

**Outputs**:
- `results_summary.json` - Parsed results
- `key_metrics.json` - Key performance indicators
- `residual_plot.png` - Convergence visualization
- `extracted_tables.json` - Formatted data tables

**Events**:
- `POSTPROCESS_STARTED`
- `POSTPROCESS_COMPLETED`

---

### Step 7b: Physical Sanity Checker

**Purpose**: Validate physical plausibility of results.

**Status Transition**: (internal processing)

**Checks**:
1. **Mass Conservation** - Continuity check
2. **Residual Convergence** - Solution quality
3. **Boundary Condition Validation** - BC consistency
4. **Velocity/Pressure Ranges** - Physical limits
5. **Risk Assessment** - Flag potential issues

**Outputs**:
- `sanity_report.json` - Check results
- `risk_flags.json` - Risk indicators

**Events**:
- `SANITY_CHECK_STARTED`
- `SANITY_CHECK_COMPLETED`

---

### Step 7c: Reporter

**Purpose**: Generate comprehensive final reports.

**Status Transition**: `reviewed` → `completed`

**Report Types**:
1. **Markdown Report** - Human-readable summary
2. **HTML Report** - Formatted presentation
3. **Executive Summary** - High-level overview

**Outputs**:
- `case_report.md` - Markdown report
- `case_report.html` - HTML report
- `executive_summary.json` - Key findings
- `report_manifest.json` - Report assembly

**Events**:
- `REPORT_GENERATION_STARTED`
- `REPORT_GENERATION_COMPLETED`

---

## State Machine

```
                    ┌─────────┐
                    │uploaded │
                    └────┬────┘
                         │
                    ┌────▼────┐
                    │cad_     │
                    │checked  │
                    └────┬────┘
                         │
              ┌──────────┼──────────┐
              │          │          │
         ┌────▼────┐     │    ┌─────▼─────┐
         │ healed  │─────┘    │healed_    │
         │         │          │with_issues│
         └────┬────┘          └─────┬─────┘
              │                     │
              └──────────┬──────────┘
                         │
                    ┌────▼────┐
                    │domain_  │
                    │ready    │
                    └────┬────┘
                         │
                    ┌────▼────┐
                    │ meshed  │
                    └────┬────┘
                         │
                    ┌────▼────┐
                    │ planned │
                    └────┬────┘
                         │
                    ┌────▼────┐
                    │case_    │
                    │generated│
                    └────┬────┘
                         │
                    ┌────▼────┐
                    │ running │
                    └────┬────┘
                         │
                    ┌────▼────┐
                    │reviewed │
                    └────┬────┘
                         │
                    ┌────▼────┐
                    │completed│
                    └─────────┘

         (Any state can transition to `failed` on error)
```

## Error Handling

### Failure Recovery

1. **State Machine Retry** - Reset case to earlier state
2. **Patch Application** - Apply known fixes
3. **Manual Intervention** - Flag for human review

### Event Trail

Every state transition and significant action is logged as a `CaseEvent`:
- Timestamp
- Event type
- From/To status
- Message
- Structured metadata

This provides complete audit trail for debugging and compliance.
