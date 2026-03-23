"""Runner Configuration"""

from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class OpenFOAMEnvironment(BaseModel):
    """OpenFOAM environment configuration"""

    # Installation type
    installation_type: str = Field(
        default="wsl",
        description="Installation type: wsl, linux, docker"
    )

    # OpenFOAM version (P2-M3A)
    openfoam_version: Optional[str] = Field(
        default=None,
        description="OpenFOAM version (e.g., 1912, 2006, 2406)"
    )

    # Bashrc path (P2-M3A)
    bashrc_path: Optional[str] = Field(
        default=None,
        description="Path to OpenFOAM bashrc file"
    )
    
    # WSL specific
    wsl_distribution: str = Field(
        default="Ubuntu-22.04",
        description="WSL distribution name"
    )
    
    # OpenFOAM paths
    foam_inst_dir: str = Field(
        default="/usr/share/openfoam",
        description="FOAM_INST_DIR path"
    )
    
    bashrc_path: str = Field(
        default="/usr/share/openfoam/etc/bashrc",
        description="Path to OpenFOAM bashrc"
    )
    
    # Commands
    checkmesh_command: str = Field(default="checkMesh")
    simplefoam_command: str = Field(default="simpleFoam")
    pimplefoam_command: str = Field(default="pimpleFoam")
    
    class Config:
        env_prefix = "FOAM_"


class RunnerConfig(BaseModel):
    """Runner service configuration"""
    
    # OpenFOAM environment
    openfoam: OpenFOAMEnvironment = Field(default_factory=OpenFOAMEnvironment)
    
    # Default timeouts
    default_checkmesh_timeout: int = Field(default=300, ge=10)
    default_solver_timeout: int = Field(default=3600, ge=60)
    
    # Retry settings
    max_auto_retry: int = Field(default=1, ge=0, le=3)
    
    # Artifacts
    artifact_base_path: str = Field(
        default="workspace/artifacts",
        description="Base path for storing run artifacts"
    )
    
    # Working directory
    temp_run_dir: Optional[str] = Field(
        default=None,
        description="Temporary directory for run execution"
    )
    
    @property
    def artifact_base(self) -> Path:
        return Path(self.artifact_base_path)
