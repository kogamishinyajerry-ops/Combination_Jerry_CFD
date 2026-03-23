"""
Pydantic schemas for Case API.

These schemas define the request and response models for Case endpoints.
"""

from datetime import datetime
from typing import Optional, Any

from pydantic import BaseModel, ConfigDict, Field


class CaseBase(BaseModel):
    """Base schema for Case."""

    name: str = Field(..., min_length=1, max_length=255, description="Case name")
    project_id: int = Field(..., description="Project ID")


class CaseCreate(CaseBase):
    """Schema for creating a new Case."""

    simulation_type: Optional[str] = Field(None, description="Simulation type")
    solver: Optional[str] = Field(None, description="Solver name")


class CaseUpload(BaseModel):
    """Schema for uploading a CAD file and creating a case."""

    name: str = Field(..., min_length=1, max_length=255, description="Case name")
    project_id: int = Field(..., description="Project ID")
    simulation_type: Optional[str] = Field(None, description="Simulation type (e.g., external_flow, internal_flow)")
    solver: Optional[str] = Field(None, description="Solver (e.g., simpleFoam, pimpleFoam)")


class CaseResponse(CaseBase):
    """Schema for Case response."""

    id: int
    status: str
    input_file_name: Optional[str] = None
    input_file_path: Optional[str] = None
    workspace_path: Optional[str] = None
    failure_reason: Optional[str] = None
    retry_count: int = 0
    simulation_type: Optional[str] = None
    solver: Optional[str] = None
    metadata: Optional[dict[str, Any]] = Field(default=None, alias="metadata_json")
    created_at: datetime
    updated_at: datetime
    project_name: Optional[str] = None  # Joined from Project

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class CaseListResponse(BaseModel):
    """Schema for a list of cases."""

    cases: list[CaseResponse]
    total: int


class CaseDetailResponse(CaseResponse):
    """Schema for detailed Case response including timeline."""

    timeline: list[dict] = []
    artifacts: list[dict] = []


class CaseStatusUpdate(BaseModel):
    """Schema for manual status update (admin use)."""

    status: str = Field(..., description="New status")
    message: str = Field(..., description="Reason for status change")


class ArtifactResponse(BaseModel):
    """Schema for Artifact response."""

    id: int
    artifact_type: str
    relative_path: str
    size_bytes: Optional[int] = None
    metadata: Optional[dict[str, Any]] = Field(default=None, alias="metadata_json")
    created_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class CaseEventResponse(BaseModel):
    """Schema for CaseEvent response."""

    id: int
    event_type: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    message: str
    metadata: Optional[dict[str, Any]] = Field(default=None, alias="metadata_json")
    created_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
