"""OpenFOAM Version Detection - Detect and validate OpenFOAM installations.

P2-M3A: Provides version-aware execution for 1912 → 2406 compatibility.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional, List, Dict, Any


class OpenFOAMVersion(str, Enum):
    """Known OpenFOAM versions."""
    V1912 = "1912"
    V2006 = "2006"
    V2106 = "2106"
    V2206 = "2206"
    V2306 = "2306"
    V2406 = "2406"
    V9 = "9"  # Legacy OpenFOAM 9 (similar to 1912)
    DEV = "dev"
    UNKNOWN = "unknown"


# Version to bashrc path mapping
# Each version may have multiple possible installation paths
VERSION_BASHRC_PATHS: Dict[str, List[str]] = {
    "9": [
        "/opt/openfoam9/etc/bashrc",
        "/usr/lib/openfoam/openfoam9/etc/bashrc",
        "$HOME/OpenFOAM/OpenFOAM-9/etc/bashrc",
        "/usr/share/openfoam/etc/bashrc",  # Common default
    ],
    "1912": [
        "/opt/openfoam/openfoam1912/etc/bashrc",
        "/usr/lib/openfoam/openfoam1912/etc/bashrc",
        "$HOME/OpenFOAM/OpenFOAM-v1912/etc/bashrc",
    ],
    "2006": [
        "/opt/openfoam/openfoam2006/etc/bashrc",
        "/usr/lib/openfoam/openfoam2006/etc/bashrc",
        "$HOME/OpenFOAM/OpenFOAM-v2006/etc/bashrc",
    ],
    "2106": [
        "/opt/openfoam/openfoam2106/etc/bashrc",
        "/usr/lib/openfoam/openfoam2106/etc/bashrc",
        "$HOME/OpenFOAM/OpenFOAM-v2106/etc/bashrc",
    ],
    "2206": [
        "/opt/openfoam/openfoam2206/etc/bashrc",
        "/usr/lib/openfoam/openfoam2206/etc/bashrc",
        "$HOME/OpenFOAM/OpenFOAM-v2206/etc/bashrc",
    ],
    "2306": [
        "/opt/openfoam/openfoam2306/etc/bashrc",
        "/usr/lib/openfoam/openfoam2306/etc/bashrc",
        "$HOME/OpenFOAM/OpenFOAM-v2306/etc/bashrc",
    ],
    "2406": [
        "/opt/openfoam/openfoam2406/etc/bashrc",
        "/usr/lib/openfoam/openfoam2406/etc/bashrc",
        "$HOME/OpenFOAM/OpenFOAM-v2406/etc/bashrc",
        "/usr/lib/openfoam/openfoam2406/etc/bashrc",  # Ubuntu package
    ],
}


@dataclass
class VersionInfo:
    """Information about a detected OpenFOAM version."""
    version: str
    bashrc_path: Optional[Path] = None
    foam_inst_dir: Optional[Path] = None
    wm_project_version: Optional[str] = None
    detected_at: datetime = field(default_factory=datetime.utcnow)
    is_esi: bool = False  # ESI version vs Foundation version

    def is_available(self) -> bool:
        """Check if this version is available."""
        return self.bashrc_path is not None and self.bashrc_path.exists()

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "version": self.version,
            "bashrc_path": str(self.bashrc_path) if self.bashrc_path else None,
            "foam_inst_dir": str(self.foam_inst_dir) if self.foam_inst_dir else None,
            "wm_project_version": self.wm_project_version,
            "detected_at": self.detected_at.isoformat(),
            "is_esi": self.is_esi,
            "is_available": self.is_available(),
        }


class VersionDetector:
    """Detects available OpenFOAM versions on the system."""

    def __init__(self):
        self._cached_version: Optional[VersionInfo] = None
        self._cached_all_versions: Optional[List[VersionInfo]] = None

    def detect_current_version(self) -> Optional[VersionInfo]:
        """
        Detect the currently active OpenFOAM version.

        Checks in order:
        1. WM_PROJECT_VERSION environment variable
        2. Available bashrc paths
        3. Command availability

        Returns:
            VersionInfo if detected, None otherwise
        """
        if self._cached_version is not None:
            return self._cached_version

        # Check environment variable first
        env_version = os.environ.get("WM_PROJECT_VERSION")
        if env_version:
            normalized = self._normalize_version(env_version)
            bashrc_path = self._find_bashrc_for_version(normalized)
            if bashrc_path:
                self._cached_version = VersionInfo(
                    version=normalized,
                    bashrc_path=bashrc_path,
                    foam_inst_dir=bashrc_path.parent.parent if bashrc_path else None,
                    wm_project_version=env_version,
                    is_esi=self._is_esi_version(normalized),
                )
                return self._cached_version

        # Try to find any available version
        for version in VERSION_BASHRC_PATHS.keys():
            bashrc_path = self._find_bashrc_for_version(version)
            if bashrc_path:
                self._cached_version = VersionInfo(
                    version=version,
                    bashrc_path=bashrc_path,
                    foam_inst_dir=bashrc_path.parent.parent if bashrc_path else None,
                    is_esi=self._is_esi_version(version),
                )
                return self._cached_version

        return None

    def get_available_versions(self) -> List[VersionInfo]:
        """Get all available OpenFOAM versions on this system."""
        if self._cached_all_versions is not None:
            return self._cached_all_versions

        versions = []
        for version in VERSION_BASHRC_PATHS.keys():
            bashrc_path = self._find_bashrc_for_version(version)
            if bashrc_path:
                versions.append(VersionInfo(
                    version=version,
                    bashrc_path=bashrc_path,
                    foam_inst_dir=bashrc_path.parent.parent if bashrc_path else None,
                    is_esi=self._is_esi_version(version),
                ))

        self._cached_all_versions = versions
        return versions

    def is_version_available(self, version: str) -> bool:
        """Check if a specific version is available."""
        normalized = self._normalize_version(version)
        return self._find_bashrc_for_version(normalized) is not None

    def get_bashrc_path(self, version: str) -> Optional[Path]:
        """Get the bashrc path for a specific version."""
        normalized = self._normalize_version(version)
        return self._find_bashrc_for_version(normalized)

    def get_version_info(self, version: str) -> Optional[VersionInfo]:
        """Get detailed info for a specific version."""
        normalized = self._normalize_version(version)
        bashrc_path = self._find_bashrc_for_version(normalized)
        if bashrc_path:
            return VersionInfo(
                version=normalized,
                bashrc_path=bashrc_path,
                foam_inst_dir=bashrc_path.parent.parent if bashrc_path else None,
                is_esi=self._is_esi_version(normalized),
            )
        return None

    def is_command_available(self, command: str) -> bool:
        """Check if an OpenFOAM command is available."""
        try:
            result = subprocess.run(
                ["which", command],
                capture_output=True,
                timeout=5,
            )
            return result.returncode == 0
        except Exception:
            return False

    def _find_bashrc_for_version(self, version: str) -> Optional[Path]:
        """Find the bashrc path for a specific version."""
        paths = VERSION_BASHRC_PATHS.get(version, [])
        for path_str in paths:
            path = Path(path_str).expanduser()
            if path.exists():
                return path
        return None

    def _normalize_version(self, version: str) -> str:
        """Normalize version string to standard format."""
        version = version.lower().strip()
        # Remove common prefixes/suffixes
        version = version.replace("v", "").replace("openfoam-", "").replace("openfoam", "")
        version = version.replace("-", "").strip()

        # Handle special cases
        if version in ("9", "v9", "openfoam9"):
            return "9"
        if version in ("dev", "develop", "master"):
            return "dev"

        # Extract version number
        match = re.search(r"(\d{4})", version)
        if match:
            return match.group(1)

        return version

    def _is_esi_version(self, version: str) -> bool:
        """Check if this is an ESI version (vs Foundation)."""
        # ESI versions: 1912, 2006, 2106, 2206, 2306, 2406
        # Foundation versions: 9, 10, dev
        return version not in ("9", "10", "dev", "unknown")

    def clear_cache(self):
        """Clear cached version information."""
        self._cached_version = None
        self._cached_all_versions = None


# Module-level convenience functions
_detector: Optional[VersionDetector] = None


def get_detector() -> VersionDetector:
    """Get the singleton version detector."""
    global _detector
    if _detector is None:
        _detector = VersionDetector()
    return _detector


def detect_openfoam_version() -> Optional[str]:
    """Detect the current OpenFOAM version."""
    info = get_detector().detect_current_version()
    return info.version if info else None


def get_bashrc_path(version: str) -> Optional[Path]:
    """Get the bashrc path for a specific version."""
    return get_detector().get_bashrc_path(version)


def is_version_available(version: str) -> bool:
    """Check if a specific version is available."""
    return get_detector().is_version_available(version)


def get_available_versions() -> List[str]:
    """Get list of available version strings."""
    return [v.version for v in get_detector().get_available_versions()]


def is_command_available(command: str) -> bool:
    """Check if an OpenFOAM command is available."""
    return get_detector().is_command_available(command)
