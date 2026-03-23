"""Configuration for OpenFOAM Case Generator"""

from typing import Optional, Dict, Any, List
from pathlib import Path
from pydantic import BaseModel, Field
from enum import Enum


class WriteMode(str, Enum):
    """File write mode"""
    OVERWRITE = "overwrite"
    SKIP = "skip"
    BACKUP = "backup"


class CaseGeneratorConfig(BaseModel):
    """
    Configuration for OpenFOAM case generation.

    v1 scope:
    - simpleFoam steady-state cases
    - kEpsilon turbulence model
    - Basic boundary conditions
    """
    # File handling
    write_mode: WriteMode = Field(default=WriteMode.SKIP)
    create_backup: bool = Field(default=True)
    backup_suffix: str = Field(default=".bak")

    # Output options
    include_comments: bool = Field(default=True)
    include_header: bool = Field(default=True)
    compression_level: Optional[int] = Field(default=None)  # For OpenFOAM compression

    # Mesh handling
    copy_mesh_files: bool = Field(default=True)
    validate_mesh: bool = Field(default=True)

    # Parallel options
    generate_decompose_par: bool = Field(default=False)
    number_of_subdomains: int = Field(default=4, ge=1)

    # Verbose output
    verbose_output: bool = Field(default=False)
    dry_run: bool = Field(default=False)

    # v1 limitations
    enable_reserved_features: bool = Field(default=False, description="Enable pimpleFoam/transient features (not recommended in v1)")

    class Config:
        use_enum_values = True


class WriterConfig(BaseModel):
    """Base configuration for writers"""
    output_directory: str
    file_permissions: str = Field(default="644")
    line_ending: str = Field(default="\n")


class FieldWriterConfig(WriterConfig):
    """Configuration for field file writers (0/ directory)"""
    location: str = Field(default="0")
    uniform_value_format: str = Field(default="uniform {value}")
    vector_format: str = Field(default="({x} {y} {z})")


class SystemWriterConfig(WriterConfig):
    """Configuration for system file writers"""
    application: str = Field(default="simpleFoam")
    start_from: str = Field(default="latestTime")


class ConstantWriterConfig(WriterConfig):
    """Configuration for constant file writers"""
    transport_model: str = Field(default="Newtonian")
    turbulence_simulation_type: str = Field(default="RAS")


class BoundaryConfig(BaseModel):
    """Configuration for boundary condition handling"""
    default_wall_type: str = Field(default="wall")
    default_inlet_type: str = Field(default="patch")
    default_outlet_type: str = Field(default="patch")

    # Wall function settings
    use_wall_functions: bool = Field(default=True)
    low_re_wall_treatment: bool = Field(default=False)

    # Default values
    default_inlet_velocity: float = Field(default=10.0)
    default_outlet_pressure: float = Field(default=0.0)


class TemplateDefaults(BaseModel):
    """Default values from templates"""
    physical_properties: Dict[str, Any] = Field(default_factory=dict)
    boundary_conditions: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    numerical_settings: Dict[str, Any] = Field(default_factory=dict)
    runtime_settings: Dict[str, Any] = Field(default_factory=dict)


def get_default_generator_config() -> CaseGeneratorConfig:
    """Get default case generator configuration"""
    return CaseGeneratorConfig()


def get_writer_config(writer_type: str) -> WriterConfig:
    """Get configuration for a specific writer type"""
    configs = {
        "field": FieldWriterConfig(output_directory="0"),
        "system": SystemWriterConfig(output_directory="system"),
        "constant": ConstantWriterConfig(output_directory="constant"),
    }
    return configs.get(writer_type, WriterConfig(output_directory="unknown"))


class SolverCapability:
    """Defines capabilities and limitations of solvers"""

    SIMPLE_FOAM = {
        "supported": True,
        "temporal_modes": ["steady"],
        "turbulence_models": ["kEpsilon"],
        "reserved_turbulence_models": ["kOmegaSST", "laminar", "SpalartAllmaras"],
        "required_fields": ["U", "p", "k", "epsilon", "nut"],
        "optional_fields": [],
        "notes": [
            "v1 primary solver",
            "Steady-state, incompressible",
            "SIMPLE algorithm for pressure-velocity coupling",
        ],
    }

    PIMPLE_FOAM = {
        "supported": False,
        "temporal_modes": ["transient"],
        "turbulence_models": ["kEpsilon", "kOmegaSST", "SpalartAllmaras"],
        "required_fields": ["U", "p", "k", "epsilon", "nut"],
        "optional_fields": [],
        "notes": [
            "Reserved in v1",
            "Transient, incompressible",
            "PISO/PIMPLE algorithm",
            "TODO: Implement pimpleFoam support",
        ],
    }

    @classmethod
    def get_capability(cls, solver: str) -> Dict[str, Any]:
        """Get capability definition for a solver"""
        return getattr(cls, solver.upper().replace(".", "_"), {})

    @classmethod
    def is_supported(cls, solver: str) -> bool:
        """Check if solver is supported in v1"""
        capability = cls.get_capability(solver)
        return capability.get("supported", False)

    @classmethod
    def get_required_fields(cls, solver: str, turbulence: str) -> List[str]:
        """Get required field files for a solver/turbulence combination"""
        capability = cls.get_capability(solver)
        fields = capability.get("required_fields", ["U", "p"]).copy()

        # Add turbulence-specific fields
        if turbulence == "kEpsilon":
            fields.extend(["k", "epsilon", "nut"])
        elif turbulence == "kOmegaSST":
            fields.extend(["k", "omega", "nut"])
        elif turbulence == "SpalartAllmaras":
            fields.extend(["nuTilda", "nut"])

        return list(set(fields))


class ValidationConfig(BaseModel):
    """Configuration for case validation"""
    check_required_files: bool = Field(default=True)
    check_boundary_completeness: bool = Field(default=True)
    check_mesh_compatibility: bool = Field(default=True)
    warn_on_unresolved: bool = Field(default=True)
    fail_on_missing_inputs: bool = Field(default=False)

    # Validation thresholds
    min_mesh_quality: float = Field(default=0.1)
    max_non_orthogonality: float = Field(default=70.0)
    max_aspect_ratio: float = Field(default=1000.0)
