"""SQLAlchemy ORM models for the Step 1 skeleton."""

from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from .enums import ArtifactStatus, ArtifactType, CaseStatus, EventType


class Base(DeclarativeBase):
    """Base class for all ORM models."""


class Project(Base):
    """
    A Project is a container for related CFD cases.

    Projects help organize multiple cases that share a common goal,
    e.g., "External Flow Analysis - Wing Design" or "Internal Flow - Valve Optimization".
    """
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    cases: Mapped[list["Case"]] = relationship(
        "Case", back_populates="project", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Project(id={self.id}, name='{self.name}')>"


class Case(Base):
    """
    A Case represents a single CFD analysis workflow.

    Each case goes through a state machine from upload to completion,
    tracking all artifacts and events along the way.
    """
    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default=CaseStatus.UPLOADED.value
    )

    # Input file information
    input_file_name: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    input_file_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    # Workspace location for this case's artifacts
    workspace_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    # Failure tracking
    failure_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Simulation parameters (for future use)
    simulation_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    solver: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Metadata (flexible JSON storage for extension)
    metadata_json: Mapped[Optional[dict]] = mapped_column("metadata", JSON, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="cases")
    artifacts: Mapped[list["Artifact"]] = relationship(
        "Artifact", back_populates="case", cascade="all, delete-orphan"
    )
    events: Mapped[list["CaseEvent"]] = relationship(
        "CaseEvent", back_populates="case", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Case(id={self.id}, name='{self.name}', status='{self.status}')>"

    def get_status(self) -> CaseStatus:
        """Get the current status as an enum."""
        return CaseStatus(self.status)

    def set_status(self, status: CaseStatus) -> None:
        """Set the current status from an enum."""
        self.status = status.value

class Artifact(Base):
    """
    An Artifact represents any file or output associated with a case.

    Artifacts include:
    - Input CAD files
    - Quality reports
    - Healed geometry
    - Mesh files
    - OpenFOAM case directories
    - Result files
    - Visualizations
    - Reports
    """
    __tablename__ = "artifacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.id"), nullable=False, index=True
    )
    artifact_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default=ArtifactStatus.PENDING.value
    )

    # The path is relative to the case workspace
    relative_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    # Additional fields for direct file access (absolute paths)
    file_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    metadata_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    # Flexible metadata for different artifact types
    # Example: for mesh artifacts -> {cell_count: 1000000, quality: 0.8}
    metadata_json: Mapped[Optional[dict]] = mapped_column("metadata", JSON, nullable=True)

    # File size in bytes (optional)
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )

    # Relationships
    case: Mapped["Case"] = relationship("Case", back_populates="artifacts")

    def __repr__(self) -> str:
        return f"<Artifact(id={self.id}, type='{self.artifact_type}', path='{self.relative_path}')>"

    def get_artifact_type(self) -> ArtifactType:
        """Get the artifact type as an enum."""
        return ArtifactType(self.artifact_type)

    def get_status(self) -> ArtifactStatus:
        """Get the artifact status as an enum."""
        return ArtifactStatus(self.status)


class CaseEvent(Base):
    """
    A CaseEvent records any state transition or significant event.

    This provides a complete audit trail for each case, enabling:
    - Timeline visualization
    - Debugging failed workflows
    - Recovery and retry logic
    """
    __tablename__ = "case_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.id"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)

    # State transition tracking
    from_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    to_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Human-readable message
    message: Mapped[str] = mapped_column(Text, nullable=False)

    # Additional structured data
    metadata_json: Mapped[Optional[dict]] = mapped_column("metadata", JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )

    # Relationships
    case: Mapped["Case"] = relationship("Case", back_populates="events")

    def __repr__(self) -> str:
        return f"<CaseEvent(id={self.id}, type='{self.event_type}', message='{self.message[:50]}...')>"

    def get_event_type(self) -> EventType:
        """Get the event type as an enum."""
        return EventType(self.event_type)
