"""
OpenFOAM 版本管理器

管理多个 OpenFOAM 版本的检测、切换和兼容性。
"""

import os
import re
import logging
import subprocess
from typing import Dict, List, Optional, Tuple, Set
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import json

logger = logging.getLogger(__name__)


class OpenFOAMVersion(Enum):
    """OpenFOAM 版本枚举"""
    # OpenFOAM.org 版本
    V9 = "9"
    V10 = "10"
    V11 = "11"

    # OpenFOAM.com 版本 (v 格式)
    V1606 = "1606"
    V1706 = "1706"
    V1806 = "1806"
    V1906 = "1906"
    V2006 = "2006"
    V2106 = "2106"
    V2112 = "2112"
    V2212 = "2212"
    V2306 = "2306"
    V2312 = "2312"

    # 兼容格式
    @classmethod
    def from_string(cls, version_str: str) -> Optional['OpenFOAMVersion']:
        """从字符串解析版本"""
        # 移除 "v" 前缀
        clean = version_str.lower().lstrip('v')

        # 尝试匹配
        for v in cls:
            if v.value == clean or clean.startswith(v.value):
                return v

        return None

    def is_com(self) -> bool:
        """是否是 .com 版本"""
        return int(self.value) >= 1606

    def is_org(self) -> bool:
        """是否是 .org 版本"""
        return not self.is_com()

    def major_minor(self) -> Tuple[int, int]:
        """获取主版本号和次版本号"""
        if self.is_com():
            if len(self.value) == 4:
                return int(self.value[:2]), int(self.value[2:])
            return int(self.value[:2]), 0
        else:
            return int(self.value), 0


@dataclass
class SolverInfo:
    """求解器信息"""
    name: str
    category: str
    description: str = ""
    min_version: Optional[OpenFOAMVersion] = None
    max_version: Optional[OpenFOAMVersion] = None
    deprecated: bool = False
    replaced_by: Optional[str] = None


@dataclass
class OpenFOAMInstallation:
    """OpenFOAM 安装信息"""
    version: OpenFOAMVersion
    path: Path
    type: str = "unknown"  # "org" or "com"
    env_script: Optional[Path] = None
    wm_project: str = ""
    wm_project_version: str = ""
    arch: str = ""
    compilers: Dict[str, str] = field(default_factory=dict)
    mpi: Optional[str] = None
    available_solvers: Set[str] = field(default_factory=set)
    detected_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            "version": self.version.value,
            "type": self.type,
            "path": str(self.path),
            "wm_project": self.wm_project,
            "wm_project_version": self.wm_project_version,
            "arch": self.arch,
            "compilers": self.compilers,
            "mpi": self.mpi,
            "available_solvers": list(self.available_solvers),
            "detected_at": self.detected_at.isoformat(),
        }


class OpenFOAMVersionManager:
    """
    OpenFOAM 版本管理器

    检测系统中安装的 OpenFOAM 版本，管理版本切换。
    """

    # 求解器兼容性数据库
    SOLVER_DATABASE: Dict[str, SolverInfo] = {
        # 不可压缩求解器
        "simpleFoam": SolverInfo(
            name="simpleFoam",
            category="incompressible",
            description="Steady-state solver for incompressible flows",
        ),
        "pimpleFoam": SolverInfo(
            name="pimpleFoam",
            category="incompressible",
            description="Transient solver for incompressible flows",
        ),
        "pisoFoam": SolverInfo(
            name="pisoFoam",
            category="incompressible",
            description="Transient solver for incompressible flows (PISO)",
        ),

        # 可压缩求解器
        "sonicFoam": SolverInfo(
            name="sonicFoam",
            category="compressible",
            description="Transient solver for compressible laminar flows",
        ),
        "rhoPimpleFoam": SolverInfo(
            name="rhoPimpleFoam",
            category="compressible",
            description="Transient solver for compressible turbulent flows",
        ),
        "rhoSimpleFoam": SolverInfo(
            name="rhoSimpleFoam",
            category="compressible",
            description="Steady-state solver for compressible turbulent flows",
        ),

        # 多相流求解器
        "interFoam": SolverInfo(
            name="interFoam",
            category="multiphase",
            description="Solver for 2 incompressible fluids (VOF)",
        ),
        "multiphaseInterFoam": SolverInfo(
            name="multiphaseInterFoam",
            category="multiphase",
            description="Solver for multiple incompressible fluids",
        ),

        # 热求解器
        "buoyantSimpleFoam": SolverInfo(
            name="buoyantSimpleFoam",
            category="heat",
            description="Steady-state solver for buoyant turbulent flows",
        ),
        "buoyantPimpleFoam": SolverInfo(
            name="buoyantPimpleFoam",
            category="heat",
            description="Transient solver for buoyant turbulent flows",
        ),

        # 传热求解器
        "chtMultiRegionFoam": SolverInfo(
            name="chtMultiRegionFoam",
            category="conjugate_heat",
            description="Conjugate heat transfer solver",
        ),

        # 网格/运动网格求解器
        "pimpleDyMFoam": SolverInfo(
            name="pimpleDyMFoam",
            category="dynamic_mesh",
            description="Transient solver with moving mesh",
        ),

        # DNS/LES
        "dnsFoam": SolverInfo(
            name="dnsFoam",
            category="dns",
            description="Direct numerical simulation solver",
        ),
        "lesInterFoam": SolverInfo(
            name="lesInterFoam",
            category="les",
            description="Large eddy simulation for multiphase flow",
        ),

        # 其他
        "laplacianFoam": SolverInfo(
            name="laplacianFoam",
            category="basic",
            description="Laplacian equation solver",
        ),
        "potentialFoam": SolverInfo(
            name="potentialFoam",
            category="basic",
            description="Potential flow solver",
        ),
    }

    def __init__(self):
        self._installations: Dict[OpenFOAMVersion, OpenFOAMInstallation] = {}
        self._active_version: Optional[OpenFOAMVersion] = None

    def detect_installations(self) -> Dict[OpenFOAMVersion, OpenFOAMInstallation]:
        """
        检测系统中所有 OpenFOAM 安装

        Returns:
            版本到安装信息的映射
        """
        installations = {}

        # 检查常见的安装路径
        search_paths = [
            Path("/opt/openfoam"),
            Path("/usr/local/openfoam"),
            Path.home() / "OpenFOAM",
            Path("/opt"),
        ]

        for base_path in search_paths:
            if not base_path.exists():
                continue

            # 查找版本目录
            for entry in base_path.iterdir():
                if not entry.is_dir():
                    continue

                version = self._parse_version_from_path(entry)
                if version:
                    install = self._probe_installation(version, entry)
                    if install:
                        installations[version] = install

        # 检查环境变量
        env_version = self._detect_from_env()
        if env_version and env_version not in installations:
            # 从环境变量推断路径
            foam_path = os.environ.get("WM_PROJECT_DIR")
            if foam_path:
                install = self._probe_installation(env_version, Path(foam_path))
                if install:
                    installations[env_version] = install

        self._installations = installations
        logger.info(f"Detected {len(installations)} OpenFOAM installations")

        return installations

    def _parse_version_from_path(self, path: Path) -> Optional[OpenFOAMVersion]:
        """从路径解析版本"""
        name = path.name.upper()

        # 尝试直接匹配
        version = OpenFOAMVersion.from_string(name)
        if version:
            return version

        # 检查父目录
        parent = path.parent.name.upper()
        return OpenFOAMVersion.from_string(parent)

    def _probe_installation(
        self,
        version: OpenFOAMVersion,
        path: Path,
    ) -> Optional[OpenFOAMInstallation]:
        """探测 OpenFOAM 安装"""
        # 查找环境脚本
        etc_dir = path / "etc"
        if not etc_dir.exists():
            return None

        # 检测类型
        bashrc = etc_dir / "bashrc"
        if not bashrc.exists():
            return None

        # 读取 bashrc 获取信息
        install = OpenFOAMInstallation(
            version=version,
            path=path,
            env_script=bashrc,
        )

        # 尝试读取版本信息
        try:
            content = bashrc.read_text()

            # 提取 WM_PROJECT 和 WM_PROJECT_VERSION
            wm_project_match = re.search(r'WM_PROJECT\s*=\s*["\']?(\w+)["\']?', content)
            if wm_project_match:
                install.wm_project = wm_project_match.group(1)

            version_match = re.search(r'WM_PROJECT_VERSION\s*=\s*["\']?([\w.]+)["\']?', content)
            if version_match:
                install.wm_project_version = version_match.group(1)

            # 确定类型
            if "COM" in install.wm_project.upper() or "ESI" in install.wm_project.upper():
                install.type = "com"
            elif "OPENFOAM" in install.wm_project.upper():
                install.type = "org"

        except Exception as e:
            logger.debug(f"Failed to read bashrc: {e}")

        # 扫描可用求解器
        install.available_solvers = self._scan_solvers(path)

        return install

    def _scan_solvers(self, path: Path) -> Set[str]:
        """扫描可用的求解器"""
        solvers = set()

        # 查找求解器目录
        for solver_dir in [
            path / "applications" / "solvers",
            path / "platforms" / "linux64Gcc" / "bin",
        ]:
            if not solver_dir.exists():
                continue

            # 递归查找可执行文件
            for root, dirs, files in os.walk(solver_dir):
                for file in files:
                    if "Foam" in file and not file.startswith("."):
                        # 移除可能的扩展名
                        solver_name = Path(file).stem
                        solvers.add(solver_name)

        return solvers

    def _detect_from_env(self) -> Optional[OpenFOAMVersion]:
        """从环境变量检测版本"""
        foam_dir = os.environ.get("WM_PROJECT_DIR")
        if not foam_dir:
            return None

        foam_version = os.environ.get("WM_PROJECT_VERSION")
        if foam_version:
            return OpenFOAMVersion.from_string(foam_version)

        return self._parse_version_from_path(Path(foam_dir))

    def get_installations(self) -> Dict[OpenFOAMVersion, OpenFOAMInstallation]:
        """获取检测到的安装"""
        if not self._installations:
            self.detect_installations()
        return self._installations

    def get_active_version(self) -> Optional[OpenFOAMVersion]:
        """获取当前激活的版本"""
        if self._active_version:
            return self._active_version

        # 从环境变量获取
        version = self._detect_from_env()
        if version:
            self._active_version = version
        return version

    def activate_version(
        self,
        version: OpenFOAMVersion,
        installation: Optional[OpenFOAMInstallation] = None,
    ) -> bool:
        """
        激活指定版本

        注意：这不会修改当前 shell 环境，只返回需要执行的命令。

        Args:
            version: 要激活的版本
            installation: 安装信息（如果不提供则自动查找）

        Returns:
            是否成功
        """
        if installation is None:
            installations = self.get_installations()
            if version not in installations:
                logger.error(f"OpenFOAM {version.value} not found in installations")
                return False
            installation = installations[version]

        if not installation.env_script:
            logger.error(f"No env script found for {version.value}")
            return False

        self._active_version = version
        logger.info(f"Activated OpenFOAM {version.value}")
        return True

    def get_activation_commands(
        self,
        version: OpenFOAMVersion,
    ) -> List[str]:
        """
        获取激活版本的 shell 命令

        Returns:
            需要在 shell 中执行的命令列表
        """
        installations = self.get_installations()

        if version not in installations:
            return []

        install = installations[version]

        if install.env_script:
            return [f"source {install.env_script}"]

        return []

    def is_solver_available(
        self,
        solver_name: str,
        version: Optional[OpenFOAMVersion] = None,
    ) -> bool:
        """
        检查求解器是否可用

        Args:
            solver_name: 求解器名称
            version: OpenFOAM 版本（None 表示使用当前版本）

        Returns:
            是否可用
        """
        if version:
            installations = self.get_installations()
            if version not in installations:
                return False
            return solver_name in installations[version].available_solvers

        # 检查数据库
        return solver_name in self.SOLVER_DATABASE

    def get_solver_info(self, solver_name: str) -> Optional[SolverInfo]:
        """获取求解器信息"""
        return self.SOLVER_DATABASE.get(solver_name)

    def find_solvers_by_category(self, category: str) -> List[SolverInfo]:
        """按类别查找求解器"""
        return [
            info for info in self.SOLVER_DATABASE.values()
            if info.category == category
        ]

    def get_compatible_solvers(
        self,
        version: OpenFOAMVersion,
    ) -> List[SolverInfo]:
        """获取指定版本兼容的求解器"""
        compatible = []

        for solver_info in self.SOLVER_DATABASE.values():
            # 检查版本范围
            if solver_info.min_version and version.major_minor() < solver_info.min_version.major_minor():
                continue
            if solver_info.max_version and version.major_minor() > solver_info.max_version.major_minor():
                continue

            compatible.append(solver_info)

        return compatible

    def get_solver_alternatives(self, solver_name: str) -> List[str]:
        """获取求解器的替代方案"""
        solver_info = self.get_solver_info(solver_name)
        if not solver_info:
            return []

        alternatives = []

        # 同类别的其他求解器
        for info in self.SOLVER_DATABASE.values():
            if info.category == solver_info.category and info.name != solver_name:
                alternatives.append(info.name)

        return alternatives

    def validate_case_compatibility(
        self,
        case_path: Path,
        target_version: OpenFOAMVersion,
    ) -> Tuple[bool, List[str]]:
        """
        验证案例与目标版本的兼容性

        Args:
            case_path: 案例路径
            target_version: 目标 OpenFOAM 版本

        Returns:
            (是否兼容, 警告/错误列表)
        """
        issues = []

        # 检查案例目录
        if not case_path.exists():
            return False, ["Case directory does not exist"]

        # 检查系统目录
        system_dir = case_path / "system"
        if not system_dir.exists():
            issues.append("Missing system directory")

        # 检查 controlDict
        control_dict = system_dir / "controlDict"
        if control_dict.exists():
            content = control_dict.read_text()

            # 检查不兼容的选项
            if "application" in content:
                # 提取求解器名称
                match = re.search(r'application\s+(\w+);', content)
                if match:
                    solver_name = match.group(1).strip('"\'')
                    if not self.is_solver_available(solver_name, target_version):
                        issues.append(
                            f"Solver '{solver_name}' may not be available in OpenFOAM {target_version.value}"
                        )

        # 检查边界条件
        fv_schemes = system_dir / "fvSchemes"
        if fv_schemes.exists():
            content = fv_schemes.read_text()

            # 检查旧的语法
            if "divSchemes" in content:
                issues.append(
                    "Found legacy 'divSchemes' - should be 'divSchemes' in newer versions"
                )

        # 检查网格格式
        constant_dir = case_path / "constant" / "polyMesh"
        if constant_dir.exists():
            points_file = constant_dir / "points"
            if points_file.exists():
                content = points_file.read_text(100)  # 读取前 100 字节
                if "binary" in content and target_version.is_org():
                    issues.append(
                        "Binary mesh format may have compatibility issues"
                    )

        return len(issues) == 0, issues


# 全局实例
_version_manager: Optional[OpenFOAMVersionManager] = None


def get_version_manager() -> OpenFOAMVersionManager:
    """获取全局版本管理器"""
    global _version_manager
    if _version_manager is None:
        _version_manager = OpenFOAMVersionManager()
    return _version_manager


def detect_openfoam_versions() -> Dict[str, Dict]:
    """
    检测系统中所有 OpenFOAM 版本

    Returns:
        版本信息字典
    """
    manager = get_version_manager()
    installations = manager.detect_installations()

    return {
        version.value: install.to_dict()
        for version, install in installations.items()
    }


def get_available_solvers(version: Optional[str] = None) -> List[str]:
    """
    获取可用的求解器列表

    Args:
        version: OpenFOAM 版本（None 表示所有求解器）

    Returns:
        求解器名称列表
    """
    manager = get_version_manager()

    if version:
        openfoam_version = OpenFOAMVersion.from_string(version)
        if openfoam_version:
            return list(
                solver.name
                for solver in manager.get_compatible_solvers(openfoam_version)
            )

    return list(manager.SOLVER_DATABASE.keys())
