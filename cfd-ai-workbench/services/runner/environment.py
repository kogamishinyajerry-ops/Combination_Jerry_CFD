"""Environment Wrapper - Abstracts OpenFOAM execution environment"""

from __future__ import annotations

import os
import subprocess
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List, TYPE_CHECKING

from .config import OpenFOAMEnvironment
from adapters.openfoam.version_detector import (
    VersionDetector,
    VersionInfo,
    detect_openfoam_version,
    get_bashrc_path,
)


class ExecutionResult:
    """Result of a command execution"""

    def __init__(
        self,
        command: str,
        exit_code: int,
        stdout: str,
        stderr: str,
        started_at: datetime,
        finished_at: datetime,
        working_dir: str,
        timed_out: bool = False,
        interrupted: bool = False,
    ):
        self.command = command
        self.exit_code = exit_code
        self.stdout = stdout
        self.stderr = stderr
        self.started_at = started_at
        self.finished_at = finished_at
        self.duration_seconds = (finished_at - started_at).total_seconds()
        self.working_dir = working_dir
        self.timed_out = timed_out
        self.interrupted = interrupted
        self.notes: List[str] = []

    @property
    def success(self) -> bool:
        return self.exit_code == 0 and not self.timed_out and not self.interrupted


class EnvironmentWrapper(ABC):
    """Abstract base class for OpenFOAM execution environments"""

    @abstractmethod
    def execute(
        self,
        command: str,
        working_dir: Path,
        timeout_seconds: int = 3600,
        env_vars: Optional[Dict[str, str]] = None,
    ) -> ExecutionResult:
        pass

    @abstractmethod
    def is_available(self) -> bool:
        pass


class WSLWrapper(EnvironmentWrapper):
    """Windows Subsystem for Linux environment wrapper"""

    def __init__(self, config: OpenFOAMEnvironment):
        self.config = config
        self._wsl_available: Optional[bool] = None
        self._detected_version: Optional[VersionInfo] = None

    def _resolve_bashrc_path(self) -> str:
        """Resolve bashrc path using version detection (P2-M3A)"""
        # Check config override first
        if self.config.bashrc_path:
            return self.config.bashrc_path

        # Use version detector
        if self._detected_version is None:
            self._detected_version = detect_openfoam_version()

        if self._detected_version:
            version_path = get_bashrc_path(self._detected_version.version)
            if version_path:
                return str(version_path)

        # Fallback to hardcoded paths (legacy)
        version = self.config.openfoam_version or "2406"
        paths = {
            "2406": "/opt/openfoam/openfoam2406/etc/bashrc",
            "2306": "/opt/openfoam/openfoam2306/etc/bashrc",
            "2206": "/opt/openfoam/openfoam2206/etc/bashrc",
            "2106": "/opt/openfoam/openfoam2106/etc/bashrc",
            "2006": "/opt/openfoam/openfoam2006/etc/bashrc",
            "1912": "/opt/openfoam/openfoam1912/etc/bashrc",
        }
        return paths.get(version, paths.get("2406", "/opt/openfoam/openfoam2406/etc/bashrc"))

    def execute(
        self,
        command: str,
        working_dir: Path,
        timeout_seconds: int = 3600,
        env_vars: Optional[Dict[str, str]] = None,
    ) -> ExecutionResult:
        started_at = datetime.utcnow()

        # P2-M3A: Use version detection for bashrc path
        bashrc = self._resolve_bashrc_path()

        bash_cmd = f". {bashrc} 2>/dev/null && {command}"
        wsl_working_dir = self._windows_to_wsl_path(working_dir)
        wsl_cmd = [
            "wsl", "-d", self.config.wsl_distribution,
            "-e", "bash", "-c",
            f'cd "{wsl_working_dir}" && {bash_cmd}'
        ]

        timed_out = False
        interrupted = False
        exit_code = -1
        stdout = ""
        stderr = ""

        try:
            result = subprocess.run(wsl_cmd, capture_output=True, text=True, timeout=timeout_seconds)
            exit_code = result.returncode
            stdout = result.stdout
            stderr = result.stderr
        except subprocess.TimeoutExpired:
            timed_out = True
            stderr = f"Command timed out after {timeout_seconds} seconds"
        except KeyboardInterrupt:
            interrupted = True
            exit_code = -2
            stderr = "Command interrupted by user"
        except Exception as e:
            exit_code = -3
            stderr = f"Execution error: {str(e)}"

        finished_at = datetime.utcnow()
        return ExecutionResult(command, exit_code, stdout, stderr, started_at, finished_at, str(working_dir), timed_out, interrupted)

    def _windows_to_wsl_path(self, path: Path) -> str:
        path_str = str(path)
        if len(path_str) >= 2 and path_str[1] == ":":
            drive = path_str[0].lower()
            rest = path_str[2:].replace("\\", "/")
            return f"/mnt/{drive}{rest}"
        return path_str.replace("\\", "/")

    def is_available(self) -> bool:
        if self._wsl_available is None:
            try:
                result = subprocess.run(["wsl", "-l", "-v"], capture_output=True, text=True, timeout=10)
                self._wsl_available = result.returncode == 0
            except Exception:
                self._wsl_available = False
        return self._wsl_available


class LinuxWrapper(EnvironmentWrapper):
    """Native Linux environment wrapper"""

    def __init__(self, config: OpenFOAMEnvironment):
        self.config = config
        self._detected_version: Optional[VersionInfo] = None

    def _resolve_bashrc_path(self) -> str:
        """Resolve bashrc path using version detection (P2-M3A)"""
        # Check config override first
        if self.config.bashrc_path:
            return self.config.bashrc_path

        # Use version detector
        if self._detected_version is None:
            self._detected_version = detect_openfoam_version()

        if self._detected_version:
            version_path = get_bashrc_path(self._detected_version.version)
            if version_path:
                return str(version_path)

        # Fallback to hardcoded paths (legacy)
        version = self.config.openfoam_version or "2406"
        paths = {
            "2406": "/opt/openfoam/openfoam2406/etc/bashrc",
            "2306": "/opt/openfoam/openfoam2306/etc/bashrc",
            "2206": "/opt/openfoam/openfoam2206/etc/bashrc",
            "2106": "/opt/openfoam/openfoam2106/etc/bashrc",
            "2006": "/opt/openfoam/openfoam2006/etc/bashrc",
            "1912": "/opt/openfoam/openfoam1912/etc/bashrc",
        }
        return paths.get(version, "/opt/openfoam/openfoam2406/etc/bashrc")

    def execute(
        self,
        command: str,
        working_dir: Path,
        timeout_seconds: int = 3600,
        env_vars: Optional[Dict[str, str]] = None,
    ) -> ExecutionResult:
        started_at = datetime.utcnow()

        # P2-M3A: Use version detection for bashrc path
        bashrc = self._resolve_bashrc_path()

        bash_cmd = f". {bashrc} 2>/dev/null && {command}"
        env = os.environ.copy()
        if env_vars:
            env.update(env_vars)

        timed_out = False
        interrupted = False
        exit_code = -1
        stdout = ""
        stderr = ""

        try:
            result = subprocess.run(["bash", "-c", bash_cmd], capture_output=True, text=True, timeout=timeout_seconds, cwd=str(working_dir), env=env)
            exit_code = result.returncode
            stdout = result.stdout
            stderr = result.stderr
        except subprocess.TimeoutExpired:
            timed_out = True
            stderr = f"Command timed out after {timeout_seconds} seconds"
        except KeyboardInterrupt:
            interrupted = True
            exit_code = -2
            stderr = "Command interrupted by user"
        except Exception as e:
            exit_code = -3
            stderr = f"Execution error: {str(e)}"

        finished_at = datetime.utcnow()
        return ExecutionResult(command, exit_code, stdout, stderr, started_at, finished_at, str(working_dir), timed_out, interrupted)

    def is_available(self) -> bool:
        # P2-M3A: Use version detection
        if self._detected_version is None:
            self._detected_version = detect_openfoam_version()
        return self._detected_version is not None


def create_environment_wrapper(config: OpenFOAMEnvironment) -> EnvironmentWrapper:
    if config.installation_type == "wsl":
        return WSLWrapper(config)
    elif config.installation_type == "linux":
        return LinuxWrapper(config)
    else:
        raise ValueError(f"Unknown installation type: {config.installation_type}")