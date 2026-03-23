"""Turbulence Patcher - Fixes turbulence model consistency issues"""

from __future__ import annotations

import logging
import re
import uuid
from pathlib import Path
from typing import List, Dict, Any

from .base import BasePatcher, PatcherRegistry
from ..schemas import PatchRecord, PatchType, ErrorType


logger = logging.getLogger(__name__)


@PatcherRegistry.register
class TurbulencePatcher(BasePatcher):
    """
    Patcher for turbulence model consistency issues.

    Handles:
    - k/epsilon/nut consistency for kEpsilon model
    - Missing turbulence field files
    - Inconsistent boundary conditions for turbulence fields
    """

    patch_type = PatchType.TURBULENCE_PATCH
    description = "Fix turbulence model consistency issues"
    applicable_error_types = [
        ErrorType.SOLVER_SETUP_ISSUE.value,
    ]

    # kEpsilon required fields and their settings
    KEPSILON_FIELDS = {
        "k": {
            "dimensions": "[0 2 -2 0 0 0 0]",
            "internal_field": "uniform 0.1",
            "default_bc_inlet": "fixedValue",
            "default_bc_inlet_value": "uniform 0.1",
            "default_bc_wall": "kqRWallFunction",
        },
        "epsilon": {
            "dimensions": "[0 2 -3 0 0 0 0]",
            "internal_field": "uniform 0.01",
            "default_bc_inlet": "fixedValue",
            "default_bc_inlet_value": "uniform 0.01",
            "default_bc_wall": "epsilonWallFunction",
        },
        "nut": {
            "dimensions": "[0 2 -1 0 0 0 0]",
            "internal_field": "uniform 0",
            "default_bc_inlet": "calculated",
            "default_bc_inlet_value": "uniform 0",
            "default_bc_wall": "nutkWallFunction",
        },
    }

    def can_apply(
        self,
        case_dir: Path,
        review_report: Any,
        evidence: List[str],
    ) -> bool:
        """Check if this patcher can help"""
        # Check for turbulence-related errors
        turbulence_keywords = ["k", "epsilon", "nut", "turbulence", "RAS"]
        for line in evidence:
            if any(kw in line.lower() for kw in turbulence_keywords):
                return True

        # Check if kEpsilon is used but files are missing
        zero_dir = case_dir / "0"
        if zero_dir.exists():
            has_k = (zero_dir / "k").exists()
            has_epsilon = (zero_dir / "epsilon").exists()
            has_nut = (zero_dir / "nut").exists()

            # If some turbulence files are missing, we can help
            if not (has_k and has_epsilon and has_nut):
                return True

        return False

    def apply(
        self,
        case_dir: Path,
        review_report: Any,
        evidence: List[str],
        session_id: str,
    ) -> PatchRecord:
        """Apply turbulence patches"""
        patch_id = f"patch_{uuid.uuid4().hex[:8]}"
        changes = []
        target_files = []
        backup_files = []

        # Get turbulence model from case or default to kEpsilon
        turb_model = self._detect_turbulence_model(case_dir)

        if turb_model == "kEpsilon":
            zero_dir = case_dir / "0"
            zero_dir.mkdir(exist_ok=True)

            for field_name, field_config in self.KEPSILON_FIELDS.items():
                field_path = zero_dir / field_name

                if not field_path.exists():
                    # Create missing field file
                    self._create_turbulence_field(
                        field_path=field_path,
                        field_name=field_name,
                        field_config=field_config,
                        case_dir=case_dir,
                    )
                    changes.append({
                        "type": "create_file",
                        "file": str(field_path),
                        "field": field_name,
                    })
                    target_files.append(str(field_path))
                else:
                    # P1-2 FIX: Create backup before modifying existing file
                    try:
                        backup_path = self.create_backup(field_path, session_id)
                        if backup_path:
                            backup_files.append((backup_path, field_path))
                    except Exception as e:
                        logger.warning(f"Failed to create backup for {field_path}: {e}")

                    # Fix existing field file
                    file_changes = self._fix_turbulence_field(
                        field_path=field_path,
                        field_name=field_name,
                        field_config=field_config,
                    )
                    if file_changes:
                        changes.extend(file_changes)
                        target_files.append(str(field_path))

        # Record backup files in notes
        notes = []
        if backup_files:
            notes.append(f"Created {len(backup_files)} backup file(s)")
            for backup_path, _ in backup_files:
                notes.append(f"Backup: {backup_path.name}")

        return PatchRecord(
            patch_id=patch_id,
            case_id=review_report.case_id,
            session_id=session_id,
            patch_type=self.patch_type,
            target_files=target_files,
            description=f"Fixed turbulence model consistency for {turb_model}",
            changes=changes,
            success=len(changes) > 0,
            notes=notes,
        )

    def _detect_turbulence_model(self, case_dir: Path) -> str:
        """Detect turbulence model from case files"""
        turb_props = case_dir / "constant" / "turbulenceProperties"
        if turb_props.exists():
            content = turb_props.read_text(encoding="utf-8")
            if "kEpsilon" in content:
                return "kEpsilon"
            elif "kOmega" in content or "kOmegaSST" in content:
                return "kOmegaSST"
        return "kEpsilon"  # Default

    def _create_turbulence_field(
        self,
        field_path: Path,
        field_name: str,
        field_config: Dict[str, Any],
        case_dir: Path,
    ) -> None:
        """Create a turbulence field file"""
        # Get boundary patches from existing U file
        patches = self._get_boundary_patches(case_dir)

        # Build boundary field section
        bf_lines = ["boundaryField", "{"]
        for patch in patches:
            patch_name = patch["name"]
            patch_type = patch.get("type", "wall").lower()

            # Determine BC based on patch type
            if patch_type in ["inlet", "inlet"]:
                bc_type = field_config["default_bc_inlet"]
                bc_value = field_config["default_bc_inlet_value"]
            elif patch_type in ["outlet", "outlet"]:
                bc_type = "zeroGradient"
                bc_value = None
            elif patch_type in ["wall", "walls"]:
                bc_type = field_config["default_bc_wall"]
                bc_value = "uniform 0"
            else:
                bc_type = "zeroGradient"
                bc_value = None

            bf_lines.append(f"    {patch_name}")
            bf_lines.append("    {")
            bf_lines.append(f"        type {bc_type};")
            if bc_value:
                bf_lines.append(f"        value {bc_value};")
            bf_lines.append("    }")

        bf_lines.append("}")
        bf_content = "\n".join(bf_lines)

        # Build complete file
        content = f"""/*--------------------------------*- C++ -*----------------------------------*\\
| =========                 |                                                 |
| \\\\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
|  \\\\    /   O peration     | Version:  v2112                                 |
|   \\\\  /    A nd           | Web:      www.openfoam.com                      |
|    \\\\/     M anipulation  |                                                 |
\\*---------------------------------------------------------------------------*/
FoamFile
{{
    version     2.0;
    format      ascii;
    class       volScalarField;
    location    "0";
    object      {field_name};
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

dimensions {field_config['dimensions']};

internalField {field_config['internal_field']};

{bf_content}

// ************************************************************************* //
"""
        field_path.write_text(content, encoding="utf-8")

    def _fix_turbulence_field(
        self,
        field_path: Path,
        field_name: str,
        field_config: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Fix existing turbulence field file"""
        changes = []
        content = field_path.read_text(encoding="utf-8")
        original = content

        # Fix dimensions if wrong
        dim_pattern = r"dimensions\s+\[.*?\];"
        expected_dim = field_config["dimensions"]
        if not re.search(rf"dimensions\s+{re.escape(expected_dim)};", content):
            content = re.sub(dim_pattern, f"dimensions {expected_dim};", content)
            changes.append({
                "type": "fix_dimensions",
                "file": str(field_path),
                "field": field_name,
            })

        # Write back if changed
        if content != original:
            field_path.write_text(content, encoding="utf-8")

        return changes

    def _get_boundary_patches(self, case_dir: Path) -> List[Dict[str, str]]:
        """Get boundary patch names from U file or boundary file"""
        patches = []

        # Try U file first
        u_file = case_dir / "0" / "U"
        if u_file.exists():
            content = u_file.read_text(encoding="utf-8")
            # Extract patch names from boundaryField
            patch_matches = re.findall(r"^\s+(\w+)\s*\n\s*\{", content, re.MULTILINE)
            for name in patch_matches:
                if name not in ["boundaryField", "FoamFile"]:
                    patches.append({"name": name, "type": "wall"})

        return patches
