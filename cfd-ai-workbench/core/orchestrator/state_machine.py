"""
State machine for CFD case workflow.

This module implements the state machine logic for managing case state transitions.
It validates transitions and prevents illegal state changes.
"""

from typing import Optional
from sqlalchemy.orm import Session

from ..domain.enums import CaseStatus, EventType
from ..domain.models import Case, CaseEvent


class StateTransitionError(Exception):
    """Raised when an illegal state transition is attempted."""

    def __init__(self, current: CaseStatus, attempted: CaseStatus):
        self.current = current
        self.attempted = attempted
        super().__init__(
            f"Invalid state transition: {current.value} -> {attempted.value}. "
            f"See CaseStatus.valid_transitions() for allowed transitions."
        )


class CaseStateMachine:
    """
    Manages state transitions for a CFD case.

    This class ensures that:
    1. All state transitions are valid
    2. All transitions are logged as events
    3. Failure reasons are captured when transitioning to FAILED
    """

    def __init__(self, db: Session):
        """
        Initialize the state machine with a database session.

        Args:
            db: SQLAlchemy session for database operations
        """
        self.db = db

    def transition(
        self,
        case: Case,
        new_status: CaseStatus,
        message: str,
        event_type: Optional[EventType] = None,
        metadata: Optional[dict] = None,
        failure_reason: Optional[str] = None,
    ) -> CaseEvent:
        """
        Execute a state transition for a case.

        Args:
            case: The case to transition
            new_status: The target status
            message: Human-readable message describing the transition
            event_type: Specific event type (defaults to STATE_TRANSITION)
            metadata: Optional structured data to attach to the event
            failure_reason: Required when transitioning to FAILED status

        Returns:
            The created CaseEvent record

        Raises:
            StateTransitionError: If the transition is invalid
            ValueError: If failure_reason is missing for FAILED transition
        """
        current_status = case.get_status()

        # Validate failure reason for failed state
        if new_status == CaseStatus.FAILED and not failure_reason:
            raise ValueError("failure_reason is required when transitioning to FAILED status")

        # Validate transition
        if not current_status.can_transition_to(new_status):
            raise StateTransitionError(current_status, new_status)

        # Record the transition
        event = self._record_event(
            case=case,
            event_type=event_type or EventType.STATE_TRANSITION,
            from_status=current_status,
            to_status=new_status,
            message=message,
            metadata_json=metadata,
        )

        # Update the case status
        case.set_status(new_status)

        # Set failure reason if provided
        if failure_reason:
            case.failure_reason = failure_reason

        # Update timestamp
        self.db.add(case)
        self.db.commit()
        self.db.refresh(event)

        return event

    def transition_to_failed(
        self,
        case: Case,
        failure_reason: str,
        message: Optional[str] = None,
        event_type: Optional[EventType] = None,
        metadata: Optional[dict] = None,
    ) -> CaseEvent:
        """
        Convenience method to transition a case to FAILED status.

        Args:
            case: The case to mark as failed
            failure_reason: Description of what caused the failure
            message: Optional custom message (defaults to failure_reason)
            event_type: Specific event type (e.g., CAD_CHECK_FAILED)
            metadata: Optional structured data

        Returns:
            The created CaseEvent record
        """
        return self.transition(
            case=case,
            new_status=CaseStatus.FAILED,
            message=message or f"Case failed: {failure_reason}",
            event_type=event_type or EventType.ERROR,
            metadata=metadata,
            failure_reason=failure_reason,
        )

    def retry(self, case: Case, message: str = "Retrying case") -> CaseEvent:
        """
        Reset a failed case for retry.

        This creates a new event and increments the retry counter.
        The case status is reset to UPLOADED for a fresh start.

        Args:
            case: The failed case to retry
            message: Message describing the retry

        Returns:
            The created CaseEvent record
        """
        if case.get_status() != CaseStatus.FAILED:
            raise ValueError(f"Only failed cases can be retried. Current status: {case.status}")

        # Increment retry counter
        case.retry_count += 1

        # Clear failure reason
        case.failure_reason = None

        # Reset to uploaded
        return self.transition(
            case=case,
            new_status=CaseStatus.UPLOADED,
            message=message,
            event_type=EventType.RETRY_REQUESTED,
            metadata={"retry_count": case.retry_count},
        )

    def _record_event(
        self,
        case: Case,
        event_type: EventType,
        from_status: CaseStatus,
        to_status: CaseStatus,
        message: str,
        metadata_json: Optional[dict] = None,
    ) -> CaseEvent:
        """Create and return a new CaseEvent record."""
        event = CaseEvent(
            case_id=case.id,
            event_type=event_type.value,
            from_status=from_status.value,
            to_status=to_status.value,
            message=message,
            metadata_json=metadata_json,
        )
        self.db.add(event)
        self.db.flush()  # Get the ID without committing
        return event

    def get_event_history(self, case: Case) -> list[CaseEvent]:
        """
        Get the complete event history for a case.

        Args:
            case: The case to get history for

        Returns:
            List of CaseEvent objects in chronological order
        """
        return (
            self.db.query(CaseEvent)
            .filter(CaseEvent.case_id == case.id)
            .order_by(CaseEvent.created_at)
            .all()
        )

    def get_timeline(self, case: Case) -> list[dict]:
        """
        Get a formatted timeline of events for UI display.

        Args:
            case: The case to get timeline for

        Returns:
            List of dicts with timestamp, status, message
        """
        events = self.get_event_history(case)
        return [
            {
                "timestamp": event.created_at.isoformat(),
                "event_type": event.event_type,
                "from_status": event.from_status,
                "to_status": event.to_status,
                "message": event.message,
                "metadata": event.metadata_json,
            }
            for event in events
        ]


# Convenience function for use in endpoints
def create_state_machine(db: Session) -> CaseStateMachine:
    """Factory function to create a state machine instance."""
    return CaseStateMachine(db)
