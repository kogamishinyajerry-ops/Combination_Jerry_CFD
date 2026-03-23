"""
Pydantic schemas for Project API.

These schemas define the request and response models for Project endpoints.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ProjectBase(BaseModel):
    """Base schema for Project."""

    name: str = Field(..., min_length=1, max_length=255, description="Project name")
    description: Optional[str] = Field(None, description="Project description")


class ProjectCreate(ProjectBase):
    """Schema for creating a new Project."""

    pass


class ProjectUpdate(BaseModel):
    """Schema for updating a Project."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None


class ProjectResponse(ProjectBase):
    """Schema for Project response."""

    id: int
    created_at: datetime
    updated_at: datetime
    case_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class ProjectListResponse(BaseModel):
    """Schema for a list of projects."""

    projects: list[ProjectResponse]
    total: int
