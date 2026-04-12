"""
Version Tracker — Knowledge object version control.

Tracks version history of all 7 core spec objects, enabling:
- Roll back to previous versions
- Audit trail of knowledge evolution
- Diff between versions
- Correlation between corrections and version changes
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

from core.specs.base import SpecBase

logger = logging.getLogger(__name__)


class VersionEntry(BaseModel):
    """A single version entry in the history."""

    version: int = Field(description="Version number")
    spec_type: str = Field(description="Type of spec (TaskSpec, ComponentSpec, etc.)")
    spec_id: str = Field(description="Spec identifier")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )
    snapshot_path: Optional[str] = Field(
        default=None,
        description="Path to the full snapshot JSON file",
    )
    change_summary: str = Field(
        default="",
        description="Human-readable summary of what changed",
    )
    correction_ref: Optional[str] = Field(
        default=None,
        description="CorrectionSpec ID that triggered this version change",
    )
    changed_by: Optional[str] = Field(
        default=None,
        description="Who made the change (engineer name or 'system')",
    )


class VersionTracker:
    """
    Centralized version tracking for all spec objects.

    Usage:
        tracker = VersionTracker(storage_path=Path("./versions"))
        tracker.record_version(my_spec, "Updated mesh refinement level")
        history = tracker.get_history("spec_id_123")
        old_spec = tracker.load_version("spec_id_123", version=2)
    """

    def __init__(self, storage_path: Optional[Path] = None) -> None:
        self._storage_path = storage_path or Path("./workspace/versions")
        self._history: dict[str, list[VersionEntry]] = {}

    def record_version(
        self,
        spec: SpecBase,
        change_summary: str = "",
        correction_ref: Optional[str] = None,
        changed_by: Optional[str] = None,
    ) -> VersionEntry:
        """
        Record the current state of a spec as a version snapshot.

        Call this BEFORE or AFTER making changes, depending on whether
        you want to record the pre- or post-change state.
        """
        spec_type = type(spec).__name__

        # Save snapshot
        snapshot_dir = self._storage_path / spec.spec_id
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        snapshot_path = snapshot_dir / f"v{spec.version}.json"
        snapshot_path.write_text(spec.model_dump_json(indent=2), encoding="utf-8")

        # Create version entry
        entry = VersionEntry(
            version=spec.version,
            spec_type=spec_type,
            spec_id=spec.spec_id,
            snapshot_path=str(snapshot_path),
            change_summary=change_summary,
            correction_ref=correction_ref,
            changed_by=changed_by,
        )

        # Add to history
        if spec.spec_id not in self._history:
            self._history[spec.spec_id] = []
        self._history[spec.spec_id].append(entry)

        # Save history index
        self._save_history_index(spec.spec_id)

        logger.info(
            f"Recorded version {spec.version} for {spec_type} "
            f"{spec.spec_id}: {change_summary}"
        )
        return entry

    def get_history(self, spec_id: str) -> list[VersionEntry]:
        """Get version history for a spec."""
        if spec_id in self._history:
            return list(self._history[spec_id])

        # Try loading from disk
        self._load_history_index(spec_id)
        return list(self._history.get(spec_id, []))

    def get_latest_version(self, spec_id: str) -> Optional[int]:
        """Get the latest version number for a spec."""
        history = self.get_history(spec_id)
        if not history:
            return None
        return max(e.version for e in history)

    def load_version(self, spec_id: str, version: int) -> Optional[dict]:
        """Load a specific version snapshot as a dictionary."""
        snapshot_path = self._storage_path / spec_id / f"v{version}.json"
        if not snapshot_path.exists():
            return None
        return json.loads(snapshot_path.read_text(encoding="utf-8"))

    def diff_versions(
        self,
        spec_id: str,
        version_a: int,
        version_b: int,
    ) -> dict[str, Any]:
        """
        Compute a simple diff between two versions.

        Returns a dict of {field: {"old": value_a, "new": value_b}}
        for fields that differ.
        """
        data_a = self.load_version(spec_id, version_a)
        data_b = self.load_version(spec_id, version_b)

        if data_a is None or data_b is None:
            return {"error": f"Could not load versions {version_a} and/or {version_b}"}

        diff = {}
        all_keys = set(data_a.keys()) | set(data_b.keys())
        for key in all_keys:
            val_a = data_a.get(key)
            val_b = data_b.get(key)
            if val_a != val_b:
                diff[key] = {"old": val_a, "new": val_b}

        return diff

    def _save_history_index(self, spec_id: str) -> None:
        """Save the history index for a spec to disk."""
        index_dir = self._storage_path / spec_id
        index_dir.mkdir(parents=True, exist_ok=True)
        index_path = index_dir / "history.json"

        entries = [e.model_dump() for e in self._history.get(spec_id, [])]
        index_path.write_text(
            json.dumps(entries, indent=2, default=str), encoding="utf-8"
        )

    def _load_history_index(self, spec_id: str) -> None:
        """Load the history index for a spec from disk."""
        index_path = self._storage_path / spec_id / "history.json"
        if not index_path.exists():
            return

        try:
            entries_data = json.loads(index_path.read_text(encoding="utf-8"))
            self._history[spec_id] = [
                VersionEntry.model_validate(e) for e in entries_data
            ]
        except Exception as e:
            logger.warning(f"Failed to load version history for {spec_id}: {e}")
