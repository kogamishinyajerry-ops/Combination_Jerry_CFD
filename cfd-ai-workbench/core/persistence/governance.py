"""
Unified governance helpers for consistent event emission and artifact registration.

This module provides a standardized interface for all services to:
- Emit CaseEvents consistently
- Register Artifacts consistently
- Follow naming conventions

Usage:
    from core.persistence.governance import ServiceGovernance

    class SomeService:
        def process(self, case_id: int, db: Session):
            gov = ServiceGovernance(db, "some_service")

            gov.emit_started(case_id, "Processing started")
            try:
                result = self._do_work()
                gov.emit_completed(
                    case_id,
                    "Processing completed",
                    artifacts=[{
                        "artifact_type": ArtifactType.SOME_RESULT,
                        "content": result,
                        "relative_path": "results/some_result.json",
                    }]
                )
            except Exception as e:
                gov.emit_failed(case_id, f"Processing failed: {e}")
                raise
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session

from ..domain.enums import ArtifactType, ArtifactStatus, EventType, CaseStatus
from ..domain.models import Artifact, CaseEvent, Case
from ..storage.paths import get_path_manager
from .helpers import PersistenceHelper


# Step name to EventType mappings
STEP_EVENT_MAPPING = {
    "cad_quality_gate": {
        "started": EventType.CAD_CHECK_STARTED,
        "completed": EventType.CAD_CHECK_COMPLETED,
        "failed": EventType.CAD_CHECK_FAILED,
    },
    "geometry_healer": {
        "started": EventType.HEALING_STARTED,
        "completed": EventType.HEALING_COMPLETED,
        "failed": EventType.HEALING_FAILED,
        "partial": EventType.HEALING_PARTIAL,
    },
    "domain_builder": {
        "started": EventType.DOMAIN_BUILD_STARTED,
        "completed": EventType.DOMAIN_BUILD_COMPLETED,
        "failed": EventType.DOMAIN_BUILD_FAILED,
    },
    "mesh_builder": {
        "started": EventType.MESHING_STARTED,
        "completed": EventType.MESHING_COMPLETED,
        "failed": EventType.MESHING_FAILED,
    },
    "case_planner": {
        "started": EventType.PLANNING_STARTED,
        "completed": EventType.PLANNING_COMPLETED,
        "failed": EventType.PLANNING_FAILED,
    },
    "foam_case_generator": {
        "started": EventType.CASE_GEN_STARTED,
        "completed": EventType.CASE_GEN_COMPLETED,
        "failed": EventType.CASE_GEN_FAILED,
    },
    "preflight": {
        "started": EventType.PREFLIGHT_STARTED,
        "completed": EventType.PREFLIGHT_COMPLETED,
        "failed": EventType.PREFLIGHT_FAILED,
    },
    "geometry_intake": {
        "started": EventType.GEOMETRY_INTAKE_STARTED,
        "completed": EventType.GEOMETRY_INTAKE_COMPLETED,
        "failed": EventType.GEOMETRY_INTAKE_FAILED,
    },
    "mesh_validation": {
        "started": EventType.MESH_VALIDATION_STARTED,
        "completed": EventType.MESH_VALIDATION_COMPLETED,
        "failed": EventType.MESH_VALIDATION_FAILED,
    },
    "numerics_validation": {
        "started": EventType.NUMERICS_VALIDATION_STARTED,
        "completed": EventType.NUMERICS_VALIDATION_COMPLETED,
        "failed": EventType.NUMERICS_VALIDATION_FAILED,
    },
    "physics_validation": {
        "started": EventType.PHYSICS_VALIDATION_STARTED,
        "completed": EventType.PHYSICS_VALIDATION_COMPLETED,
        "failed": EventType.PHYSICS_VALIDATION_FAILED,
    },
    "objective_validation": {
        "started": EventType.OBJECTIVE_VALIDATION_STARTED,
        "completed": EventType.OBJECTIVE_VALIDATION_COMPLETED,
        "failed": EventType.OBJECTIVE_VALIDATION_FAILED,
    },
    "intervention": {
        "started": EventType.INTERVENTION_STARTED,
        "completed": EventType.INTERVENTION_COMPLETED,
        "failed": EventType.INTERVENTION_FAILED,
    },
    "intervention_policy": {
        "started": EventType.INTERVENTION_POLICY_STARTED,
        "completed": EventType.INTERVENTION_POLICY_COMPLETED,
        "failed": EventType.INTERVENTION_POLICY_FAILED,
    },
    "recovery_playbook_selector": {
        "started": EventType.RECOVERY_PLAYBOOK_SELECTION_STARTED,
        "completed": EventType.RECOVERY_PLAYBOOK_SELECTION_COMPLETED,
        "failed": EventType.RECOVERY_PLAYBOOK_SELECTION_FAILED,
    },
    "operator_approval": {
        "started": EventType.OPERATOR_APPROVAL_STARTED,
        "completed": EventType.OPERATOR_APPROVAL_COMPLETED,
        "failed": EventType.OPERATOR_APPROVAL_FAILED,
    },
    "runner": {
        "started": EventType.RUN_STARTED,
        "completed": EventType.RUN_COMPLETED,
        "failed": EventType.RUN_FAILED,
    },
    "reviewer_corrector": {
        "started": EventType.REVIEW_STARTED,
        "completed": EventType.REVIEW_COMPLETED,
        "failed": EventType.REVIEW_FAILED,
    },
    "postprocessor": {
        "started": EventType.POSTPROCESS_STARTED,
        "completed": EventType.POSTPROCESS_COMPLETED,
        "failed": EventType.POSTPROCESS_FAILED,
    },
    "physical_sanity_checker": {
        "started": EventType.SANITY_CHECK_STARTED,
        "completed": EventType.SANITY_CHECK_COMPLETED,
        "failed": EventType.SANITY_CHECK_FAILED,
    },
    "reporter": {
        "started": EventType.REPORT_GENERATION_STARTED,
        "completed": EventType.REPORT_GENERATION_COMPLETED,
        "failed": EventType.REPORT_GENERATION_FAILED,
    },
}


class ServiceGovernance:
    """
    Unified governance interface for services.

    Provides consistent event emission and artifact registration
    across all CFD workflow services.
    """

    def __init__(self, db: Session, step_name: str):
        """
        Initialize governance helper.

        Args:
            db: Database session
            step_name: Name of the service step (e.g., "geometry_healer")
        """
        self.db = db
        self.step_name = step_name
        self.helper = PersistenceHelper(db)
        self._start_time: Optional[datetime] = None

        # Get event mapping for this step
        self._event_mapping = STEP_EVENT_MAPPING.get(step_name, {})

    def emit_started(
        self,
        case_id: int,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> CaseEvent:
        """
        Emit a "started" event for this step.

        Args:
            case_id: Case ID
            message: Human-readable message
            metadata: Optional metadata

        Returns:
            Created CaseEvent
        """
        self._start_time = datetime.utcnow()
        event_type = self._event_mapping.get("started", EventType.INFO)

        return self.helper.events.record_event(
            case_id=case_id,
            event_type=event_type,
            message=message,
            metadata={
                "step": self.step_name,
                "started_at": self._start_time.isoformat() if self._start_time else None,
                **(metadata or {}),
            },
        )

    def emit_completed(
        self,
        case_id: int,
        message: str,
        artifacts: Optional[List[Dict[str, Any]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> CaseEvent:
        """
        Emit a "completed" event and register artifacts.

        Args:
            case_id: Case ID
            message: Human-readable message
            artifacts: List of artifact specs to register
            metadata: Optional metadata

        Returns:
            Created CaseEvent
        """
        event_type = self._event_mapping.get("completed", EventType.INFO)
        duration_ms = None
        if self._start_time:
            duration_ms = int((datetime.utcnow() - self._start_time).total_seconds() * 1000)

        # Register artifacts
        artifact_ids = {}
        if artifacts:
            for spec in artifacts:
                artifact = self.helper.artifacts.write_artifact(
                    case_id=case_id,
                    artifact_type=spec["artifact_type"],
                    content=spec["content"],
                    relative_path=spec["relative_path"],
                    metadata=spec.get("metadata"),
                )
                artifact_ids[spec["artifact_type"].value] = artifact.id

        # Create event
        return self.helper.events.record_event(
            case_id=case_id,
            event_type=event_type,
            message=message,
            metadata={
                "step": self.step_name,
                "duration_ms": duration_ms,
                "artifact_ids": artifact_ids,
                **(metadata or {}),
            },
        )

    def emit_failed(
        self,
        case_id: int,
        message: str,
        error: Optional[Exception] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> CaseEvent:
        """
        Emit a "failed" event.

        Args:
            case_id: Case ID
            message: Human-readable message
            error: Optional exception that caused the failure
            metadata: Optional metadata

        Returns:
            Created CaseEvent
        """
        event_type = self._event_mapping.get("failed", EventType.ERROR)
        duration_ms = None
        if self._start_time:
            duration_ms = int((datetime.utcnow() - self._start_time).total_seconds() * 1000)

        error_metadata = {}
        if error:
            error_metadata = {
                "error_type": type(error).__name__,
                "error_message": str(error),
            }

        return self.helper.events.record_event(
            case_id=case_id,
            event_type=event_type,
            message=message,
            metadata={
                "step": self.step_name,
                "duration_ms": duration_ms,
                **error_metadata,
                **(metadata or {}),
            },
        )

    def emit_partial(
        self,
        case_id: int,
        message: str,
        artifacts: Optional[List[Dict[str, Any]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> CaseEvent:
        """
        Emit a "partial" success event (for healing).

        Args:
            case_id: Case ID
            message: Human-readable message
            artifacts: List of artifact specs to register
            metadata: Optional metadata

        Returns:
            Created CaseEvent
        """
        event_type = self._event_mapping.get("partial", EventType.WARNING)
        duration_ms = None
        if self._start_time:
            duration_ms = int((datetime.utcnow() - self._start_time).total_seconds() * 1000)

        # Register artifacts
        artifact_ids = {}
        if artifacts:
            for spec in artifacts:
                artifact = self.helper.artifacts.write_artifact(
                    case_id=case_id,
                    artifact_type=spec["artifact_type"],
                    content=spec["content"],
                    relative_path=spec["relative_path"],
                    metadata=spec.get("metadata"),
                )
                artifact_ids[spec["artifact_type"].value] = artifact.id

        return self.helper.events.record_event(
            case_id=case_id,
            event_type=event_type,
            message=message,
            metadata={
                "step": self.step_name,
                "duration_ms": duration_ms,
                "artifact_ids": artifact_ids,
                **(metadata or {}),
            },
        )

    def register_artifact(
        self,
        case_id: int,
        artifact_type: ArtifactType,
        content: Any,
        relative_path: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Artifact:
        """
        Register a single artifact.

        Args:
            case_id: Case ID
            artifact_type: Type of artifact
            content: Pydantic model or dict content
            relative_path: Relative path for storage
            metadata: Optional metadata

        Returns:
            Created Artifact
        """
        return self.helper.artifacts.write_artifact(
            case_id=case_id,
            artifact_type=artifact_type,
            content=content,
            relative_path=relative_path,
            metadata={
                "generated_by": self.step_name,
                **(metadata or {}),
            },
        )

    def complete_step_with_transition(
        self,
        case: Case,
        new_status: CaseStatus,
        message: str,
        artifacts: Optional[List[Dict[str, Any]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> CaseEvent:
        """
        Complete a step with status transition.

        This is the highest-level method that:
        1. Emits completion event
        2. Registers artifacts
        3. Updates case status
        4. Commits transaction

        Args:
            case: Case to update
            new_status: Target status
            message: Human-readable message
            artifacts: List of artifact specs
            metadata: Optional metadata

        Returns:
            Created CaseEvent
        """
        event_type = self._event_mapping.get("completed", EventType.INFO)

        return self.helper.complete_step(
            case=case,
            new_status=new_status,
            event_type=event_type,
            message=message,
            artifacts=artifacts,
        )


def get_governance(db: Session, step_name: str) -> ServiceGovernance:
    """
    Factory function to get a governance helper.

    Args:
        db: Database session
        step_name: Name of the service step

    Returns:
        ServiceGovernance instance
    """
    return ServiceGovernance(db, step_name)
