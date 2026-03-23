"""Base Patcher - Abstract base class for all patchers"""

from __future__ import annotations

import logging
import shutil
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from ..schemas import PatchRecord, PatchType


logger = logging.getLogger(__name__)


class BasePatcher(ABC):
    """
    Abstract base class for all patchers.

    Patchers are responsible for applying specific types of fixes
    to OpenFOAM case files.
    """

    patch_type: PatchType
    description: str = "Base patcher"
    applicable_error_types: List[str] = []

    @abstractmethod
    def can_apply(
        self,
        case_dir: Path,
        review_report: Any,
        evidence: List[str],
    ) -> bool:
        """
        Check if this patcher can be applied to the case.

        Args:
            case_dir: Path to the case directory
            review_report: Review report with error classification
            evidence: Evidence lines from the log

        Returns:
            True if this patcher can help
        """
        pass

    @abstractmethod
    def apply(
        self,
        case_dir: Path,
        review_report: Any,
        evidence: List[str],
        session_id: str,
    ) -> PatchRecord:
        """
        Apply the patch to the case directory.

        Args:
            case_dir: Path to the case directory
            review_report: Review report with error classification
            evidence: Evidence lines from the log
            session_id: Current session ID

        Returns:
            PatchRecord with details of changes made
        """
        pass

    def validate_patch(
        self,
        case_dir: Path,
        patch_record: PatchRecord,
    ) -> bool:
        """
        Validate that the patch was applied correctly.

        Args:
            case_dir: Path to the case directory
            patch_record: Record of the patch that was applied

        Returns:
            True if patch is valid
        """
        return True

    # P1-2 FIX: Backup mechanism
    def create_backup(
        self,
        file_path: Path,
        session_id: str,
    ) -> Optional[Path]:
        """
        Create a backup of the file before modification.

        Backup naming: {filename}.{session_id}.bak
        Example: U.run_abc123.bak

        Args:
            file_path: Path to the file to backup
            session_id: Session ID for unique backup naming

        Returns:
            Path to the backup file, or None if file doesn't exist
        """
        if not file_path.exists():
            return None

        # Create backup with session ID
        backup_path = file_path.with_suffix(f".{session_id}.bak")

        try:
            shutil.copy2(file_path, backup_path)
            logger.info(f"Created backup: {backup_path}")
            return backup_path
        except Exception as e:
            logger.error(f"Failed to create backup for {file_path}: {e}")
            raise

    def restore_backup(
        self,
        backup_path: Path,
        original_path: Path,
    ) -> bool:
        """
        Restore file from backup.

        Args:
            backup_path: Path to the backup file
            original_path: Path to restore to

        Returns:
            True if successful, False otherwise
        """
        if not backup_path.exists():
            logger.warning(f"Backup not found: {backup_path}")
            return False

        try:
            shutil.copy2(backup_path, original_path)
            logger.info(f"Restored from backup: {backup_path} -> {original_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to restore backup: {e}")
            return False

    def list_backups(
        self,
        file_path: Path,
    ) -> List[Path]:
        """
        List all backup files for a given file.

        Args:
            file_path: Original file path

        Returns:
            List of backup file paths, sorted by modification time (newest first)
        """
        parent = file_path.parent
        stem = file_path.stem
        suffix = file_path.suffix

        # Find all backup files matching pattern: {stem}.{session_id}.bak
        backups = list(parent.glob(f"{stem}.*.bak"))
        backups.sort(key=lambda p: p.stat().st_mtime, reverse=True)

        return backups


class PatcherRegistry:
    """Registry for available patchers"""

    _patchers: Dict[PatchType, type[BasePatcher]] = {}

    @classmethod
    def register(cls, patcher_class: type[BasePatcher]) -> type[BasePatcher]:
        """Register a patcher class"""
        instance = patcher_class()
        cls._patchers[instance.patch_type] = patcher_class
        return patcher_class

    @classmethod
    def get_patcher(cls, patch_type: PatchType) -> Optional[BasePatcher]:
        """Get a patcher instance by type"""
        patcher_class = cls._patchers.get(patch_type)
        if patcher_class:
            return patcher_class()
        return None

    @classmethod
    def get_all_patchers(cls) -> List[BasePatcher]:
        """Get all registered patcher instances"""
        return [p() for p in cls._patchers.values()]

    @classmethod
    def get_applicable_patchers(
        cls,
        case_dir: Path,
        review_report: Any,
        evidence: List[str],
    ) -> List[BasePatcher]:
        """Get all patchers that can be applied to the case"""
        applicable = []
        for patcher in cls.get_all_patchers():
            if patcher.can_apply(case_dir, review_report, evidence):
                applicable.append(patcher)
        return applicable
