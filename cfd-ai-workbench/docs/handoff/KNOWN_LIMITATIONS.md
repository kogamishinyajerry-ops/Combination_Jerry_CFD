# Known Limitations

**Generated**: 2026-03-22
**Version**: 1.0.0

---

## Critical Limitations

### 1. OpenFOAM Environment Dependency

**Impact**: HIGH
**Category**: External Dependency

**Description**:
The system requires OpenFOAM to be installed and accessible. Currently tested with:
- OpenFOAM v2312 (primary target)
- WSL2 on Windows (primary platform)

**Limitations**:
- Not tested with OpenFOAM 2406
- Linux native support is assumed but not validated
- WSL version has known path translation issues

**Workaround**:
- Ensure OpenFOAM v2312 is installed
- Use WSL2 for Windows development
- Test with Docker container for consistency

**Resolution Path**:
- Add OpenFOAM version detection
- Create version-specific adapters
- Add Docker deployment option

---

### 2. CAD Format Support

**Impact**: MEDIUM
**Category**: Input Processing

**Description**:
Limited CAD format support due to OCC capabilities.

**Supported Formats**:
- ✅ STEP (.step, .stp)
- ✅ IGES (.iges, .igs)
- ✅ BREP (.brep)

**Not Supported**:
- ❌ STL (mesh format, not CAD)
- ❌ OBJ (mesh format, not CAD)
- ❌ Native CAD formats (SolidWorks, CATIA, etc.)

**Workaround**:
- Export to STEP from native CAD tools
- Use FreeCAD for format conversion

---

### 3. Turbulence Model Coverage

**Impact**: MEDIUM
**Category**: Simulation Configuration

**Description**:
Limited turbulence model support in auto-configuration.

**Supported Models**:
- ✅ k-epsilon (standard)
- ✅ k-omega SST

**Not Auto-Configured**:
- ⚠️ Spalart-Allmaras
- ⚠️ LES models
- ⚠️ Reynolds Stress models

**Workaround**:
- Manual case file editing
- Custom case plan override

**Resolution Path**:
- Add turbulence model selection UI
- Create model-specific templates

---

### 4. Mesh Algorithm Options

**Impact**: MEDIUM
**Category**: Mesh Generation

**Description**:
Limited mesh generation algorithm support.

**Supported**:
- ✅ Gmsh (primary)
- ⚠️ SnappyHexMesh (requires OpenFOAM)

**Not Supported**:
- ❌ cfMesh
- ❌ blockMesh (structured)
- ❌ Other commercial meshers

**Workaround**:
- Import pre-generated mesh
- Use external meshing tools

---

### 5. Background Execution

**Impact**: MEDIUM
**Category**: API/Runtime

**Description**:
API endpoints execute synchronously despite BackgroundTasks injection.

**Current Behavior**:
- API blocks until operation completes
- Long-running operations may timeout
- No progress reporting during execution

**Workaround**:
- Use appropriate timeout settings
- Monitor logs for progress

**Resolution Path**:
- Implement proper background task queue
- Add progress WebSocket endpoint
- Use Celery or similar task queue

---

### 6. Error Recovery Depth

**Impact**: LOW
**Category**: Error Handling

**Description**:
Automatic error recovery has limited scope.

**Auto-Recoverable Errors**:
- ✅ Boundary condition keyword mismatches
- ✅ Dictionary syntax issues
- ✅ Simple relaxation factor issues

**Not Auto-Recoverable**:
- ❌ Geometry topology errors
- ❌ Mesh quality failures
- ❌ Physical model incompatibilities
- ❌ Divergence requiring case redesign

**Workaround**:
- Manual review flagged cases
- Iterate on case configuration

---

### 7. Test Coverage

**Impact**: LOW
**Category**: Quality Assurance

**Description**:
Test coverage relies heavily on mocks.

**Current State**:
- Unit tests: Good coverage with mocks
- Integration tests: Limited (requires OpenFOAM)
- E2E tests: Minimal (requires full environment)

**Missing**:
- Real OpenFOAM execution tests
- Real CAD file processing tests
- Performance benchmarks

**Workaround**:
- Manual testing with real environment
- CI/CD with Docker containers

---

### 8. Scalability

**Impact**: LOW
**Category**: Performance

**Description**:
System designed for single-user local deployment.

**Not Designed For**:
- Multi-tenant deployment
- High-throughput processing
- Distributed computing

**Current Limits**:
- SQLite database (not for production scale)
- Single-process execution
- No job queuing

**Workaround**:
- Single user per instance
- Process cases sequentially

**Resolution Path**:
- PostgreSQL migration
- Add job queue (Celery/RQ)
- Container orchestration

---

### 9. Visualization

**Impact**: LOW
**Category**: Output

**Description**:
Limited built-in visualization capabilities.

**Available**:
- ✅ Residual convergence plots
- ✅ Markdown/HTML reports
- ⚠️ ParaView integration (placeholder)

**Not Available**:
- ❌ In-browser 3D visualization
- ❌ Real-time solution monitoring
- ❌ Interactive result exploration

**Workaround**:
- Export to ParaView
- Use external visualization tools

---

### 10. LLM Integration

**Impact**: LOW
**Category**: AI Features

**Description**:
LLM-based features are placeholders.

**Status**:
- LLM configuration exists
- No active LLM integration
- All "AI" decisions are rule-based

**Workaround**:
- Manual configuration review
- Rule-based decision making

---

## Limitation Summary Table

| # | Limitation | Impact | Category | Resolution Effort |
|---|------------|--------|----------|-------------------|
| 1 | OpenFOAM Dependency | HIGH | External | Medium |
| 2 | CAD Format Support | MEDIUM | Input | Low |
| 3 | Turbulence Models | MEDIUM | Config | Medium |
| 4 | Mesh Algorithms | MEDIUM | Mesh | Medium |
| 5 | Background Execution | MEDIUM | API | High |
| 6 | Error Recovery | LOW | Error | High |
| 7 | Test Coverage | LOW | QA | Medium |
| 8 | Scalability | LOW | Perf | High |
| 9 | Visualization | LOW | Output | Medium |
| 10 | LLM Integration | LOW | AI | High |

---

## Reporting New Limitations

When discovering new limitations:

1. Add entry to this document
2. Create corresponding tech debt item
3. Update relevant service documentation
4. Add to API response warnings if applicable
