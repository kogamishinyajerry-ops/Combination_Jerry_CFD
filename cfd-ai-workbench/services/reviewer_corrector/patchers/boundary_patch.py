"""Boundary Patcher - Fixes boundary condition issues"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any

from .base import BasePatcher, PatcherRegistry
from ..schemas import PatchRecord, PatchType, ErrorType


logger = logging.getLogger(__name__)


@PatcherRegistry.register
class BoundaryPatcher(BasePatcher):
    """
    Patcher for boundary condition issues.

    Handles:
    - Missing patch entries in boundaryField
    - Unknown patch type -> default fallback
    - Incomplete boundary definitions
    """

    patch_type = PatchType.BOUNDARY_PATCH
    description = "Fix boundary condition issues"
    applicable_error_types = [
        ErrorType.BOUNDARY_CONDITION_ISSUE.value,
    ]

    # Default boundary conditions by field type
    DEFAULT_BCS = {
        "U": "zeroGradient",
        "p": "zeroGradient",
        "k": "kqRWallFunction",
        "epsilon": "epsilonWallFunction",
        "nut": "nutkWallFunction",
    }

    # Default values by field type
    DEFAULT_VALUES = {
        "U": "uniform (0 0 0)",
        "p": "uniform 0",
        "k": "uniform 0.1",
        "epsilon": "uniform 0.01",
        "nut": "uniform 0",
    }

    def can_apply(
        self,
        case_dir: Path,
        review_report: Any,
        evidence: List[str],
    ) -> bool:
        """Check if this patcher can help"""
        # Check for boundary-related errors
        if review_report.primary_error_type != ErrorType.BOUNDARY_CONDITION_ISSUE:
            if ErrorType.BOUNDARY_CONDITION_ISSUE not in review_report.secondary_error_types:
                return False

        # Check evidence for patchable issues
        for line in evidence:
            if any(p in line.lower() for p in ["unknown patch", "cannot find patch", "missing patch"]):
                return True

        return False

    def apply(
        self,
        case_dir: Path,
        review_report: Any,
        evidence: List[str],
        session_id: str,
    ) -> PatchRecord:
        """Apply boundary patches"""
        patch_id = f"patch_{uuid.uuid4().hex[:8]}"
        changes = []
        backup_files = []

        # Extract missing patches from evidence
        missing_patches = self._extract_missing_patches(evidence)

        # Get all field files in 0/ directory
        zero_dir = case_dir / "0"
        if not zero_dir.exists():
            return PatchRecord(
                patch_id=patch_id,
                case_id=review_report.case_id,
                session_id=session_id,
                patch_type=self.patch_type,
                success=False,
                notes=["0/ directory not found"],
            )

        # Patch each field file
        for field_file in zero_dir.iterdir():
            if field_file.is_file() and not field_file.name.startswith("."):
                field_name = field_file.name

                # P1-2 FIX: Create backup before modification
                try:
                    backup_path = self.create_backup(field_file, session_id)
                    if backup_path:
                        backup_files.append((backup_path, field_file))
                        logger.info(f"Created backup: {backup_path}")
                except Exception as e:
                    logger.warning(f"Failed to create backup for {field_file}: {e}")
                    # Continue without backup - user can still manually restore

                content = field_file.read_text(encoding="utf-8")

                # Add missing patches
                patched_content, patch_changes = self._add_missing_patches(
                    content=content,
                    field_name=field_name,
                    missing_patches=missing_patches,
                )

                if patch_changes:
                    field_file.write_text(patched_content, encoding="utf-8")
                    changes.extend(patch_changes)

        # Record backup files in the patch record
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
            target_files=[str(zero_dir / f) for f in self.DEFAULT_BCS.keys() if (zero_dir / f).exists()],
            description=f"Added missing boundary patches: {missing_patches}",
            changes=changes,
            success=len(changes) > 0,
            notes=notes,
        )

    def _extract_missing_patches(self, evidence: List[str]) -> List[str]:
        """Extract missing patch names from evidence"""
        patches = []
        for line in evidence:
            # Pattern: "unknown patch 'patchName'"
            match = re.search(r"unknown patch ['\"]?(\w+)['\"]?", line, re.IGNORECASE)
            if match:
                patches.append(match.group(1))
            # Pattern: "Cannot find patchEntry for patchName"
            match = re.search(r"patchEntry for ['\"]?(\w+)['\"]?", line, re.IGNORECASE)
            if match:
                patches.append(match.group(1))
        return list(set(patches))

    def _add_missing_patches(
        self,
        content: str,
        field_name: str,
        missing_patches: List[str],
    ) -> tuple[str, List[Dict[str, Any]]]:
        """Add missing patch entries to boundaryField"""
        changes = []

        # Check if boundaryField exists
        if "boundaryField" not in content:
            return content, changes

        # Find boundaryField section
        bf_match = re.search(r"boundaryField\s*\{(.*?)\n\}", content, re.DOTALL)
        if not bf_match:
            return content, changes

        bf_content = bf_match.group(1)

        # Get default BC for this field
        default_bc = self.DEFAULT_BCS.get(field_name, "zeroGradient")
        default_value = self.DEFAULT_VALUES.get(field_name, "uniform 0")

        # Add missing patches
        for patch_name in missing_patches:
            # Check if patch already exists
            if re.search(rf"\b{patch_name}\s*\{{", bf_content):
                continue

            # Create patch entry
            patch_entry = f"""
    {patch_name}
    {{
        type {default_bc};
        value {default_value};
    }}"""

            # Insert before closing brace
            insert_pos = bf_match.end(1)
            content = content[:insert_pos] + patch_entry + content[insert_pos:]

            changes.append({
                "type": "add_boundary",
                "patch_name": patch_name,
                "field": field_name,
                "bc_type": default_bc,
            })

        return content, changes
