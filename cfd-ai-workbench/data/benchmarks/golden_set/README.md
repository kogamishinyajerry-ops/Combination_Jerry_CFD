# Golden Benchmark Set — AI-CFD Phase 1–3

## Purpose

This directory contains the **golden benchmark set** — 10 canonical CFD cases that serve as:

1. **Copilot's postprocess teaching ruler** (Phase 1)
2. **Teach Bench's verification ruler** (Phase 2)
3. **Autopilot's admission ruler** (Phase 2)
4. **Analogy's reference ruler** (Phase 3)

## Enforcement Rules

- **No automation upgrade without replay**: Cannot promote automation level without passing golden replay
- **New knowledge must bind benchmark**: Every new ComponentSpec/ProcedureSpec/ReportSpec must reference at least one golden case
- **Analogy changes must test on variants**: Modified analogy strategies must first pass on golden case variants

## Cases

| # | Case | Dim | Domain | Reference |
|---|------|-----|--------|-----------|
| 1 | Backward-Facing Step | 2D | Internal separation | Armaly et al. (1983) |
| 2 | Lid-Driven Cavity | 2D | Enclosed driven flow | Ghia et al. (1982) |
| 3 | Flow Over Cylinder | 2D | Vortex shedding | Williamson (1996) |
| 4 | NACA 0012 Airfoil | 2D | Aerodynamics | Ladson (1988) |
| 5 | Turbulent Channel | 3D | Internal turbulence | Kim et al. (1987) |
| 6 | Sudden Expansion | 2D-axi | Internal expansion | Oliveira et al. (1998) |
| 7 | T-Junction Mixing | 3D | Internal mixing | Bury et al. (2014) |
| 8 | Ahmed Body (25°) | 3D | Automotive aero | Ahmed et al. (1984) |
| 9 | Heated Cavity | 2D | Natural convection | De Vahl Davis (1983) |
| 10 | Jet in Crossflow | 3D | Jet mixing | Andreopoulos & Rodi (1984) |

## Directory Structure

Each case directory contains:
```
<case_name>/
├── task_spec.json        # TaskSpec definition
├── component_spec.json   # ComponentSpec(s) for this case
├── procedure_spec.json   # ProcedureSpec (step-by-step workflow)
├── report_spec.json      # ReportSpec (standard report template)
├── evidence_bundle.json  # Evidence package
├── corrections/          # Historical corrections
└── replay_pack/          # Replay verification package
    ├── case/             # OpenFOAM case directory
    ├── mesh/             # Mesh files
    └── results/          # Reference results
```
