"""
Case Structure Parser — Extends PostprocessorService for Phase 1.

Parses an OpenFOAM case directory to extract:
  - Case structure (directories, files, time steps)
  - Available fields (U, p, T, k, epsilon, etc.)
  - Boundary patches and types
  - Sections, probes, function objects
  - Solver configuration summary

This is the "eyes" of the Copilot — it tells the NL postprocess
module what can be visualized, analyzed, and reported.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# =========================================================================
# Schemas
# =========================================================================

class FieldInfo(BaseModel):
    """Information about an available field/variable."""
    name: str = Field(description="Field name (e.g., 'U', 'p', 'T')")
    field_type: str = Field(
        default="unknown",
        description="Field type: scalar, vector, symmTensor, tensor",
    )
    dimensions: Optional[str] = Field(
        default=None,
        description="OpenFOAM dimension set (e.g., '[0 2 -2 0 0 0 0]')",
    )
    internal_field: Optional[str] = Field(
        default=None,
        description="Internal field value type (uniform/nonuniform)",
    )
    time_steps: list[str] = Field(
        default_factory=list,
        description="Time steps where this field is available",
    )


class PatchInfo(BaseModel):
    """Information about a boundary patch."""
    name: str = Field(description="Patch name")
    patch_type: str = Field(description="Patch type (wall, patch, symmetry, etc.)")
    n_faces: Optional[int] = Field(default=None, description="Number of faces")
    bc_types: dict[str, str] = Field(
        default_factory=dict,
        description="Boundary condition types per field (e.g., {'U': 'fixedValue', 'p': 'zeroGradient'})",
    )


class FunctionObjectInfo(BaseModel):
    """Information about a function object (post-processing function)."""
    name: str = Field(description="Function object name")
    fo_type: str = Field(description="Type (fieldAverage, forces, probes, etc.)")
    output_fields: list[str] = Field(
        default_factory=list,
        description="Fields this function object produces",
    )
    output_dir: Optional[str] = Field(default=None, description="Output directory")


class ProbeInfo(BaseModel):
    """Information about monitoring probes."""
    name: str = Field(description="Probe set name")
    locations: list[list[float]] = Field(
        default_factory=list,
        description="Probe point locations [[x,y,z], ...]",
    )
    fields: list[str] = Field(
        default_factory=list,
        description="Fields being monitored",
    )


class SectionInfo(BaseModel):
    """Information about a cross-section or sample set."""
    name: str = Field(description="Section name")
    section_type: str = Field(
        default="plane",
        description="Section type (plane, line, cloud, etc.)",
    )
    definition: dict = Field(
        default_factory=dict,
        description="Section definition parameters",
    )
    fields: list[str] = Field(
        default_factory=list,
        description="Fields sampled on this section",
    )


class SolverInfo(BaseModel):
    """Solver configuration summary."""
    solver_name: Optional[str] = Field(default=None, description="Application name")
    turbulence_model: Optional[str] = Field(default=None, description="Turbulence model")
    is_transient: bool = Field(default=False, description="Transient vs steady")
    is_compressible: bool = Field(default=False, description="Compressible flow")
    has_energy: bool = Field(default=False, description="Energy equation active")
    end_time: Optional[float] = Field(default=None, description="End time / final iteration")
    delta_t: Optional[float] = Field(default=None, description="Time step size")
    n_processors: int = Field(default=1, description="Number of processors (parallel)")


class CaseStructure(BaseModel):
    """Complete parsed structure of an OpenFOAM case."""
    case_path: str = Field(description="Absolute path to case directory")
    case_name: str = Field(description="Case directory name")
    is_valid: bool = Field(default=False, description="Whether this is a valid OpenFOAM case")
    validation_errors: list[str] = Field(default_factory=list)

    # Time steps
    time_steps: list[str] = Field(
        default_factory=list,
        description="Available time step directories",
    )
    latest_time: Optional[str] = Field(default=None, description="Latest time step")

    # Fields
    fields: list[FieldInfo] = Field(
        default_factory=list,
        description="Available fields/variables",
    )

    # Boundary patches
    patches: list[PatchInfo] = Field(
        default_factory=list,
        description="Boundary patches",
    )

    # Solver info
    solver_info: Optional[SolverInfo] = Field(default=None)

    # Function objects & probes
    function_objects: list[FunctionObjectInfo] = Field(default_factory=list)
    probes: list[ProbeInfo] = Field(default_factory=list)
    sections: list[SectionInfo] = Field(default_factory=list)

    # Decomposed (parallel) info
    is_decomposed: bool = Field(default=False, description="Whether case is decomposed")
    n_processors: int = Field(default=1)

    def get_field_names(self) -> list[str]:
        """Get list of all available field names."""
        return [f.name for f in self.fields]

    def get_patch_names(self) -> list[str]:
        """Get list of all patch names."""
        return [p.name for p in self.patches]

    def get_scalar_fields(self) -> list[str]:
        """Get only scalar field names."""
        return [f.name for f in self.fields if f.field_type == "scalar"]

    def get_vector_fields(self) -> list[str]:
        """Get only vector field names."""
        return [f.name for f in self.fields if f.field_type == "vector"]


# =========================================================================
# Parser
# =========================================================================

class CaseStructureParser:
    """
    Parses an OpenFOAM case directory to extract its full structure.

    This is the "eyes" of the Phase 1 Copilot — it scans the case and
    tells the system what data is available for post-processing.

    Usage:
        parser = CaseStructureParser()
        structure = parser.parse("/path/to/openfoam/case")
        print(structure.get_field_names())
        print(structure.get_patch_names())
    """

    # Known OpenFOAM field types by header class
    _FIELD_TYPE_MAP = {
        "volScalarField": "scalar",
        "volVectorField": "vector",
        "volSymmTensorField": "symmTensor",
        "volTensorField": "tensor",
        "surfaceScalarField": "scalar",
        "surfaceVectorField": "vector",
    }

    # Known solver names
    _TRANSIENT_SOLVERS = {
        "pimpleFoam", "pisoFoam", "interFoam", "rhoPimpleFoam",
        "pimpleDyMFoam", "interDyMFoam",
    }
    _COMPRESSIBLE_SOLVERS = {
        "rhoSimpleFoam", "rhoPimpleFoam", "rhoCentralFoam",
        "sonicFoam", "sonicLiquidFoam",
    }
    _ENERGY_SOLVERS = {
        "buoyantSimpleFoam", "buoyantPimpleFoam", "chtMultiRegionFoam",
        "rhoPimpleFoam", "rhoSimpleFoam",
    }

    def parse(self, case_path: str | Path) -> CaseStructure:
        """Parse an OpenFOAM case directory."""
        case_path = Path(case_path).resolve()
        structure = CaseStructure(
            case_path=str(case_path),
            case_name=case_path.name,
        )

        # Validate basic structure
        if not self._validate_case(case_path, structure):
            return structure

        structure.is_valid = True

        # Parse time steps
        structure.time_steps = self._parse_time_steps(case_path)
        if structure.time_steps:
            structure.latest_time = structure.time_steps[-1]

        # Parse fields from latest time step
        if structure.latest_time:
            structure.fields = self._parse_fields(
                case_path, structure.latest_time, structure.time_steps
            )

        # Parse boundary info
        structure.patches = self._parse_patches(case_path)

        # Parse solver configuration
        structure.solver_info = self._parse_solver_info(case_path)

        # Parse function objects
        structure.function_objects = self._parse_function_objects(case_path)
        structure.probes = self._parse_probes(case_path)
        structure.sections = self._parse_sections(case_path)

        # Check for decomposed case
        structure.is_decomposed = self._check_decomposed(case_path)
        if structure.is_decomposed and structure.solver_info:
            structure.n_processors = structure.solver_info.n_processors

        logger.info(
            f"Parsed case '{structure.case_name}': "
            f"{len(structure.fields)} fields, "
            f"{len(structure.patches)} patches, "
            f"{len(structure.time_steps)} time steps"
        )
        return structure

    def _validate_case(self, case_path: Path, structure: CaseStructure) -> bool:
        """Validate that this is a valid OpenFOAM case directory."""
        if not case_path.exists():
            structure.validation_errors.append(f"Path does not exist: {case_path}")
            return False
        if not case_path.is_dir():
            structure.validation_errors.append(f"Not a directory: {case_path}")
            return False

        # Must have system and constant directories
        required_dirs = ["system", "constant"]
        for d in required_dirs:
            if not (case_path / d).is_dir():
                structure.validation_errors.append(f"Missing required directory: {d}")

        # Must have at least controlDict
        if not (case_path / "system" / "controlDict").exists():
            structure.validation_errors.append("Missing system/controlDict")

        return len(structure.validation_errors) == 0

    def _parse_time_steps(self, case_path: Path) -> list[str]:
        """Find all time step directories."""
        time_steps = []
        for item in case_path.iterdir():
            if item.is_dir():
                name = item.name
                # Time step directories are numeric (e.g., '0', '100', '0.5')
                try:
                    float(name)
                    time_steps.append(name)
                except ValueError:
                    continue

        # Sort numerically
        time_steps.sort(key=lambda x: float(x))
        return time_steps

    def _parse_fields(
        self,
        case_path: Path,
        latest_time: str,
        all_time_steps: list[str],
    ) -> list[FieldInfo]:
        """Parse field files from the latest time step directory."""
        fields = []
        time_dir = case_path / latest_time

        if not time_dir.is_dir():
            return fields

        for item in time_dir.iterdir():
            if item.is_file() and not item.name.startswith("."):
                field_info = self._parse_field_file(item, all_time_steps, case_path)
                if field_info:
                    fields.append(field_info)

        # Also check 0/ directory for initial conditions
        zero_dir = case_path / "0"
        if zero_dir.is_dir() and latest_time != "0":
            for item in zero_dir.iterdir():
                if item.is_file() and not item.name.startswith("."):
                    existing = [f.name for f in fields]
                    if item.name not in existing:
                        field_info = self._parse_field_file(
                            item, all_time_steps, case_path
                        )
                        if field_info:
                            fields.append(field_info)

        return sorted(fields, key=lambda f: f.name)

    def _parse_field_file(
        self,
        file_path: Path,
        all_time_steps: list[str],
        case_path: Path,
    ) -> Optional[FieldInfo]:
        """Parse a single OpenFOAM field file to extract metadata."""
        try:
            # Read only the header (first ~50 lines)
            with open(file_path, "r", errors="replace") as f:
                header_lines = []
                for i, line in enumerate(f):
                    if i > 60:
                        break
                    header_lines.append(line)

            header_text = "".join(header_lines)

            # Check if this is an OpenFOAM field file
            field_type = "unknown"
            for class_name, ftype in self._FIELD_TYPE_MAP.items():
                if class_name in header_text:
                    field_type = ftype
                    break

            if field_type == "unknown" and "FoamFile" not in header_text:
                return None  # Not an OpenFOAM file

            # Extract dimensions
            dims_match = re.search(r"dimensions\s+\[([^\]]+)\]", header_text)
            dimensions = dims_match.group(0) if dims_match else None

            # Determine internal field type
            internal = None
            if "uniform" in header_text:
                internal = "uniform"
            elif "nonuniform" in header_text:
                internal = "nonuniform"

            # Check which time steps have this field
            available_times = []
            for ts in all_time_steps:
                ts_path = case_path / ts / file_path.name
                if ts_path.exists():
                    available_times.append(ts)

            return FieldInfo(
                name=file_path.name,
                field_type=field_type,
                dimensions=dimensions,
                internal_field=internal,
                time_steps=available_times,
            )

        except Exception as e:
            logger.debug(f"Could not parse field file {file_path}: {e}")
            return None

    def _parse_patches(self, case_path: Path) -> list[PatchInfo]:
        """Parse boundary patches from constant/polyMesh/boundary."""
        patches = []
        boundary_file = case_path / "constant" / "polyMesh" / "boundary"

        if not boundary_file.exists():
            # Try to get patches from 0/ field files instead
            return self._parse_patches_from_fields(case_path)

        try:
            with open(boundary_file, "r", errors="replace") as f:
                content = f.read()

            # Simple regex parsing for boundary entries
            # Pattern: patchName { type wallType; nFaces N; ... }
            patch_pattern = re.compile(
                r"(\w+)\s*\{[^}]*type\s+(\w+)\s*;[^}]*nFaces\s+(\d+)\s*;",
                re.DOTALL,
            )
            for match in patch_pattern.finditer(content):
                name, ptype, nfaces = match.groups()
                if name in ("FoamFile", "version", "format"):
                    continue
                patches.append(PatchInfo(
                    name=name,
                    patch_type=ptype,
                    n_faces=int(nfaces),
                ))

            # Enrich with BC types from 0/ directory
            self._enrich_patches_with_bcs(case_path, patches)

        except Exception as e:
            logger.debug(f"Could not parse boundary file: {e}")

        return patches

    def _parse_patches_from_fields(self, case_path: Path) -> list[PatchInfo]:
        """Fallback: parse patches from field files in 0/ directory."""
        patches_found = {}
        zero_dir = case_path / "0"
        if not zero_dir.is_dir():
            return []

        for field_file in zero_dir.iterdir():
            if not field_file.is_file():
                continue
            try:
                with open(field_file, "r", errors="replace") as f:
                    content = f.read()

                # Find boundaryField section
                bf_match = re.search(r"boundaryField\s*\{(.+)\}", content, re.DOTALL)
                if not bf_match:
                    continue

                bf_text = bf_match.group(1)
                # Find patch entries
                for patch_match in re.finditer(r"(\w+)\s*\{[^}]*type\s+(\w+)", bf_text):
                    pname, bctype = patch_match.groups()
                    if pname not in patches_found:
                        patches_found[pname] = PatchInfo(
                            name=pname, patch_type="unknown",
                        )
                    patches_found[pname].bc_types[field_file.name] = bctype

            except Exception:
                continue

        return list(patches_found.values())

    def _enrich_patches_with_bcs(
        self, case_path: Path, patches: list[PatchInfo]
    ) -> None:
        """Add BC type info from 0/ field files to existing patches."""
        zero_dir = case_path / "0"
        if not zero_dir.is_dir():
            return

        patch_names = {p.name for p in patches}
        for field_file in zero_dir.iterdir():
            if not field_file.is_file():
                continue
            try:
                with open(field_file, "r", errors="replace") as f:
                    content = f.read()

                for patch in patches:
                    # Look for this patch's BC in the field file
                    pattern = re.compile(
                        rf"{re.escape(patch.name)}\s*\{{[^}}]*type\s+(\w+)",
                        re.DOTALL,
                    )
                    match = pattern.search(content)
                    if match:
                        patch.bc_types[field_file.name] = match.group(1)
            except Exception:
                continue

    def _parse_solver_info(self, case_path: Path) -> Optional[SolverInfo]:
        """Parse solver configuration from controlDict and turbulenceProperties."""
        control_path = case_path / "system" / "controlDict"
        if not control_path.exists():
            return None

        info = SolverInfo()

        try:
            with open(control_path, "r", errors="replace") as f:
                content = f.read()

            # Application
            app_match = re.search(r"application\s+(\w+)\s*;", content)
            if app_match:
                info.solver_name = app_match.group(1)
                info.is_transient = info.solver_name in self._TRANSIENT_SOLVERS
                info.is_compressible = info.solver_name in self._COMPRESSIBLE_SOLVERS
                info.has_energy = info.solver_name in self._ENERGY_SOLVERS

            # End time
            end_match = re.search(r"endTime\s+([\d.eE+-]+)\s*;", content)
            if end_match:
                info.end_time = float(end_match.group(1))

            # Delta T
            dt_match = re.search(r"deltaT\s+([\d.eE+-]+)\s*;", content)
            if dt_match:
                info.delta_t = float(dt_match.group(1))

            # Number of processors
            decompose_path = case_path / "system" / "decomposeParDict"
            if decompose_path.exists():
                with open(decompose_path, "r", errors="replace") as f:
                    dc = f.read()
                np_match = re.search(r"numberOfSubdomains\s+(\d+)\s*;", dc)
                if np_match:
                    info.n_processors = int(np_match.group(1))

        except Exception as e:
            logger.debug(f"Could not parse solver info: {e}")

        # Turbulence model
        turb_path = case_path / "constant" / "turbulenceProperties"
        if turb_path.exists():
            try:
                with open(turb_path, "r", errors="replace") as f:
                    tc = f.read()
                model_match = re.search(r"model\s+(\w+)\s*;", tc)
                if model_match:
                    info.turbulence_model = model_match.group(1)
                elif "laminar" in tc.lower():
                    info.turbulence_model = "laminar"
            except Exception:
                pass

        return info

    def _parse_function_objects(self, case_path: Path) -> list[FunctionObjectInfo]:
        """Parse function objects from controlDict."""
        control_path = case_path / "system" / "controlDict"
        if not control_path.exists():
            return []

        fos = []
        try:
            with open(control_path, "r", errors="replace") as f:
                content = f.read()

            # Find functions section
            func_match = re.search(r"functions\s*\{(.+)\}\s*$", content, re.DOTALL)
            if not func_match:
                return []

            func_text = func_match.group(1)

            # Find each function object
            fo_pattern = re.compile(r"(\w+)\s*\{[^}]*type\s+(\w+)", re.DOTALL)
            for match in fo_pattern.finditer(func_text):
                fo_name, fo_type = match.groups()
                if fo_name in ("FoamFile",):
                    continue
                fos.append(FunctionObjectInfo(
                    name=fo_name,
                    fo_type=fo_type,
                ))

            # Check for postProcessing directory outputs
            pp_dir = case_path / "postProcessing"
            if pp_dir.is_dir():
                for fo in fos:
                    fo_output = pp_dir / fo.name
                    if fo_output.is_dir():
                        fo.output_dir = str(fo_output)

        except Exception as e:
            logger.debug(f"Could not parse function objects: {e}")

        return fos

    def _parse_probes(self, case_path: Path) -> list[ProbeInfo]:
        """Parse probe definitions from controlDict or system/ files."""
        probes = []
        # Check postProcessing directory for probe data
        pp_dir = case_path / "postProcessing"
        if pp_dir.is_dir():
            for item in pp_dir.iterdir():
                if item.is_dir() and "probe" in item.name.lower():
                    probes.append(ProbeInfo(
                        name=item.name,
                        fields=self._detect_probe_fields(item),
                    ))
        return probes

    def _detect_probe_fields(self, probe_dir: Path) -> list[str]:
        """Detect which fields a probe set monitors."""
        fields = []
        for time_dir in probe_dir.iterdir():
            if time_dir.is_dir():
                for f in time_dir.iterdir():
                    if f.is_file() and f.name not in fields:
                        fields.append(f.name)
                break  # Only check first time directory
        return fields

    def _parse_sections(self, case_path: Path) -> list[SectionInfo]:
        """Parse sample/section definitions from system/ directory."""
        sections = []

        # Check for sample sets in postProcessing
        pp_dir = case_path / "postProcessing"
        if pp_dir.is_dir():
            for item in pp_dir.iterdir():
                if item.is_dir() and item.name not in ("probes",):
                    # Check if this looks like a sample set
                    for time_dir in item.iterdir():
                        if time_dir.is_dir():
                            sample_files = list(time_dir.glob("*.csv")) + \
                                          list(time_dir.glob("*.dat")) + \
                                          list(time_dir.glob("*.xy"))
                            if sample_files:
                                sections.append(SectionInfo(
                                    name=item.name,
                                    section_type="sample",
                                    fields=[f.stem for f in sample_files],
                                ))
                            break

        return sections

    def _check_decomposed(self, case_path: Path) -> bool:
        """Check if case is decomposed for parallel execution."""
        return (case_path / "processor0").is_dir()
