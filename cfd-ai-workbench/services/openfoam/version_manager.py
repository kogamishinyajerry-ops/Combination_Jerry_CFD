"""
OpenFOAM 版本管理器

支持多版本 OpenFOAM 的安装、检测、切换和管理。
"""

from __future__ import annotations

import os
import re
import subprocess
import shutil
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

logger = logging.getLogger(__name__)


class InstallType(Enum):
    """安装类型"""
    DOCKER = "docker"
    NATIVE = "native"      # 本机安装
    WSL = "wsl"           # Windows WSL
    SINGULARITY = "singularity"


class SolverCategory(Enum):
    """求解器分类"""
    STEADY_STATE = "steady_state"
    TRANSIENT = "transient"
    COMPRESSIBLE = "compressible"
    INCOMPRESSIBLE = "incompressible"
    MULTIPHASE = "multiphase"
    HEAT_TRANSFER = "heat_transfer"
    ELECTROMAGNETIC = "electromagnetic"


@dataclass
class OpenFOAMVersion:
    """OpenFOAM 版本信息"""
    major: int
    minor: int
    patch: int = 0
    install_type: InstallType = InstallType.DOCKER
    path: Optional[str] = None
    docker_image: Optional[str] = None
    bashrc_path: Optional[str] = None
    wm_project_version: str = ""
    available: bool = True
    supported_solvers: List[str] = field(default_factory=list)
    api_level: int = 0  # API 兼容级别

    @property
    def version_tuple(self) -> Tuple[int, int, int]:
        """版本号元组"""
        return (self.major, self.minor, self.patch)

    @property
    def version_string(self) -> str:
        """版本字符串"""
        if self.patch == 0:
            return f"{self.major}{self.minor:02d}"
        return f"{self.major}{self.minor:02d}_{self.patch}"

    @property
    def display_name(self) -> str:
        """显示名称"""
        return f"OpenFOAM-{self.version_string}"

    @property
    def full_version(self) -> str:
        """完整版本"""
        return f"v{self.major}.{self.minor}.{self.patch}"

    def __str__(self) -> str:
        return self.display_name

    def __lt__(self, other) -> bool:
        return self.version_tuple < other.version_tuple

    def __le__(self, other) -> bool:
        return self.version_tuple <= other.version_tuple

    def __gt__(self, other) -> bool:
        return self.version_tuple > other.version_tuple

    def __ge__(self, other) -> bool:
        return self.version_tuple >= other.version_tuple

    def __eq__(self, other) -> bool:
        return self.version_tuple == other.version_tuple


@dataclass
class SolverInfo:
    """求解器信息"""
    name: str
    category: SolverCategory
    description: str = ""
    steady: bool = True
    compressible: bool = False
    turbulent: bool = True
    multiphase: bool = False
    requires_special: bool = False
    min_version: Optional[OpenFOAMVersion] = None
    deprecated_in: Optional[OpenFOAMVersion] = None
    replaced_by: Optional[str] = None


# 内置 OpenFOAM 版本数据库
BUILTIN_VERSIONS = {
    "2406": OpenFOAMVersion(
        major=24, minor=6, patch=0,
        install_type=InstallType.DOCKER,
        docker_image="openfoam/openfoam-dev:2406",
        api_level=2406,
    ),
    "2306": OpenFOAMVersion(
        major=23, minor=6, patch=0,
        install_type=InstallType.DOCKER,
        docker_image="openfoam/openfoam-dev:2306",
        api_level=2306,
    ),
    "2212": OpenFOAMVersion(
        major=22, minor=12, patch=0,
        install_type=InstallType.DOCKER,
        docker_image="openfoam/openfoam:2212",
        api_level=2212,
    ),
    "2112": OpenFOAMVersion(
        major=21, minor=12, patch=0,
        install_type=InstallType.DOCKER,
        docker_image="openfoam/openfoam:2112",
        api_level=2112,
    ),
    "10": OpenFOAMVersion(
        major=10, minor=0, patch=0,
        install_type=InstallType.DOCKER,
        docker_image="openfoam/openfoam:10",
        api_level=1000,
    ),
    "9": OpenFOAMVersion(
        major=9, minor=0, patch=0,
        install_type=InstallType.DOCKER,
        docker_image="openfoam/openfoam:9",
        api_level=900,
    ),
    "8": OpenFOAMVersion(
        major=8, minor=0, patch=0,
        install_type=InstallType.DOCKER,
        docker_image="openfoam/openfoam:8",
        api_level=800,
    ),
    "7": OpenFOAMVersion(
        major=7, minor=0, patch=0,
        install_type=InstallType.DOCKER,
        docker_image="openfoam/openfoam:7",
        api_level=700,
    ),
}

# 标准求解器列表
STANDARD_SOLVERS = [
    SolverInfo("simpleFoam", SolverCategory.INCOMPRESSIBLE,
               "Steady-state solver for incompressible, turbulent flow"),
    SolverInfo("pimpleFoam", SolverCategory.TRANSIENT,
               "Transient solver for incompressible, turbulent flow"),
    SolverInfo("pisoFoam", SolverCategory.TRANSIENT,
               "Transient solver for incompressible flow (PISO algorithm)"),
    SolverInfo("icoFoam", SolverCategory.INCOMPRESSIBLE,
               "Transient solver for laminar, incompressible flow"),
    SolverInfo("nonNewtonianIcoFoam", SolverCategory.INCOMPRESSIBLE,
               "Transient solver for laminar, non-Newtonian flow"),
    SolverInfo("rasInterFoam", SolverCategory.MULTIPHASE,
               "Transient solver for two incompressible fluids"),
    SolverInfo("interFoam", SolverCategory.MULTIPHASE,
               "Transient solver for two incompressible, isothermal fluids"),
    SolverInfo("multiphaseInterFoam", SolverCategory.MULTIPHASE,
               "Solver for n incompressible fluids"),
    SolverInfo("compressibleInterFoam", SolverCategory.MULTIPHASE,
               "Solver for 2 compressible, non-isothermal fluids"),
    SolverInfo("sonicFoam", SolverCategory.COMPRESSIBLE,
               "Transient solver for trans-sonic/supersonic, laminar flow"),
    SolverInfo("rhoPimpleFoam", SolverCategory.TRANSIENT,
               "Transient solver for compressible, turbulent flow"),
    SolverInfo("rhoSimpleFoam", SolverCategory.COMPRESSIBLE,
               "Steady-state solver for compressible, turbulent flow"),
    SolverInfo("buoyantSimpleFoam", SolverCategory.HEAT_TRANSFER,
               "Steady-state solver for buoyant, turbulent flow"),
    SolverInfo("buoyantPimpleFoam", SolverCategory.HEAT_TRANSFER,
               "Transient solver for buoyant, turbulent flow"),
    SolverInfo("chtMultiRegionFoam", SolverCategory.HEAT_TRANSFER,
               "Conjugate heat transfer solver"),
    SolverInfo("laplacianFoam", SolverCategory.STEADY_STATE,
               "Laplacian equation solver"),
    SolverInfo("potentialFoam", SolverCategory.STEADY_STATE,
               "Potential flow solver"),
]


class OpenFOAMVersionManager:
    """
    OpenFOAM 版本管理器

    功能：
    - 版本检测和发现
    - 版本切换
    - 求解器兼容性检查
    - Docker 镜像管理
    """

    def __init__(self, default_version: str = "2406"):
        self._default_version = default_version
        self._installed_versions: Dict[str, OpenFOAMVersion] = {}
        self._active_version: Optional[OpenFOAMVersion] = None
        self._solver_db: Dict[str, SolverInfo] = {}

        # 初始化内置版本
        self._init_builtin_versions()
        self._init_solver_db()

    def _init_builtin_versions(self) -> None:
        """初始化内置版本数据库"""
        self._installed_versions.update(BUILTIN_VERSIONS)

    def _init_solver_db(self) -> None:
        """初始化求解器数据库"""
        for solver in STANDARD_SOLVERS:
            self._solver_db[solver.name] = solver

    def detect_available_versions(self) -> List[OpenFOAMVersion]:
        """检测系统中可用的 OpenFOAM 版本"""
        available = []

        # 检测 Docker 版本
        for version_code, version in BUILTIN_VERSIONS.items():
            if version.install_type == InstallType.DOCKER:
                if self._check_docker_image(version.docker_image):
                    version.available = True
                else:
                    version.available = False
                available.append(version)

        # 检测本机安装
        native_versions = self._detect_native_installations()
        for version in native_versions:
            existing = self._installed_versions.get(version.version_string)
            if existing:
                existing.available = True
                existing.path = version.path
                existing.bashrc_path = version.bashrc_path
                existing.install_type = version.install_type
            else:
                self._installed_versions[version.version_string] = version

            if version.available:
                available.append(version)

        return sorted(available, reverse=True)

    def _check_docker_image(self, image: Optional[str]) -> bool:
        """检查 Docker 镜像是否存在"""
        if not image:
            return False

        try:
            result = subprocess.run(
                ["docker", "image", "inspect", image],
                capture_output=True,
                timeout=10,
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    def _detect_native_installations(self) -> List[OpenFOAMVersion]:
        """检测本机安装的 OpenFOAM"""
        versions = []

        # 常见安装路径
        search_paths = [
            "/opt/openfoam",
            "/usr/local/openfoam",
            Path.home() / "OpenFOAM",
        ]

        for base_path in search_paths:
            base_path = Path(base_path)
            if not base_path.exists():
                continue

            # 查找版本目录
            for entry in base_path.iterdir():
                if not entry.is_dir():
                    continue

                # 解析版本号
                match = re.match(r"openfoam?(\d+)", entry.name.lower())
                if match:
                    version_str = match.group(1)
                    version = self._parse_version_string(version_str)

                    if version:
                        bashrc_path = entry / "etc" / "bashrc"
                        version.path = str(entry)
                        version.bashrc_path = str(bashrc_path) if bashrc_path.exists() else None
                        version.available = bashrc_path.exists()
                        version.install_type = InstallType.NATIVE
                        versions.append(version)

        return versions

    def _parse_version_string(self, version_str: str) -> Optional[OpenFOAMVersion]:
        """解析版本字符串"""
        # 移除 'v' 前缀
        version_str = version_str.lstrip("vV")

        # 解析版本
        if len(version_str) == 4:
            major = int(version_str[:2])
            minor = int(version_str[2:4])
            return OpenFOAMVersion(major=major, minor=minor)
        elif len(version_str) >= 2:
            major = int(version_str[:2])
            minor = int(version_str[2:]) if len(version_str) > 2 else 0
            return OpenFOAMVersion(major=major, minor=minor)

        return None

    def get_version(self, version_code: str) -> Optional[OpenFOAMVersion]:
        """获取指定版本"""
        return self._installed_versions.get(version_code)

    def list_versions(
        self,
        available_only: bool = False,
        install_type: Optional[InstallType] = None,
    ) -> List[OpenFOAMVersion]:
        """
        列出版本

        Args:
            available_only: 仅显示可用版本
            install_type: 过滤安装类型

        Returns:
            版本列表（降序排列）
        """
        versions = list(self._installed_versions.values())

        if available_only:
            versions = [v for v in versions if v.available]

        if install_type:
            versions = [v for v in versions if v.install_type == install_type]

        return sorted(versions, reverse=True)

    def get_solver(
        self,
        solver_name: str,
        version: Optional[OpenFOAMVersion] = None,
    ) -> Optional[SolverInfo]:
        """
        获取求解器信息

        Args:
            solver_name: 求解器名称
            version: OpenFOAM 版本

        Returns:
            SolverInfo 或 None
        """
        solver = self._solver_db.get(solver_name)
        if solver is None:
            return None

        # 检查版本兼容性
        if version and solver.min_version:
            if version < solver.min_version:
                return None

        # 检查是否已弃用
        if version and solver.deprecated_in:
            if version >= solver.deprecated_in:
                # 返回替代求解器
                if solver.replaced_by:
                    return self._solver_db.get(solver.replaced_by)

        return solver

    def list_solvers(
        self,
        category: Optional[SolverCategory] = None,
        version: Optional[OpenFOAMVersion] = None,
    ) -> List[SolverInfo]:
        """
        列出求解器

        Args:
            category: 求解器分类过滤
            version: OpenFOAM 版本

        Returns:
            求解器列表
        """
        solvers = list(self._solver_db.values())

        if category:
            solvers = [s for s in solvers if s.category == category]

        if version:
            solvers = [
                s for s in solvers
                if s.min_version is None or version >= s.min_version
            ]

        return solvers

    def get_compatible_solvers(
        self,
        version: OpenFOAMVersion,
        category: Optional[SolverCategory] = None,
    ) -> List[str]:
        """
        获取版本兼容的求解器列表

        Args:
            version: OpenFOAM 版本
            category: 求解器分类

        Returns:
            求解器名称列表
        """
        solvers = self.list_solvers(category=category, version=version)
        return [s.name for s in solvers]

    def check_solver_compatibility(
        self,
        solver_name: str,
        version: OpenFOAMVersion,
    ) -> Tuple[bool, Optional[str]]:
        """
        检查求解器与版本的兼容性

        Args:
            solver_name: 求解器名称
            version: OpenFOAM 版本

        Returns:
            (是否兼容, 替代求解器或错误信息)
        """
        solver = self.get_solver(solver_name, version)

        if solver is None:
            # 尝试查找替代
            for s in self._solver_db.values():
                if s.replaced_by == solver_name:
                    return (False, s.name)
            return (False, f"Solver {solver_name} not found")

        if solver.min_version and version < solver.min_version:
            return (False, f"Requires OpenFOAM {solver.min_version.full_version}+")

        if solver.deprecated_in and version >= solver.deprecated_in:
            replacement = solver.replaced_by or "No replacement"
            return (False, f"Deprecated, use {replacement}")

        return (True, None)

    def get_recommended_solver(
        self,
        category: SolverCategory,
        version: OpenFOAMVersion,
    ) -> Optional[str]:
        """获取推荐求解器"""
        solvers = self.list_solvers(category=category, version=version)

        # 优先选择 steady-state solver
        for solver in solvers:
            if solver.steady and not solver.requires_special:
                return solver.name

        return solvers[0].name if solvers else None

    def get_environment_setup(
        self,
        version: OpenFOAMVersion,
    ) -> Dict[str, str]:
        """
        获取版本环境设置

        Args:
            version: OpenFOAM 版本

        Returns:
            环境变量字典
        """
        env = {}

        if version.install_type == InstallType.DOCKER:
            # Docker 环境通过容器处理
            env["FOAM_API"] = str(version.api_level)
        else:
            # 本机安装
            if version.bashrc_path:
                foam_dir = str(Path(version.bashrc_path).parent.parent)
                env["WM_PROJECT_DIR"] = foam_dir
                env["FOAM_API"] = str(version.api_level)

        return env

    def get_command_wrapper(
        self,
        version: OpenFOAMVersion,
        command: str,
    ) -> str:
        """
        获取命令包装器

        Args:
            version: OpenFOAM 版本
            command: 要执行的命令

        Returns:
            包装后的命令字符串
        """
        if version.install_type == InstallType.DOCKER:
            return f"docker run --rm -v $PWD:{version.path or '/workspace'} {version.docker_image} {command}"
        else:
            bashrc = version.bashrc_path or ""
            return f". {bashrc} 2>/dev/null && {command}"

    def create_version_switcher(
        self,
        target_version: OpenFOAMVersion,
    ) -> str:
        """
        创建版本切换脚本

        Args:
            target_version: 目标版本

        Returns:
            Shell 脚本内容
        """
        script = f"""#!/bin/bash
# Switch to OpenFOAM {target_version.version_string}

if [ -n "$WM_PROJECT_DIR" ]; then
    echo "Deactivating current OpenFOAM environment..."
    # 清理当前环境
    unset WM_PROJECT_DIR
    unset WM_PROJECT
    unset WM_PROJECT_VERSION
fi
"""

        if target_version.install_type == InstallType.NATIVE:
            if target_version.bashrc_path:
                script += f"""
echo "Activating OpenFOAM {target_version.version_string}..."
. {target_version.bashrc_path}
echo "OpenFOAM {target_version.version_string} activated"
echo "WM_PROJECT_DIR: $WM_PROJECT_DIR"
"""
        else:
            script += f"""
echo "Using Docker for OpenFOAM {target_version.version_string}"
alias openfoam="docker run --rm -v $PWD:/workspace {target_version.docker_image}"
echo "Docker alias created. Use 'openfoam <command>' to run OpenFOAM commands."
"""

        return script


# 全局版本管理器实例
_version_manager: Optional[OpenFOAMVersionManager] = None


def get_version_manager() -> OpenFOAMVersionManager:
    """获取全局版本管理器"""
    global _version_manager
    if _version_manager is None:
        _version_manager = OpenFOAMVersionManager()
    return _version_manager


def detect_versions() -> List[OpenFOAMVersion]:
    """检测可用版本"""
    return get_version_manager().detect_available_versions()


def get_version(version_code: str) -> Optional[OpenFOAMVersion]:
    """获取指定版本"""
    return get_version_manager().get_version(version_code)


def list_available_solvers(version_code: str = "2406") -> List[str]:
    """列出可用求解器"""
    manager = get_version_manager()
    version = manager.get_version(version_code)
    if version:
        return manager.get_compatible_solvers(version)
    return []


def check_compatibility(
    solver_name: str,
    version_code: str = "2406",
) -> Tuple[bool, Optional[str]]:
    """检查求解器兼容性"""
    manager = get_version_manager()
    version = manager.get_version(version_code)
    if not version:
        return (False, f"Version {version_code} not found")
    return manager.check_solver_compatibility(solver_name, version)
