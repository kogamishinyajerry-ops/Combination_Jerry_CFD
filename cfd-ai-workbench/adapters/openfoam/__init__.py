"""OpenFOAM Adapter Package

Provides isolation for OpenFOAM-specific operations.
This allows services to remain independent of OpenFOAM implementation details.
"""

from .dictionary_io import FoamDictionaryIO, FoamDictionaryWriter
from .case_layout import (
    CaseDirectory,
    CaseFile,
    CaseStructure,
    CaseLayoutManager,
    ParallelCaseLayout,
)
from .boundary_utils import (
    FoamBCType,
    FoamFieldType,
    BoundaryCondition,
    BoundaryPatch,
    BoundaryConditionMapper,
    BoundaryFieldFormatter,
    DimensionFormatter,
    VectorFormatter,
)
from .runtime_commands import OpenFOAMCommands
from .log_parsers import OpenFOAMLogParser
from .process_utils import ProcessManager, ProcessTimeoutError, sanitize_log_output
from .version_detector import (
    OpenFOAMVersion,
    VersionInfo,
    VersionDetector,
    detect_openfoam_version,
    get_bashrc_path,
    is_version_available,
    get_available_versions,
    is_command_available,
    get_detector,
)
from .docker_client import (
    OpenFOAMDockerClient,
    DockerExecutionResult,
    SolverProgress,
    get_default_client,
)

__all__ = [
    # Dictionary IO
    "FoamDictionaryIO",
    "FoamDictionaryWriter",
    # Case Layout
    "CaseDirectory",
    "CaseFile",
    "CaseStructure",
    "CaseLayoutManager",
    "ParallelCaseLayout",
    # Boundary Utils
    "FoamBCType",
    "FoamFieldType",
    "BoundaryCondition",
    "BoundaryPatch",
    "BoundaryConditionMapper",
    "BoundaryFieldFormatter",
    "DimensionFormatter",
    "VectorFormatter",
    # Runtime Commands
    "OpenFOAMCommands",
    # Log Parsers
    "OpenFOAMLogParser",
    # Process Utils
    "ProcessManager",
    "ProcessTimeoutError",
    "sanitize_log_output",
    # P2-M3A: Version Detection
    "OpenFOAMVersion",
    "VersionInfo",
    "VersionDetector",
    "detect_openfoam_version",
    "get_bashrc_path",
    "is_version_available",
    "get_available_versions",
    "is_command_available",
    "get_detector",
    # Docker Client
    "OpenFOAMDockerClient",
    "DockerExecutionResult",
    "SolverProgress",
    "get_default_client",
]
