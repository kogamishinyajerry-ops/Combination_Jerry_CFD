"""Artifact Store - Persistent storage for runner and reviewer artifacts"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, TypeVar, Type
from pydantic import BaseModel

T = TypeVar('T', bound=BaseModel)


class ArtifactStore:
    """
    Persistent storage for runner and reviewer artifacts.

    Stores JSON artifacts to disk for run sessions, runtime status,
    residual summaries, review reports, retry decisions, and patch records.
    """

    def __init__(self, base_path: Path):
        """
        Initialize the artifact store.

        Args:
            base_path: Base directory for storing artifacts
        """
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _get_run_dir(self, case_id: int, session_id: str) -> Path:
        """Get the directory for a run session's artifacts"""
        run_dir = self.base_path / f"case_{case_id}" / "runs" / session_id
        run_dir.mkdir(parents=True, exist_ok=True)
        return run_dir

    def _get_review_dir(self, case_id: int, session_id: str) -> Path:
        """Get the directory for review artifacts"""
        review_dir = self.base_path / f"case_{case_id}" / "reviews" / session_id
        review_dir.mkdir(parents=True, exist_ok=True)
        return review_dir

    # --- Run Session ---

    def save_run_session(self, case_id: int, session_id: str, data: BaseModel) -> Path:
        """Save run session data to JSON file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / "run_session.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_run_session(self, case_id: int, session_id: str, model_class: Type[T]) -> Optional[T]:
        """Load run session data from JSON file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / "run_session.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Runtime Status ---

    def save_runtime_status(self, case_id: int, session_id: str, data: BaseModel) -> Path:
        """Save runtime status to JSON file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / "runtime_status.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_runtime_status(self, case_id: int, session_id: str, model_class: Type[T]) -> Optional[T]:
        """Load runtime status from JSON file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / "runtime_status.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Residual Summary ---

    def save_residual_summary(self, case_id: int, session_id: str, data: BaseModel) -> Path:
        """Save residual summary to JSON file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / "residual_summary.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_residual_summary(self, case_id: int, session_id: str, model_class: Type[T]) -> Optional[T]:
        """Load residual summary from JSON file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / "residual_summary.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Review Report ---

    def save_review_report(self, case_id: int, session_id: str, data: BaseModel) -> Path:
        """Save review report to JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "review_report.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_review_report(self, case_id: int, session_id: str, model_class: Type[T]) -> Optional[T]:
        """Load review report from JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "review_report.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Retry Decision ---

    def save_retry_decision(self, case_id: int, session_id: str, data: BaseModel) -> Path:
        """Save retry decision to JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "retry_decision.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_retry_decision(self, case_id: int, session_id: str, model_class: Type[T]) -> Optional[T]:
        """Load retry decision from JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "retry_decision.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Patch Records ---

    def save_patch_records(self, case_id: int, session_id: str, records: list[BaseModel]) -> Path:
        """Save patch records to JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "patch_records.json"
        data = [r.model_dump() for r in records]
        file_path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        return file_path

    def load_patch_records(self, case_id: int, session_id: str, model_class: Type[T]) -> list[T]:
        """Load patch records from JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "patch_records.json"
        if not file_path.exists():
            return []
        data = json.loads(file_path.read_text(encoding="utf-8"))
        return [model_class.model_validate(item) for item in data]

    # --- Final Outcome ---

    def save_final_outcome(self, case_id: int, session_id: str, data: BaseModel) -> Path:
        """Save final outcome to JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "final_outcome.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_final_outcome(self, case_id: int, session_id: str, model_class: Type[T]) -> Optional[T]:
        """Load final outcome from JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "final_outcome.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Log Files ---

    def save_log_file(self, case_id: int, session_id: str, log_type: str, content: str) -> Path:
        """Save log content to file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / f"{log_type}.log"
        file_path.write_text(content, encoding="utf-8")
        return file_path

    def load_log_file(self, case_id: int, session_id: str, log_type: str) -> Optional[str]:
        """Load log content from file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / f"{log_type}.log"
        if not file_path.exists():
            return None
        return file_path.read_text(encoding="utf-8")

    # --- Session Listing ---

    def list_run_sessions(self, case_id: int) -> list[str]:
        """List all run session IDs for a case"""
        runs_dir = self.base_path / f"case_{case_id}" / "runs"
        if not runs_dir.exists():
            return []
        return sorted([d.name for d in runs_dir.iterdir() if d.is_dir()])

    def list_review_sessions(self, case_id: int) -> list[str]:
        """List all review session IDs for a case"""
        reviews_dir = self.base_path / f"case_{case_id}" / "reviews"
        if not reviews_dir.exists():
            return []
        return sorted([d.name for d in reviews_dir.iterdir() if d.is_dir()])


# Global artifact store instance
_artifact_store: Optional[ArtifactStore] = None


def get_artifact_store(base_path: Optional[Path] = None) -> ArtifactStore:
    """
    Get the global artifact store instance.

    Args:
        base_path: Base path for artifacts (only used on first call)

    Returns:
        ArtifactStore instance
    """
    global _artifact_store
    if _artifact_store is None:
        if base_path is None:
            from core.storage.paths import get_path_manager
            path_manager = get_path_manager()
            base_path = path_manager.workspace / "artifacts"
        _artifact_store = ArtifactStore(base_path)
    return _artifact_store
