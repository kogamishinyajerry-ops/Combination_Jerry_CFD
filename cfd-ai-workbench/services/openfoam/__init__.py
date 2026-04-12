"""
OpenFOAM 服务模块

提供 OpenFOAM 多版本管理、求解器兼容性检查和版本切换功能。
"""

from .version_manager import (
    InstallType,
    SolverCategory,
    OpenFOAMVersion,
    SolverInfo,
    OpenFOAMVersionManager,
    BUILTIN_VERSIONS,
    STANDARD_SOLVERS,
    get_version_manager,
    detect_versions,
    get_version,
    list_available_solvers,
    check_compatibility,
)

__all__ = [
    # Enums
    "InstallType",
    "SolverCategory",
    # Models
    "OpenFOAMVersion",
    "SolverInfo",
    "OpenFOAMVersionManager",
    # Constants
    "BUILTIN_VERSIONS",
    "STANDARD_SOLVERS",
    # Helpers
    "get_version_manager",
    "detect_versions",
    "get_version",
    "list_available_solvers",
    "check_compatibility",
]
