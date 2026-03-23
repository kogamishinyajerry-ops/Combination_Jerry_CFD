# CFD-AI Workbench - Architecture Documentation

## System Overview

CFD-AI Workbench is a modular CFD automation platform designed for local deployment. The system follows a layered architecture:

```
┌──────────────────────────────────────────────┐
│                Web UI (Streamlit)            │
│    Project/Case management, status display   │
└──────────────────────────────────────────────┘
                      │
                      ▼
┌──────────────────────────────────────────────┐
│              API Layer (FastAPI)             │
│        REST endpoints, validation            │
└──────────────────────────────────────────────┘
                      │
                      ▼
┌──────────────────────────────────────────────┐
│            Core Domain Layer                 │
│   Models, State Machine, Event Recording    │
└──────────────────────────────────────────────┘
                      │
                      ▼
┌──────────────────────────────────────────────┐
│          Service Layer (TODO)                │
│  CAD → Quality → Heal → Domain → Mesh → ...  │
└──────────────────────────────────────────────┘
                      │
                      ▼
┌──────────────────────────────────────────────┐
│          Adapter Layer (TODO)                │
│     OCCT, Gmsh, OpenFOAM, ParaView          │
└──────────────────────────────────────────────┘
```

## Core Components

### Domain Models (`core/domain/`)

- **Project**: Container for related CFD cases
- **Case**: Single CFD analysis with state tracking
- **Artifact**: Files/outputs associated with cases
- **CaseEvent**: Audit trail of all state transitions

### State Machine (`core/orchestrator/`)

The case lifecycle follows a strict state machine:

```
uploaded → cad_checked → healed → domain_ready → meshed →
case_generated → running → reviewed → completed
```

Any state can transition to `failed` on error.

### Storage (`core/storage/`)

- **Database**: SQLite via SQLAlchemy ORM
- **File System**: Organized workspace under `workspace/projects/`
- **Artifacts**: Tracked in database, stored in case-specific directories

## API Endpoints

### Health
- `GET /api/v1/health` - Health check

### Projects
- `POST /api/v1/projects` - Create project
- `GET /api/v1/projects` - List projects
- `GET /api/v1/projects/{id}` - Get project
- `PUT /api/v1/projects/{id}` - Update project
- `DELETE /api/v1/projects/{id}` - Delete project

### Cases
- `POST /api/v1/cases` - Create case (without file)
- `POST /api/v1/cases/upload` - Upload file and create case
- `GET /api/v1/cases` - List cases (with project filter)
- `GET /api/v1/cases/{id}` - Get case details with timeline
- `GET /api/v1/cases/{id}/artifacts` - List case artifacts
- `GET /api/v1/cases/{id}/timeline` - Get event timeline
- `GET /api/v1/cases/{id}/input-file` - Download input file

## Future Services (Planned)

| Service | Purpose | Step |
|---------|---------|------|
| `cad_ingest` | Parse CAD files | 2 |
| `cad_quality_gate` | Check geometry quality | 2 |
| `geometry_healer` | Fix geometry issues | 2 |
| `domain_builder` | Extract fluid domain | 3 |
| `mesh_builder` | Generate mesh | 3 |
| `case_planner` | Plan OpenFOAM case | 4 |
| `foam_case_generator` | Write case files | 4 |
| `runner` | Execute solver | 5 |
| `reviewer_corrector` | Analyze results, fix errors | 5 |
| `postprocessor` | Generate visualizations | 6 |
| `physical_sanity_checker` | Validate physics | 6 |
| `reporter` | Generate reports | 6 |
