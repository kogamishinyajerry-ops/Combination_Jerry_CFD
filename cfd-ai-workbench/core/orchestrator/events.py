"""
Event recording utilities for CFD-AI Workbench.

This module provides helper functions for recording various types of events
during the CFD workflow.
"""

from typing import Optional
from sqlalchemy.orm import Session

from ..domain.enums import EventType, CaseStatus
from ..domain.models import Case, CaseEvent


class EventRecorder:
    """
    High-level interface for recording workflow events.

    This class provides semantic methods for common event types,
    making the code more readable and reducing boilerplate.
    """

    def __init__(self, db: Session):
        """
        Initialize the event recorder.

        Args:
            db: SQLAlchemy session for database operations
        """
        self.db = db

    def record_info(
        self,
        case: Case,
        message: str,
        metadata: Optional[dict] = None,
    ) -> CaseEvent:
        """Record an informational event."""
        return self._create_event(
            case=case,
            event_type=EventType.INFO,
            message=message,
            metadata_json=metadata,
        )

    def record_warning(
        self,
        case: Case,
        message: str,
        metadata: Optional[dict] = None,
    ) -> CaseEvent:
        """Record a warning event."""
        return self._create_event(
            case=case,
            event_type=EventType.WARNING,
            message=message,
            metadata_json=metadata,
        )

    def record_error(
        self,
        case: Case,
        message: str,
        metadata: Optional[dict] = None,
    ) -> CaseEvent:
        """Record an error event."""
        return self._create_event(
            case=case,
            event_type=EventType.ERROR,
            message=message,
            metadata_json=metadata,
        )

    def record_upload_complete(
        self,
        case: Case,
        filename: str,
        file_size: int,
    ) -> CaseEvent:
        """Record successful file upload."""
        return self._create_event(
            case=case,
            event_type=EventType.UPLOAD_COMPLETED,
            message=f"File uploaded: {filename}",
            metadata_json={
                "filename": filename,
                "file_size_bytes": file_size,
            },
        )

    def record_processing_start(
        self,
        case: Case,
        stage: str,
        metadata: Optional[dict] = None,
    ) -> CaseEvent:
        """Record the start of a processing stage."""
        event_type = self._get_stage_start_event(stage)
        return self._create_event(
            case=case,
            event_type=event_type,
            message=f"{stage} started",
            metadata_json=metadata or {},
        )

    def record_processing_complete(
        self,
        case: Case,
        stage: str,
        metadata: Optional[dict] = None,
    ) -> CaseEvent:
        """Record the completion of a processing stage."""
        event_type = self._get_stage_complete_event(stage)
        return self._create_event(
            case=case,
            event_type=event_type,
            message=f"{stage} completed",
            metadata_json=metadata or {},
        )

    def record_processing_failed(
        self,
        case: Case,
        stage: str,
        error_message: str,
        metadata: Optional[dict] = None,
    ) -> CaseEvent:
        """Record the failure of a processing stage."""
        event_type = self._get_stage_failed_event(stage)
        return self._create_event(
            case=case,
            event_type=event_type,
            message=f"{stage} failed: {error_message}",
            metadata_json=metadata or {},
        )

    def _create_event(
        self,
        case: Case,
        event_type: EventType,
        message: str,
        metadata_json: Optional[dict] = None,
    ) -> CaseEvent:
        """Create and persist a new event."""
        event = CaseEvent(
            case_id=case.id,
            event_type=event_type.value,
            message=message,
            metadata_json=metadata_json,
        )
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)
        return event

    @staticmethod
    def _get_stage_start_event(stage: str) -> EventType:
        """Map stage name to start event type."""
        mapping = {
            "CAD Check": EventType.CAD_CHECK_STARTED,
            "CAD Quality Check": EventType.CAD_CHECK_STARTED,
            "Healing": EventType.HEALING_STARTED,
            "Geometry Intake": EventType.GEOMETRY_INTAKE_STARTED,
            "Domain Build": EventType.DOMAIN_BUILD_STARTED,
            "Meshing": EventType.MESHING_STARTED,
            "Case Generation": EventType.CASE_GEN_STARTED,
            "Run": EventType.RUN_STARTED,
            "Review": EventType.REVIEW_STARTED,
        }
        return mapping.get(stage, EventType.INFO)

    @staticmethod
    def _get_stage_complete_event(stage: str) -> EventType:
        """Map stage name to complete event type."""
        mapping = {
            "CAD Check": EventType.CAD_CHECK_COMPLETED,
            "CAD Quality Check": EventType.CAD_CHECK_COMPLETED,
            "Healing": EventType.HEALING_COMPLETED,
            "Geometry Intake": EventType.GEOMETRY_INTAKE_COMPLETED,
            "Domain Build": EventType.DOMAIN_BUILD_COMPLETED,
            "Meshing": EventType.MESHING_COMPLETED,
            "Case Generation": EventType.CASE_GEN_COMPLETED,
            "Run": EventType.RUN_COMPLETED,
            "Review": EventType.REVIEW_COMPLETED,
        }
        return mapping.get(stage, EventType.INFO)

    @staticmethod
    def _get_stage_failed_event(stage: str) -> EventType:
        """Map stage name to failed event type."""
        mapping = {
            "CAD Check": EventType.CAD_CHECK_FAILED,
            "CAD Quality Check": EventType.CAD_CHECK_FAILED,
            "Healing": EventType.HEALING_FAILED,
            "Geometry Intake": EventType.GEOMETRY_INTAKE_FAILED,
            "Domain Build": EventType.DOMAIN_BUILD_FAILED,
            "Meshing": EventType.MESHING_FAILED,
            "Case Generation": EventType.CASE_GEN_FAILED,
            "Run": EventType.RUN_FAILED,
            "Review": EventType.REVIEW_FAILED,
        }
        return mapping.get(stage, EventType.ERROR)
