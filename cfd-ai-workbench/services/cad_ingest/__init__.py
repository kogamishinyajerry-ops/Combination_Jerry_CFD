"""CAD ingestion service.

This service handles the initial processing of uploaded CAD files.
Step 1: Placeholder implementation.
"""

from pathlib import Path
from typing import Optional
from sqlalchemy.orm import Session

from core.domain.models import Case, Artifact
from core.domain.enums import ArtifactType
from core.storage.paths import get_path_manager
from core.utils.logging import get_logger

logger = get_logger(__name__)


class CadIngestService:
    """Service for ingesting CAD files."""

    def __init__(self, db: Session):
        self.db = db
        self.path_manager = get_path_manager()

    def process_upload(self, case_id: int, file_path: Path) -> Artifact:
        """
        Process an uploaded CAD file.

        Step 1: Simply record the file as an artifact.
        Future: Parse geometry, extract metadata.

        Args:
            case_id: The case ID
            file_path: Path to the uploaded file

        Returns:
            Created artifact record
        """
        # TODO: Step 2 - Implement CAD parsing
        logger.info(f"Processing CAD file for case {case_id}: {file_path}")

        case = self.db.query(Case).filter(Case.id == case_id).first()
        if not case:
            raise ValueError(f"Case {case_id} not found")

        # For Step 1, just record that we received the file
        # The actual file was already saved by the upload endpoint

        logger.info(f"CAD ingestion complete for case {case_id}")
        return case.artifacts[0] if case.artifacts else None
