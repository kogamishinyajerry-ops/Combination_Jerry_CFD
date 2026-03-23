# CFD-AI Workbench

A local CFD automation workbench with CAD quality gates, automated meshing, and OpenFOAM integration.

## Overview

CFD-AI Workbench is a local automation platform for Computational Fluid Dynamics simulations. It provides:

- **CAD Quality Gates**: Validate geometry before simulation
- **Geometry Healing**: Auto-fix common geometry issues
- **Domain Building**: Extract fluid domains automatically
- **Automated Meshing**: Generate quality meshes with Gmsh/snappyHexMesh
- **OpenFOAM Integration**: Generate and run cases automatically
- **Result Analysis**: Automated post-processing and sanity checking
- **Report Generation**: Markdown and HTML reports

## Current Status: Step 8 Complete (v1.0.0)

**Completed Steps**:
- ✅ Step 1: Core infrastructure (models, state machine, API/UI)
- ✅ Step 2: CAD Quality Gate
- ✅ Step 3: Geometry Healing + Domain Builder
- ✅ Step 4: Mesh Builder
- ✅ Step 5: Case Planner + Foam Case Generator
- ✅ Step 6: Runner + Reviewer/Corrector
- ✅ Step 7: Postprocessor + Sanity Checker + Reporter
- ✅ Step 8: Engineering Audit + Fixtures + Docs + Handoff

## Installation

### Prerequisites

- Python 3.11 or higher
- Git
- OpenFOAM v2312 or v2406 (for running simulations)
- Gmsh 4.x (for mesh generation)

### Setup

1. Clone the repository:
```bash
git clone <repository-url>
cd cfd-ai-workbench
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -e .
```

4. Configure environment:
```bash
cp .env.example .env
# Edit .env as needed
```

5. Initialize database:
```bash
python scripts/init_db.py
```

## Running the Application

### Quick Start (Both API + Web UI)

```bash
# Linux/macOS
./scripts/run_local.sh

# Windows
.\scripts\run_local.ps1
```

### Start API Server Only

```bash
python -m uvicorn apps.api.main:app --reload
```

API will be available at http://localhost:8000
API documentation at http://localhost:8000/docs

### Start Web UI Only

```bash
streamlit run apps/web/app.py --server.port 8501
```

Web UI will be available at http://localhost:8501

## Testing

### Run Smoke Tests

Quick validation that all modules import correctly:

```bash
# Linux/macOS
./scripts/run_smoke_test.sh

# Windows
.\scripts\run_smoke_test.ps1
```

### Run All Tests

```bash
pytest tests/ -v
```

### Run Specific Test Categories

```bash
# Unit tests
pytest tests/ -v --ignore=tests/integration --ignore=tests/smoke

# Integration tests (requires OpenFOAM)
pytest tests/integration/ -v

# Regression tests
pytest tests/regression/ -v
```

### Run with Coverage

```bash
pytest --cov=core --cov=services --cov=adapters tests/ --cov-report=html
```

## Project Structure

```
cfd-ai-workbench/
├── apps/                    # FastAPI backend + Streamlit frontend
│   ├── api/                # REST API endpoints
│   └── web/                # Web UI components
├── core/                    # Core domain models and business logic
│   ├── domain/             # Models, enums, schemas
│   ├── orchestrator/       # State machine
│   ├── storage/            # Database, artifact store
│   └── persistence/        # Persistence helpers
├── services/                # CFD processing services
│   ├── cad_quality_gate/   # Step 2
│   ├── geometry_healer/    # Step 3a
│   ├── domain_builder/     # Step 3b
│   ├── mesh_builder/       # Step 4
│   ├── case_planner/       # Step 5a
│   ├── foam_case_generator/ # Step 5b
│   ├── runner/             # Step 6a
│   ├── reviewer_corrector/ # Step 6b
│   ├── postprocessor/      # Step 7a
│   ├── physical_sanity_checker/ # Step 7b
│   └── reporter/           # Step 7c
├── adapters/                # External tool adapters
│   ├── occ/                # OpenCASCADE integration
│   ├── gmsh/               # Gmsh meshing
│   └── openfoam/           # OpenFOAM integration
├── tools/                   # Engineering tools
│   └── engineering_audit/  # Code audit and tech debt tracking
├── tests/                   # Test suite
│   ├── fixtures/           # Test data (CAD, logs, reports)
│   ├── smoke/              # Quick import/validation tests
│   ├── regression/         # Schema stability tests
│   └── integration/        # End-to-end tests
├── configs/                 # Configuration management
├── docs/                    # Documentation
│   ├── handoff/            # Step status and limitations
│   └── *.md                # Architecture, workflow docs
├── scripts/                 # Utility scripts
└── workspace/               # Local artifact storage
```

## Configuration

Key configuration options in `.env`:

| Variable | Description | Default |
|----------|-------------|---------|
| `CFD_AI_API_HOST` | API server host | 127.0.0.1 |
| `CFD_AI_API_PORT` | API server port | 8000 |
| `CFD_AI_WEB_PORT` | Web UI port | 8501 |
| `CFD_AI_MAX_UPLOAD_SIZE_MB` | Max file upload size | 500 |
| `CFD_AI_OPENFOAM_VERSION` | OpenFOAM version | 2406 |
| `CFD_AI_LOG_LEVEL` | Logging level | INFO |

## Documentation

- **Architecture**: `docs/architecture.md`
- **Workflow**: `docs/workflow.md`
- **Error Taxonomy**: `docs/error_taxonomy.md`
- **Runtime Validation**: `docs/runtime_validation.md`

### Handoff Documents

- **Step Status**: `docs/handoff/STEP1-8_STATUS.md`
- **Known Limitations**: `docs/handoff/KNOWN_LIMITATIONS.md`
- **Next Phase Recommendations**: `docs/handoff/NEXT_PHASE_RECOMMENDATIONS.md`

## Known Limitations

1. **OpenFOAM Dependency**: Requires OpenFOAM v2312+ in PATH or WSL
2. **CAD Format Support**: STEP, IGES, BREP only (no STL/OBJ)
3. **Turbulence Models**: k-epsilon and k-omega SST auto-configured only
4. **Background Execution**: API currently synchronous (background tasks planned)
5. **Scalability**: Designed for single-user local deployment

See `docs/handoff/KNOWN_LIMITATIONS.md` for complete list.

## Running Engineering Audit

```bash
python -c "
from tools.engineering_audit import run_audit
from pathlib import Path

# Run audit and save reports
run_audit(Path('.'), Path('workspace/audit'))
"
```

Generates:
- `workspace/audit/engineering_audit_report.json`
- `workspace/audit/tech_debt_register.json`
- `workspace/audit/cleanup_actions.json`

## API Endpoints

### Health
- `GET /api/v1/health` - System health check

### Projects
- `POST /api/v1/projects` - Create project
- `GET /api/v1/projects` - List projects
- `GET /api/v1/projects/{id}` - Get project details

### Cases
- `POST /api/v1/cases/upload` - Upload CAD and create case
- `GET /api/v1/cases` - List cases
- `GET /api/v1/cases/{id}` - Get case details with timeline
- `GET /api/v1/cases/{id}/artifacts` - List case artifacts

### Workflow
- `POST /api/v1/cases/{id}/quality-check` - Run CAD quality check
- `POST /api/v1/cases/{id}/heal` - Heal geometry issues
- `POST /api/v1/cases/{id}/build-domain` - Build fluid domain
- `POST /api/v1/cases/{id}/mesh` - Generate mesh
- `POST /api/v1/cases/{id}/generate-case` - Generate OpenFOAM case
- `POST /api/v1/cases/{id}/run` - Run simulation
- `POST /api/v1/cases/{id}/review` - Review run results
- `POST /api/v1/cases/{id}/postprocess` - Post-process results
- `POST /api/v1/cases/{id}/check-sanity` - Run sanity checks
- `POST /api/v1/cases/{id}/generate-report` - Generate report

## License

MIT

## Contributing

1. Fork the repository
2. Create a feature branch
3. Run tests: `./scripts/run_smoke_test.sh`
4. Submit a pull request

---

**Version**: 1.0.0 (Step 8 Complete)
**Last Updated**: 2026-03-22
