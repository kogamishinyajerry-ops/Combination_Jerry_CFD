"""
Health check endpoint.

This module provides the health check endpoint for monitoring the API status.
"""

from fastapi import APIRouter
from pydantic import BaseModel

from configs.settings import get_settings

router = APIRouter()
settings = get_settings()


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    app_name: str
    version: str
    debug: bool


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Check API health status.

    Returns:
        HealthResponse with current API status
    """
    return HealthResponse(
        status="healthy",
        app_name=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
    )
