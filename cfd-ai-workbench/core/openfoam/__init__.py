"""
OpenFOAM 模块

提供 OpenFOAM 版本管理、适配器和运行器。
"""

from .version_manager import (
    OpenFOAMVersion,
    SolverInfo,
    OpenFOAMInstallation,
    OpenFOAMVersionManager,
    get_version_manager,
    detect_openfoam_versions,
    get_available_solvers,
)

__all__ = [
    "OpenFOAMVersion",
    "SolverInfo",
    "OpenFOAMInstallation",
    "OpenFOAMVersionManager",
    "get_version_manager",
    "detect_openfoam_versions",
    "get_available_solvers",
]
