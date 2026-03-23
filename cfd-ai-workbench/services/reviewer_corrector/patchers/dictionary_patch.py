"""Dictionary Patcher - Fixes dictionary syntax issues"""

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
class DictionaryPatcher(BasePatcher):
    """
    Patcher for dictionary syntax issues.

    Handles:
    - None values -> valid defaults
    - Missing mandatory entries
    - Invalid token replacements
    """

    patch_type = PatchType.DICTIONARY_PATCH
    description = "Fix dictionary syntax issues"
    applicable_error_types = [
        ErrorType.DICTIONARY_SYNTAX_ISSUE.value,
        ErrorType.SOLVER_SETUP_ISSUE.value,
    ]

    # Default values for common missing parameters
    DEFAULT_VALUES = {
        "deltaT": "1",
        "writeInterval": "100",
        "startTime": "0",
        "endTime": "1000",
        "application": "simpleFoam",
        "startFrom": "startTime",
        "stopAt": "endTime",
        "writeControl": "timeStep",
        "writeFormat": "ascii",
        "writePrecision": "6",
        "runTimeModifiable": "true",
    }

    # Common fixes for invalid values
    INVALID_VALUE_FIXES = {
        "None": "0",
        "none": "0",
        "null": "0",
        "NULL": "0",
        "True": "true",
        "False": "false",
        "": "0",
    }

    def can_apply(
        self,
        case_dir: Path,
        review_report: Any,
        evidence: List[str],
    ) -> bool:
        """Check if this patcher can help"""
        if review_report.primary_error_type not in [
            ErrorType.DICTIONARY_SYNTAX_ISSUE,
            ErrorType.SOLVER_SETUP_ISSUE,
        ]:
            return False

        # Check evidence for patchable issues
        for line in evidence:
            if any(p in line.lower() for p in ["none", "null", "missing", "mandatory"]):
                return True

        return False

    def apply(
        self,
        case_dir: Path,
        review_report: Any,
        evidence: List[str],
        session_id: str,
    ) -> PatchRecord:
        """Apply dictionary patches"""
        patch_id = f"patch_{uuid.uuid4().hex[:8]}"
        changes = []
        target_files = []
        backup_files = []

        # Patch system directory files
        system_dir = case_dir / "system"
        if system_dir.exists():
            for dict_file in ["controlDict", "fvSchemes", "fvSolution"]:
                dict_path = system_dir / dict_file
                if dict_path.exists():
                    # P1-2 FIX: Create backup before modification
                    try:
                        backup_path = self.create_backup(dict_path, session_id)
                        if backup_path:
                            backup_files.append((backup_path, dict_path))
                    except Exception as e:
                        logger.warning(f"Failed to create backup for {dict_path}: {e}")

                    file_changes = self._patch_dictionary_file(dict_path)
                    if file_changes:
                        changes.extend(file_changes)
                        target_files.append(str(dict_path))

        # Patch constant directory files
        constant_dir = case_dir / "constant"
        if constant_dir.exists():
            for dict_file in ["transportProperties", "turbulenceProperties"]:
                dict_path = constant_dir / dict_file
                if dict_path.exists():
                    # P1-2 FIX: Create backup before modification
                    try:
                        backup_path = self.create_backup(dict_path, session_id)
                        if backup_path:
                            backup_files.append((backup_path, dict_path))
                    except Exception as e:
                        logger.warning(f"Failed to create backup for {dict_path}: {e}")

                    file_changes = self._patch_dictionary_file(dict_path)
                    if file_changes:
                        changes.extend(file_changes)
                        target_files.append(str(dict_path))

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
            description="Fixed dictionary syntax issues",
            changes=changes,
            success=len(changes) > 0,
            notes=notes,
        )

    def _patch_dictionary_file(self, file_path: Path) -> List[Dict[str, Any]]:
        """Apply patches to a dictionary file"""
        changes = []
        content = file_path.read_text(encoding="utf-8")
        original_content = content

        # Fix None/null values
        for invalid, valid in self.INVALID_VALUE_FIXES.items():
            pattern = rf"\b{invalid}\b"
            matches = list(re.finditer(pattern, content))
            for match in matches:
                # Check if it's likely a value (after a keyword)
                before = content[:match.start()]
                after = content[match.end():]
                if re.search(r"\w+\s+$", before) and re.match(r"\s*[;,\n]", after):
                    changes.append({
                        "type": "replace_value",
                        "file": str(file_path),
                        "old": invalid,
                        "new": valid,
                        "position": match.start(),
                    })

        # Apply the fixes to content
        for invalid, valid in self.INVALID_VALUE_FIXES.items():
            # Only replace standalone values, not in strings
            pattern = rf"(\w+)\s+{invalid}(\s*;)"
            content = re.sub(pattern, rf"\1 {valid}\2", content)

        # Add missing mandatory entries
        if "controlDict" in file_path.name:
            content, new_changes = self._ensure_control_dict_entries(content, file_path)
            changes.extend(new_changes)

        # Write back if changed
        if content != original_content:
            file_path.write_text(content, encoding="utf-8")

        return changes

    def _ensure_control_dict_entries(
        self,
        content: str,
        file_path: Path,
    ) -> tuple[str, List[Dict[str, Any]]]:
        """Ensure mandatory controlDict entries exist"""
        changes = []

        for param, default in self.DEFAULT_VALUES.items():
            if not re.search(rf"\b{param}\s+", content):
                # Add missing parameter before FoamFile closing brace
                # or at the end of the dictionary
                insert_line = f"\n{param}    {default};"

                # Find insertion point
                if "// * * * * * * *" in content:
                    # After header divider
                    insert_pos = content.find("// * * * * * * *")
                    insert_pos = content.find("\n", insert_pos) + 1
                    content = content[:insert_pos] + insert_line + content[insert_pos:]
                else:
                    # At the end
                    content = content.rstrip() + insert_line + "\n"

                changes.append({
                    "type": "add_parameter",
                    "file": str(file_path),
                    "parameter": param,
                    "value": default,
                })

        return content, changes
