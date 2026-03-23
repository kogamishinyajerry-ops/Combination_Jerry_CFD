"""OpenFOAM Case Layout Adapter

Defines the structure and layout of an OpenFOAM case directory.
Provides utilities for case directory management and file location.
"""

from typing import Dict, List, Optional, Set
from pathlib import Path
from dataclasses import dataclass
from enum import Enum


class CaseDirectory(str, Enum):
    """Standard OpenFOAM case directories"""
    ZERO = "0"
    CONSTANT = "constant"
    SYSTEM = "system"
    POLY_MESH = "constant/polyMesh"


class CaseFile(str, Enum):
    """Standard OpenFOAM case files"""

    # 0/ directory
    U = "0/U"
    P = "0/p"
    K = "0/k"
    EPSILON = "0/epsilon"
    NUT = "0/nut"
    OMEGA = "0/omega"  # Reserved in v1
    NU_TILDA = "0/nuTilda"  # Reserved in v1
    T = "0/T"  # Reserved in v1

    # constant/ directory
    TRANSPORT_PROPERTIES = "constant/transportProperties"
    TURBULENCE_PROPERTIES = "constant/turbulenceProperties"
    THERMOPHYSICAL_PROPERTIES = "constant/thermophysicalProperties"  # Reserved

    # system/ directory
    CONTROL_DICT = "system/controlDict"
    FV_SCHEMES = "system/fvSchemes"
    FV_SOLUTION = "system/fvSolution"
    DECOMPOSE_PAR_DICT = "system/decomposeParDict"
    SET_FIELDS_DICT = "system/setFieldsDict"

    # constant/polyMesh/ directory
    POINTS = "constant/polyMesh/points"
    FACES = "constant/polyMesh/faces"
    OWNER = "constant/polyMesh/owner"
    NEIGHBOUR = "constant/polyMesh/neighbour"
    BOUNDARY = "constant/polyMesh/boundary"


@dataclass
class CaseStructure:
    """Defines the structure of an OpenFOAM case"""
    case_id: int
    base_path: Path
    project_id: Optional[int] = None

    def get_case_directory(self) -> Path:
        """Get the case directory path"""
        if self.project_id is not None:
            return self.base_path / f"project_{self.project_id}" / f"case_{self.case_id}"
        return self.base_path / f"case_{self.case_id}"

    def get_directory_path(self, directory: CaseDirectory) -> Path:
        """Get path for a specific directory"""
        return self.get_case_directory() / directory.value

    def get_file_path(self, file: CaseFile) -> Path:
        """Get path for a specific file"""
        return self.get_case_directory() / file.value

    def get_zero_directory(self) -> Path:
        """Get 0/ directory path"""
        return self.get_directory_path(CaseDirectory.ZERO)

    def get_constant_directory(self) -> Path:
        """Get constant/ directory path"""
        return self.get_directory_path(CaseDirectory.CONSTANT)

    def get_system_directory(self) -> Path:
        """Get system/ directory path"""
        return self.get_directory_path(CaseDirectory.SYSTEM)

    def get_poly_mesh_directory(self) -> Path:
        """Get constant/polyMesh/ directory path"""
        return self.get_case_directory() / CaseDirectory.POLY_MESH.value

    def directory_exists(self, directory: CaseDirectory) -> bool:
        """Check if a directory exists"""
        return self.get_directory_path(directory).exists()

    def file_exists(self, file: CaseFile) -> bool:
        """Check if a file exists"""
        return self.get_file_path(file).exists()

    def create_directories(self) -> None:
        """Create all standard case directories"""
        self.get_zero_directory().mkdir(parents=True, exist_ok=True)
        self.get_constant_directory().mkdir(parents=True, exist_ok=True)
        self.get_system_directory().mkdir(parents=True, exist_ok=True)
        self.get_poly_mesh_directory().mkdir(parents=True, exist_ok=True)


class CaseLayoutManager:
    """
    Manages OpenFOAM case directory layout and structure.

    v1 scope:
    - Standard case directory layout
    - File path resolution
    - Directory creation
    - Basic validation

    v1 limitations:
    - Does not handle parallel decomposition directories
    - Does not handle multi-region cases
    """

    def __init__(self, base_path: Path):
        self.base_path = base_path

    def create_case_structure(
        self,
        case_id: int,
        project_id: Optional[int] = None,
    ) -> CaseStructure:
        """
        Create a new case structure.

        Args:
            case_id: Case identifier
            project_id: Optional project identifier

        Returns:
            CaseStructure instance
        """
        structure = CaseStructure(
            case_id=case_id,
            base_path=self.base_path,
            project_id=project_id,
        )
        structure.create_directories()
        return structure

    def get_case_structure(
        self,
        case_id: int,
        project_id: Optional[int] = None,
    ) -> CaseStructure:
        """
        Get an existing case structure without creating directories.

        Args:
            case_id: Case identifier
            project_id: Optional project identifier

        Returns:
            CaseStructure instance
        """
        return CaseStructure(
            case_id=case_id,
            base_path=self.base_path,
            project_id=project_id,
        )

    def validate_case_structure(self, case_dir: Path) -> Dict[str, bool]:
        """
        Validate that a case directory has proper structure.

        Args:
            case_dir: Path to case directory

        Returns:
            Dictionary with validation results
        """
        results = {
            "has_zero_dir": (case_dir / "0").exists(),
            "has_constant_dir": (case_dir / "constant").exists(),
            "has_system_dir": (case_dir / "system").exists(),
            "has_poly_mesh_dir": (case_dir / "constant" / "polyMesh").exists(),
            "has_control_dict": (case_dir / "system" / "controlDict").exists(),
            "has_fv_schemes": (case_dir / "system" / "fvSchemes").exists(),
            "has_fv_solution": (case_dir / "system" / "fvSolution").exists(),
        }

        results["is_valid"] = all(results.values())
        return results

    def list_case_files(self, case_dir: Path) -> Dict[str, List[str]]:
        """
        List all files in a case directory.

        Args:
            case_dir: Path to case directory

        Returns:
            Dictionary mapping directory to list of files
        """
        result = {}

        for subdir in ["0", "constant", "system"]:
            subdir_path = case_dir / subdir
            if subdir_path.exists():
                result[subdir] = [f.name for f in subdir_path.iterdir() if f.is_file()]

        # Check polyMesh separately
        poly_mesh_path = case_dir / "constant" / "polyMesh"
        if poly_mesh_path.exists():
            result["constant/polyMesh"] = [
                f.name for f in poly_mesh_path.iterdir() if f.is_file()
            ]

        return result

    def get_required_files_for_solver(
        self,
        solver: str,
        turbulence: str,
    ) -> Set[CaseFile]:
        """
        Get required files for a solver/turbulence combination.

        Args:
            solver: Solver name (simpleFoam, pimpleFoam)
            turbulence: Turbulence model (kEpsilon, kOmegaSST)

        Returns:
            Set of required CaseFiles
        """
        # Always required
        required = {
            CaseFile.CONTROL_DICT,
            CaseFile.FV_SCHEMES,
            CaseFile.FV_SOLUTION,
            CaseFile.TRANSPORT_PROPERTIES,
            CaseFile.TURBULENCE_PROPERTIES,
            CaseFile.U,
            CaseFile.P,
        }

        # Turbulence-specific
        if turbulence == "kEpsilon":
            required.update({CaseFile.K, CaseFile.EPSILON, CaseFile.NUT})
        elif turbulence == "kOmegaSST":
            # v1: omega reserved
            required.update({CaseFile.K, CaseFile.NUT})
        elif turbulence == "SpalartAllmaras":
            # v1: nuTilda reserved
            required.update({CaseFile.NUT})

        return required

    def get_mesh_files(self) -> Set[CaseFile]:
        """Get required mesh files"""
        return {
            CaseFile.POINTS,
            CaseFile.FACES,
            CaseFile.OWNER,
            CaseFile.NEIGHBOUR,
            CaseFile.BOUNDARY,
        }

    def estimate_case_size(self, case_dir: Path) -> Dict[str, int]:
        """
        Estimate the size of a case directory.

        Args:
            case_dir: Path to case directory

        Returns:
            Dictionary with size information in bytes
        """
        total_size = 0
        directory_sizes = {}

        for item in case_dir.rglob("*"):
            if item.is_file():
                size = item.stat().st_size
                total_size += size

                # Add to directory size
                parent = str(item.relative_to(case_dir).parent)
                directory_sizes[parent] = directory_sizes.get(parent, 0) + size

        return {
            "total_bytes": total_size,
            "directory_sizes": directory_sizes,
        }


class ParallelCaseLayout:
    """
    Handles parallel case decomposition layout.

    v1: Basic support for processor directories
    """

    PROCESSOR_PREFIX = "processor"

    def get_processor_directories(self, case_dir: Path) -> List[Path]:
        """Get all processor directories in a case"""
        if not case_dir.exists():
            return []

        return [
            d for d in case_dir.iterdir()
            if d.is_dir() and d.name.startswith(self.PROCESSOR_PREFIX)
        ]

    def get_decomposition_count(self, case_dir: Path) -> int:
        """Get number of processor directories"""
        return len(self.get_processor_directories(case_dir))

    def create_processor_directories(
        self,
        case_dir: Path,
        n_processors: int,
    ) -> List[Path]:
        """Create processor directories for decomposition"""
        created = []

        for i in range(n_processors):
            proc_dir = case_dir / f"{self.PROCESSOR_PREFIX}{i}"
            proc_dir.mkdir(parents=True, exist_ok=True)
            created.append(proc_dir)

        return created
