"""
Projects API endpoints.

This module provides endpoints for creating, listing, and managing projects.
"""

from typing import cast
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from core.storage.database import get_db
from core.domain.models import Project
from apps.api.schemas.project import (
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
    ProjectListResponse,
)

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    project_data: ProjectCreate,
    db: Session = Depends(get_db),
) -> Project:
    """
    Create a new project.

    Args:
        project_data: Project creation data
        db: Database session

    Returns:
        Created project

    Raises:
        HTTPException: If project name already exists
    """
    # Check for duplicate name
    existing = (
        db.query(Project).filter(Project.name == project_data.name).first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Project with name '{project_data.name}' already exists",
        )

    project = Project(
        name=project_data.name,
        description=project_data.description,
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    return project


@router.get("", response_model=ProjectListResponse)
async def list_projects(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> ProjectListResponse:
    """
    List all projects.

    Args:
        skip: Number of projects to skip
        limit: Maximum number of projects to return
        db: Database session

    Returns:
        List of projects
    """
    query = db.query(Project).order_by(Project.created_at.desc())
    total = query.count()
    projects = query.offset(skip).limit(limit).all()

    # Add case count to each project
    project_responses = []
    for project in projects:
        project_dict = ProjectResponse.model_validate(project).model_dump()
        project_dict["case_count"] = len(project.cases)
        project_responses.append(ProjectResponse(**project_dict))

    return ProjectListResponse(projects=project_responses, total=total)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: int,
    db: Session = Depends(get_db),
) -> Project:
    """
    Get a project by ID.

    Args:
        project_id: Project ID
        db: Database session

    Returns:
        Project details

    Raises:
        HTTPException: If project not found
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project {project_id} not found",
        )

    return project


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: int,
    project_data: ProjectUpdate,
    db: Session = Depends(get_db),
) -> Project:
    """
    Update a project.

    Args:
        project_id: Project ID
        project_data: Project update data
        db: Database session

    Returns:
        Updated project

    Raises:
        HTTPException: If project not found
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project {project_id} not found",
        )

    if project_data.name is not None:
        # Check for duplicate name
        existing = (
            db.query(Project)
            .filter(Project.name == project_data.name, Project.id != project_id)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Project with name '{project_data.name}' already exists",
            )
        project.name = project_data.name

    if project_data.description is not None:
        project.description = project_data.description

    db.commit()
    db.refresh(project)

    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
) -> None:
    """
    Delete a project.

    Args:
        project_id: Project ID
        db: Database session

    Raises:
        HTTPException: If project not found
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project {project_id} not found",
        )

    db.delete(project)
    db.commit()
