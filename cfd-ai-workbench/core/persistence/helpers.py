"""
Persistence helpers for dual-write to filesystem and database.

This module provides utilities for:
- Writing artifacts to both filesystem and database
- Recording events consistently
- Managing session state
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List, Type, TypeVar
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..domain.enums import ArtifactType, ArtifactStatus, EventType, CaseStatus
from ..domain.models import Artifact, CaseEvent, Case
from ..storage.artifact_store import ArtifactStore
from ..storage.paths import get_path_manager

T = TypeVar('T', bound=BaseModel)


class ArtifactWriter:
    """
    Writes artifacts to both filesystem and database.

    Ensures consistent dual-write pattern for all artifact types.
    """

    def __init__(self, db: Session, artifact_store: Optional[ArtifactStore] = None):
        """
        Initialize artifact writer.

        Args:
            db: Database session
            artifact_store: Optional artifact store (creates default if None)
        """
        self.db = db
        self._store = artifact_store

    @property
    def store(self) -> ArtifactStore:
        """Get or create artifact store."""
        if self._store is None:
            self._store = ArtifactStore(
                get_path_manager().workspace / "artifacts"
            )
        return self._store

    def write_artifact(
        self,
        case_id: int,
        artifact_type: ArtifactType,
        content: BaseModel,
        relative_path: str,
        metadata: Optional[Dict[str, Any]] = None,
        status: ArtifactStatus = ArtifactStatus.COMPLETED,
        size_bytes: Optional[int] = None,
    ) -> Artifact:
        """
        Write an artifact to both filesystem and database.

        Args:
            case_id: Case ID
            artifact_type: Type of artifact
            content: Pydantic model to serialize
            relative_path: Relative path within case workspace
            metadata: Optional metadata dict
            status: Artifact status
            size_bytes: Optional file size

        Returns:
            Created Artifact database record
        """
        # 1. Write to filesystem
        case_dir = self._get_case_dir(case_id)
        file_path = case_dir / relative_path
        file_path.parent.mkdir(parents=True, exist_ok=True)

        json_content = content.model_dump_json(indent=2)
        file_path.write_text(json_content, encoding="utf-8")

        # 2. Create database record
        artifact = Artifact(
            case_id=case_id,
            artifact_type=artifact_type.value,
            status=status.value,
            relative_path=relative_path,
            file_path=str(file_path),
            metadata_json=metadata or {},
            size_bytes=size_bytes or len(json_content.encode("utf-8")),
        )

        self.db.add(artifact)
        self.db.flush()  # Get ID without committing

        return artifact

    def write_text_artifact(
        self,
        case_id: int,
        artifact_type: ArtifactType,
        content: str,
        relative_path: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Artifact:
        """
        Write a text artifact to both filesystem and database.

        Args:
            case_id: Case ID
            artifact_type: Type of artifact
            content: Text content
            relative_path: Relative path
            metadata: Optional metadata

        Returns:
            Created Artifact record
        """
        case_dir = self._get_case_dir(case_id)
        file_path = case_dir / relative_path
        file_path.parent.mkdir(parents=True, exist_ok=True)

        file_path.write_text(content, encoding="utf-8")

        artifact = Artifact(
            case_id=case_id,
            artifact_type=artifact_type.value,
            status=ArtifactStatus.COMPLETED.value,
            relative_path=relative_path,
            file_path=str(file_path),
            metadata_json=metadata or {},
            size_bytes=len(content.encode("utf-8")),
        )

        self.db.add(artifact)
        self.db.flush()

        return artifact

    def _get_case_dir(self, case_id: int) -> Path:
        """Get case workspace directory."""
        return get_path_manager().workspace / "artifacts" / f"case_{case_id}"


class EventRecorder:
    """
    Records events to database with consistent structure.
    """

    def __init__(self, db: Session):
        """
        Initialize event recorder.

        Args:
            db: Database session
        """
        self.db = db

    def record_event(
        self,
        case_id: int,
        event_type: EventType,
        message: str,
        from_status: Optional[CaseStatus] = None,
        to_status: Optional[CaseStatus] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> CaseEvent:
        """
        Record a case event.

        Args:
            case_id: Case ID
            event_type: Type of event
            message: Human-readable message
            from_status: Optional previous status
            to_status: Optional new status
            metadata: Optional structured data

        Returns:
            Created CaseEvent record
        """
        event = CaseEvent(
            case_id=case_id,
            event_type=event_type.value,
            from_status=from_status.value if from_status else None,
            to_status=to_status.value if to_status else None,
            message=message,
            metadata_json=metadata,
        )

        self.db.add(event)
        self.db.flush()

        return event

    def record_state_transition(
        self,
        case: Case,
        new_status: CaseStatus,
        event_type: EventType,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> CaseEvent:
        """
        Record a state transition event.

        Args:
            case: Case being transitioned
            new_status: Target status
            event_type: Event type
            message: Transition message
            metadata: Optional metadata

        Returns:
            Created CaseEvent record
        """
        from_status = case.get_status()

        event = self.record_event(
            case_id=case.id,
            event_type=event_type,
            message=message,
            from_status=from_status,
            to_status=new_status,
            metadata=metadata,
        )

        # Update case status
        case.set_status(new_status)
        self.db.add(case)

        return event


class SessionManager:
    """
    Manages session persistence for long-running operations.
    """

    def __init__(self, db: Session, artifact_store: Optional[ArtifactStore] = None):
        """
        Initialize session manager.

        Args:
            db: Database session
            artifact_store: Optional artifact store
        """
        self.db = db
        self._store = artifact_store

    @property
    def store(self) -> ArtifactStore:
        """Get or create artifact store."""
        if self._store is None:
            self._store = ArtifactStore(
                get_path_manager().workspace / "artifacts"
            )
        return self._store

    def save_session_state(
        self,
        case_id: int,
        session_id: str,
        session_type: str,
        state: BaseModel,
    ) -> Path:
        """
        Save session state to filesystem.

        Args:
            case_id: Case ID
            session_id: Session identifier
            session_type: Type of session (run, review, etc.)
            state: Session state model

        Returns:
            Path to saved state file
        """
        if session_type == "run":
            return self.store.save_run_session(case_id, session_id, state)
        elif session_type == "review":
            return self.store.save_review_report(case_id, session_id, state)
        else:
            # Generic session save
            session_dir = self.store.base_path / f"case_{case_id}" / "sessions" / session_id
            session_dir.mkdir(parents=True, exist_ok=True)
            state_path = session_dir / f"{session_type}_state.json"
            state_path.write_text(state.model_dump_json(indent=2), encoding="utf-8")
            return state_path

    def load_session_state(
        self,
        case_id: int,
        session_id: str,
        session_type: str,
        model_class: Type[T],
    ) -> Optional[T]:
        """
        Load session state from filesystem.

        Args:
            case_id: Case ID
            session_id: Session identifier
            session_type: Type of session
            model_class: Pydantic model class

        Returns:
            Loaded state or None if not found
        """
        if session_type == "run":
            return self.store.load_run_session(case_id, session_id, model_class)
        elif session_type == "review":
            return self.store.load_review_report(case_id, session_id, model_class)
        else:
            session_dir = self.store.base_path / f"case_{case_id}" / "sessions" / session_id
            state_path = session_dir / f"{session_type}_state.json"
            if not state_path.exists():
                return None
            return model_class.model_validate_json(
                state_path.read_text(encoding="utf-8")
            )

    def list_sessions(self, case_id: int, session_type: str) -> List[str]:
        """
        List all sessions of a type for a case.

        Args:
            case_id: Case ID
            session_type: Type of session

        Returns:
            List of session IDs
        """
        if session_type == "run":
            return self.store.list_run_sessions(case_id)
        elif session_type == "review":
            return self.store.list_review_sessions(case_id)
        else:
            session_dir = self.store.base_path / f"case_{case_id}" / "sessions"
            if not session_dir.exists():
                return []
            return sorted([d.name for d in session_dir.iterdir() if d.is_dir()])


class PersistenceHelper:
    """
    Combined helper for all persistence operations.

    Provides a unified interface for:
    - Artifact writing
    - Event recording
    - Session management
    """

    def __init__(self, db: Session):
        """
        Initialize persistence helper.

        Args:
            db: Database session
        """
        self.db = db
        self.artifacts = ArtifactWriter(db)
        self.events = EventRecorder(db)
        self.sessions = SessionManager(db)

    def complete_step(
        self,
        case: Case,
        new_status: CaseStatus,
        event_type: EventType,
        message: str,
        artifacts: Optional[List[Dict[str, Any]]] = None,
    ) -> CaseEvent:
        """
        Complete a workflow step with artifact writing and event recording.

        Args:
            case: Case being processed
            new_status: Target status
            event_type: Event type for the transition
            message: Transition message
            artifacts: Optional list of artifacts to write
                Each dict should have: artifact_type, content, relative_path

        Returns:
            Created CaseEvent record
        """
        # Write artifacts if provided
        artifact_metadata = {}
        if artifacts:
            for artifact_spec in artifacts:
                artifact = self.artifacts.write_artifact(
                    case_id=case.id,
                    artifact_type=artifact_spec["artifact_type"],
                    content=artifact_spec["content"],
                    relative_path=artifact_spec["relative_path"],
                    metadata=artifact_spec.get("metadata"),
                )
                artifact_metadata[artifact_spec["artifact_type"].value] = artifact.id

        # Record event
        event = self.events.record_state_transition(
            case=case,
            new_status=new_status,
            event_type=event_type,
            message=message,
            metadata={"artifact_ids": artifact_metadata} if artifact_metadata else None,
        )

        # Commit all changes
        self.db.commit()

        return event


def get_persistence_helper(db: Session) -> PersistenceHelper:
    """
    Factory function to get a persistence helper.

    Args:
        db: Database session

    Returns:
        PersistenceHelper instance
    """
    return PersistenceHelper(db)
