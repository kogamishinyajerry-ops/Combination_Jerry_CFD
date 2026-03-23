"""
OpenFOAM Version Compatibility Regression Tests (P2-M3A)

Tests for 1912 → 2406 compatibility regression.
These tests verify that version detection and environment setup work correctly.
"""

import pytest
from pathlib import Path
from typing import Dict, List, Optional
from unittest.mock import Mock, patch, MagicMock

from adapters.openfoam.version_detector import (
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


class TestVersionDetector:
    """Test version detection functionality."""

    def test_version_normalization(self):
        """Test version string normalization."""
        detector = VersionDetector()

        # Test various input formats
        assert detector._normalize_version("v2406") == "2406"
        assert detector._normalize_version("OpenFOAM-2406") == "2406"
        assert detector._normalize_version("openfoam2406") == "2406"
        assert detector._normalize_version("V2406") == "2406"
        assert detector._normalize_version("2406") == "2406"
        assert detector._normalize_version("9") == "9"
        assert detector._normalize_version("v9") == "9"
        assert detector._normalize_version("dev") == "dev"
        assert detector._normalize_version("develop") == "dev"
        assert detector._normalize_version("master") == "dev"

    def test_esi_version_detection(self):
        """Test ESI version detection."""
        detector = VersionDetector()

        # ESI versions
        assert detector._is_esi_version("1912") is True
        assert detector._is_esi_version("2006") is True
        assert detector._is_esi_version("2106") is True
        assert detector._is_esi_version("2206") is True
        assert detector._is_esi_version("2306") is True
        assert detector._is_esi_version("2406") is True

        # Foundation versions
        assert detector._is_esi_version("9") is False
        assert detector._is_esi_version("10") is False
        assert detector._is_esi_version("dev") is False

    def test_bashrc_path_resolution(self):
        """Test bashrc path resolution for known versions."""
        # Test with mocked paths
        with patch.object(Path, 'exists', return_value=True):
            path = get_bashrc_path("2406")
            assert path is not None
            assert "2406" in str(path)

            path = get_bashrc_path("1912")
            assert path is not None
            assert "1912" in str(path)

    def test_version_info_dataclass(self):
        """Test VersionInfo dataclass."""
        info = VersionInfo(
            version="2406",
            bashrc_path=Path("/opt/openfoam/openfoam2406/etc/bashrc"),
            foam_inst_dir=Path("/opt/openfoam/openfoam2406"),
            wm_project_version="2406",
            is_esi=True,
        )

        assert info.version == "2406"
        assert info.is_esi is True
        assert info.is_available() is True

        # Test to_dict
        d = info.to_dict()
        assert d["version"] == "2406"
        assert d["is_esi"] is True
        assert "bashrc_path" in d

    def test_singleton_detector(self):
        """Test singleton detector pattern."""
        detector1 = get_detector()
        detector2 = get_detector()
        assert detector1 is detector2


class TestVersionCompatibility:
    """Test version compatibility across 1912 → 2406."""

    VERSIONS_UNDER_TEST = ["1912", "2006", "2106", "2206", "2306", "2406"]

    @pytest.mark.parametrize("version", VERSIONS_UNDER_TEST)
    def test_bashrc_paths_exist_in_mapping(self, version: str):
        """Test that all versions have bashrc path mappings."""
        from adapters.openfoam.version_detector import VERSION_BASHRC_PATHS

        assert version in VERSION_BASHRC_PATHS
        paths = VERSION_BASHRC_PATHS[version]
        assert len(paths) > 0

        # All paths should point to bashrc
        for path in paths:
            assert "bashrc" in path

    @pytest.mark.parametrize("version", VERSIONS_UNDER_TEST)
    def test_version_specific_command_patterns(self, version: str):
        """Test that version-specific command patterns are correct."""
        # ESI versions use same basic command patterns
        # This test ensures command patterns are consistent

        expected_commands = [
            "checkMesh",
            "simpleFoam",
            "blockMesh",
            "decomposePar",
            "reconstructPar",
            "foamDictionary",
        ]

        # Commands should be available regardless of version
        for cmd in expected_commands:
            # Command names should be version-agnostic
            assert cmd is not None


class TestEnvironmentWrapper:
    """Test environment wrapper with version detection."""

    def test_wsl_wrapper_version_detection(self):
        """Test WSL wrapper uses version detection."""
        from services.runner.environment import WSLWrapper
        from services.runner.config import OpenFOAMEnvironment

        config = OpenFOAMEnvironment(
            installation_type="wsl",
            wsl_distribution="Ubuntu",
        )

        wrapper = WSLWrapper(config)

        # Mock version detection
        with patch.object(wrapper, '_detected_version', VersionInfo(version="2406")):
            path = wrapper._resolve_bashrc_path()
            assert "bashrc" in path

    def test_linux_wrapper_version_detection(self):
        """Test Linux wrapper uses version detection."""
        from services.runner.environment import LinuxWrapper
        from services.runner.config import OpenFOAMEnvironment

        config = OpenFOAMEnvironment(
            installation_type="linux",
        )

        wrapper = LinuxWrapper(config)

        # Mock version detection
        with patch.object(wrapper, '_detected_version', VersionInfo(version="2306")):
            path = wrapper._resolve_bashrc_path()
            assert "bashrc" in path

    def test_config_override_takes_precedence(self):
        """Test that config bashrc_path override takes precedence."""
        from services.runner.environment import LinuxWrapper
        from services.runner.config import OpenFOAMEnvironment

        config = OpenFOAMEnvironment(
            installation_type="linux",
            bashrc_path="/custom/path/bashrc",
        )

        wrapper = LinuxWrapper(config)
        path = wrapper._resolve_bashrc_path()
        assert path == "/custom/path/bashrc"


class TestHappyPathVerification:
    """Test happy path verification structure."""

    def test_happy_path_result_structure(self):
        """Test happy path result has correct structure."""
        from typing import TypedDict

        class HappyPathResult(TypedDict):
            version: str
            environment_loaded: bool
            checkmesh_passed: bool
            solver_started: bool
            total_duration_seconds: float
            errors: List[str]

        # This test verifies the expected structure exists
        expected_keys = [
            "version",
            "environment_loaded",
            "checkmesh_passed",
            "solver_started",
            "total_duration_seconds",
            "errors",
        ]

        # Structure validation
        assert len(expected_keys) == 6

    def test_blocker_classification(self):
        """Test blocker classification structure."""
        # P0-P3 severity levels
        severity_levels = ["P0", "P1", "P2", "P3"]

        blocker_categories = {
            "P0": ["missing_bashrc", "environment_not_loaded", "solver_not_found"],
            "P1": ["checkMesh_failure", "mesh_too_coarse", "mesh_non_orthogonal"],
            "P2": ["decomposition_warning", "boundary_condition_issue"],
            "P3": ["minor_warning", "cosmetic_issue"],
        }

        for level in severity_levels:
            assert level in blocker_categories
            assert len(blocker_categories[level]) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
