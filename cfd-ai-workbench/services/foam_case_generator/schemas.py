"""OpenFOAM Case Generator Schemas"""

from typing import Dict, Any, List, Optional, Set
from pathlib import Path
from enum import Enum
from pydantic import BaseModel, Field


class WriteStatus(str, Enum):
    """Status of file write operation"""
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


class FileWriteResult(BaseModel):
    """Result of writing a single file"""
    file_path: str
    status: WriteStatus
    content_preview: Optional[str] = None
    error_message: Optional[str] = None
    file_size_bytes: Optional[int] = None


class DirectoryWriteResult(BaseModel):
    """Result of writing a directory"""
    directory: str
    file_results: List[FileWriteResult] = Field(default_factory=list)
    total_files: int = 0
    successful: int = 0
    failed: int = 0
    skipped: int = 0


class CaseGenerationResult(BaseModel):
    """Complete result of case generation"""
    case_id: int
    case_directory: str
    status: WriteStatus
    directories: Dict[str, DirectoryWriteResult] = Field(default_factory=dict)
    total_files_written: int = 0
    successful_files: int = 0
    failed_files: int = 0
    warnings: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    generation_duration_seconds: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SolverReadiness(BaseModel):
    """Assessment of solver readiness for case execution"""
    solver_ready: bool
    missing_required_files: List[str] = Field(default_factory=list)
    missing_boundary_conditions: List[str] = Field(default_factory=list)
    missing_field_files: List[str] = Field(default_factory=list)
    configuration_warnings: List[str] = Field(default_factory=list)
    mesh_compatibility_issues: List[str] = Field(default_factory=list)
    can_run_with_warnings: bool = False
    recommendation: str = ""


class FieldFileSpec(BaseModel):
    """Specification for a field file (0/ directory)"""
    field_name: str
    field_class: str  # volVectorField, volScalarField, etc.
    location: str = "0"
    dimensions: List[int] = Field(default_factory=list)
    internal_field: Any = None  # uniform 0, etc.
    boundary_field: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    notes: Optional[str] = None


class TemplateVariable(BaseModel):
    """Variable for template substitution"""
    name: str
    value: Any
    description: Optional[str] = None


class CaseWriteContext(BaseModel):
    """Context passed to writers during case generation"""
    case_id: int
    case_directory: Path
    case_plan: Dict[str, Any]  # The CasePlan from case_planner
    mesh_readiness: Dict[str, Any]
    patch_map: Dict[str, Any]
    solver_readiness: Optional[SolverReadiness] = None
    template_variables: Dict[str, Any] = Field(default_factory=dict)
    write_options: Dict[str, Any] = Field(default_factory=dict)


class WriterCapability(BaseModel):
    """Capability description for a writer"""
    writer_name: str
    supported_solvers: Set[str] = Field(default_factory=set)
    supported_case_types: Set[str] = Field(default_factory=set)
    required_inputs: List[str] = Field(default_factory=list)
    optional_inputs: List[str] = Field(default_factory=list)
    output_directory: str


class FieldWriterRegistry(BaseModel):
    """Registry of available field writers"""
    velocity_writers: List[str] = Field(default_factory=list)
    pressure_writers: List[str] = Field(default_factory=list)
    turbulence_writers: List[str] = Field(default_factory=list)
    transport_writers: List[str] = Field(default_factory=list)


class CaseGenerationConfig(BaseModel):
    """Configuration for case generation"""
    overwrite_existing: bool = False
    create_backup: bool = True
    validate_mesh: bool = True
    generate_decompose_par: bool = False  # For parallel runs
    compression_level: Optional[str] = None  # For OpenFOAM file compression
    include_comments: bool = True
    verbose_output: bool = False
