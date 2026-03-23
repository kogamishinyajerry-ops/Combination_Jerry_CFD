"""Quality check API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from apps.api.schemas.quality import (
    QualityIssueRow,
    QualityIssuesResponse,
    QualitySummaryResponse,
)
from core.storage.database import get_db
from core.domain.models import Case
from services.cad_quality_gate import CadQualityGateService
from services.cad_quality_gate.schemas import QualityReport

router = APIRouter(prefix="/quality", tags=["quality"])


@router.post("/cases/{case_id}/check", response_model=QualityReport)
async def run_quality_check(
    case_id: int,
    db: Session = Depends(get_db),
):
    """
    Run CAD quality check on a case.

    This will:
    1. Load the CAD file
    2. Run all quality detectors
    3. Generate a quality report
    4. Save the report as an artifact
    5. Update the case status to cad_checked

    Args:
        case_id: ID of the case to check
        db: Database session

    Returns:
        Complete quality report

    Raises:
        HTTPException: If case not found or check fails
    """
    # Verify case exists
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found",
        )

    # Verify case has input file
    if not case.input_file_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Case {case_id} has no input file",
        )

    try:
        service = CadQualityGateService(db)
        report = service.run_quality_check(case_id)
        return report

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except RuntimeError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/cases/{case_id}/report", response_model=QualityReport)
async def get_quality_report(
    case_id: int,
    db: Session = Depends(get_db),
):
    """
    Get the latest quality report for a case.

    Args:
        case_id: ID of the case
        db: Database session

    Returns:
        Quality report

    Raises:
        HTTPException: If case or report not found
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found",
        )

    report_path = CadQualityGateService.get_report_paths(case.project_id, case.id)["quality_report"]
    if not report_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No quality report found for case {case_id}. "
                  f"Run quality check first.",
        )

    try:
        return CadQualityGateService.load_report(case.project_id, case.id)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load quality report: {str(e)}",
        )


@router.get("/cases/{case_id}/report/summary", response_model=QualitySummaryResponse)
async def get_quality_summary(
    case_id: int,
    db: Session = Depends(get_db),
):
    """
    Get a simplified quality summary for a case.

    Useful for UI display without loading the full report.

    Args:
        case_id: ID of the case
        db: Database session

    Returns:
        Simplified summary with key metrics
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found",
        )

    # Try to get from artifact metadata first
    from core.domain.models import Artifact
    from core.domain.enums import ArtifactType

    artifact = (
        db.query(Artifact)
        .filter(
            Artifact.case_id == case_id,
            Artifact.artifact_type == ArtifactType.QUALITY_REPORT.value,
        )
        .order_by(Artifact.created_at.desc())
        .first()
    )

    if artifact and artifact.metadata_json:
        return QualitySummaryResponse(
            case_id=case_id,
            has_report=True,
            created_at=artifact.created_at,
            **artifact.metadata_json,
        )

    report_path = CadQualityGateService.get_report_paths(case.project_id, case.id)["quality_report"]
    if report_path.exists():
        try:
            report = CadQualityGateService.load_report(case.project_id, case.id)
            return QualitySummaryResponse(
                case_id=case_id,
                has_report=True,
                created_at=report.analyzed_at,
                total_issues=report.summary.total_issues,
                issue_count=len(report.issues),
                readiness=report.summary.readiness,
                gate_passed=report.gate_passed,
                issues_path="cad/issues.json",
                topology_refs_path="cad/topology_refs.json",
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to load quality summary: {exc}",
            )

    return QualitySummaryResponse(
        case_id=case_id,
        has_report=False,
        message="No quality report available",
    )


@router.get("/cases/{case_id}/report/issues", response_model=QualityIssuesResponse)
async def get_quality_issues(
    case_id: int,
    db: Session = Depends(get_db),
) -> QualityIssuesResponse:
    """Return the flattened quality issues list for UI tables."""
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found",
        )

    report_path = CadQualityGateService.get_report_paths(case.project_id, case.id)["quality_report"]
    if not report_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No quality report found for case {case_id}. Run quality check first.",
        )

    try:
        issues = CadQualityGateService.load_issues(case.project_id, case.id)
        rows = [
            QualityIssueRow(
                issue_id=issue["issue_id"],
                issue_type=issue["issue_type"],
                severity=issue["severity"],
                detector_name=issue["detector_name"],
                message=issue["message"],
                recommendation=issue.get("recommendation"),
                metrics=issue.get("metrics"),
            )
            for issue in issues
        ]
        return QualityIssuesResponse(case_id=case_id, total=len(rows), issues=rows)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load quality issues: {exc}",
        )
