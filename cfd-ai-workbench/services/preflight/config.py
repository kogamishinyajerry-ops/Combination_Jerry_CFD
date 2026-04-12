"""Configuration models for preflight validation."""

from __future__ import annotations

from pydantic import BaseModel, Field


class PreflightConfig(BaseModel):
    """Configuration for the runtime preflight service."""

    required_case_files: list[str] = Field(
        default_factory=lambda: [
            "system/controlDict",
            "system/fvSchemes",
            "system/fvSolution",
            "constant/transportProperties",
            "0/U",
            "0/p",
        ]
    )
    allow_missing_physics_plan: bool = False
    allow_missing_case_manifest: bool = False
    allow_case_generated_status: bool = True
