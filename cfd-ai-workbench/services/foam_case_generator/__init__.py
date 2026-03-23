"""OpenFOAM Case Generator package exports."""

from .schemas import (
    CaseGenerationConfig,
    CaseGenerationResult,
    CaseWriteContext,
    DirectoryWriteResult,
    FieldFileSpec,
    FieldWriterRegistry,
    FileWriteResult,
    SolverReadiness,
    WriteStatus,
    WriterCapability,
)
from .service import FoamCaseGeneratorService

__all__ = [
    "CaseGenerationConfig",
    "CaseGenerationResult",
    "CaseWriteContext",
    "DirectoryWriteResult",
    "FieldFileSpec",
    "FieldWriterRegistry",
    "FileWriteResult",
    "FoamCaseGeneratorService",
    "SolverReadiness",
    "WriteStatus",
    "WriterCapability",
]
