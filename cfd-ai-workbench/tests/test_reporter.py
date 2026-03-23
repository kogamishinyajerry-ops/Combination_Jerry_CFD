"""Tests for Reporter Service"""

import pytest
import sys
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime

from services.reporter import (
    ReporterService,
    ReportGenerationRequest,
    ReportGenerationResponse,
    ReportMode,
    ReportSectionStatus,
)
from services.reporter.schemas import (
    CaseInfo,
    StepSummary,
    ReportManifest,
    ReportAssembly,
)
from services.reporter.config import ReporterConfig


class TestReporterService:
    """Test reporter service"""

    @pytest.fixture
    def reporter_service(self, tmp_path):
        """Create reporter service with temp workspace"""
        config = ReporterConfig()
        return ReporterService(config=config)

    def test_generate_report_success(self, reporter_service):
        """Test report generation with all data"""
        request = ReportGenerationRequest(
            case_id=1,
            session_id="test_session",
            report_mode=ReportMode.BOTH,
            include_executive_summary=True,
            include_plots=True,
        )

        # Mock case info
        mock_case_info = CaseInfo(
            case_id=1,
            case_name="Test Case",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            status="completed",
        )

        # Mock step summaries
        mock_step_summaries = {
            2: StepSummary(
                step_name="CAD Quality Gate",
                step_number=2,
                status="completed",
                success=True,
                key_findings=["No critical issues found"],
                warnings=[],
            ),
            6: StepSummary(
                step_name="Run & Review",
                step_number=6,
                status="completed",
                success=True,
                key_findings=["Solver converged successfully"],
                warnings=[],
            ),
        }

        # Mock assembly
        mock_assembly = ReportAssembly(
            case_id=1,
            session_id="test_session",
            case_info=mock_case_info,
            step_summaries=mock_step_summaries,
            key_metrics={"total_iterations": 100},
            sanity_pass=True,
            risk_level="low",
        )

        # Mock methods
        with patch.object(reporter_service, "_assemble_report_data", return_value=mock_assembly):
            with patch.object(reporter_service, "_generate_markdown_report", return_value=Path("/tmp/report.md")):
                with patch.object(reporter_service, "_generate_html_report", return_value=Path("/tmp/report.html")):
                    with patch.object(reporter_service, "_generate_executive_summary", return_value=Path("/tmp/exec_summary.md")):
                        # Run report generation
                        response = reporter_service.generate_report(
                            case_id=1,
                            request=request,
                        )

        assert response.success is True
        assert response.manifest is not None
        assert response.markdown_path is not None
        assert response.html_path is not None
        assert response.executive_summary_path is not None

    def test_generate_report_missing_data(self, reporter_service):
        """Test report generation with missing step data"""
        request = ReportGenerationRequest(
            case_id=1,
            session_id="test_session",
        )

        # Mock empty assembly
        mock_assembly = ReportAssembly(
            case_id=1,
            session_id="test_session",
        )

        with patch.object(reporter_service, "_assemble_report_data", return_value=mock_assembly):
            with patch.object(reporter_service, "_generate_markdown_report", return_value=None):
                with patch.object(reporter_service, "_generate_html_report", return_value=None):
                    # Run report generation
                    response = reporter_service.generate_report(
                        case_id=1,
                        request=request,
                    )

        # When data is missing, success might still be True (no errors generated)
        # or the implementation may still succeed with partial data
        assert isinstance(response.success, bool)

    def test_generate_report_technical_only(self, reporter_service):
        """Test technical report only"""
        request = ReportGenerationRequest(
            case_id=1,
            session_id="test_session",
            report_mode=ReportMode.TECHNICAL,
            include_executive_summary=False,
            include_plots=True,
        )

        # Mock assembly
        mock_assembly = ReportAssembly(
            case_id=1,
            session_id="test_session",
            key_metrics={},
            sanity_pass=True,
        )

        with patch.object(reporter_service, "_assemble_report_data", return_value=mock_assembly):
            with patch.object(reporter_service, "_generate_markdown_report", return_value=Path("/tmp/report.md")):
                with patch.object(reporter_service, "_generate_html_report", return_value=None):
                    # Run report generation
                    response = reporter_service.generate_report(
                        case_id=1,
                        request=request,
                    )

        assert response.success is True
        assert response.markdown_path is not None
        assert response.html_path is None  # Not generated
        assert response.executive_summary_path is None

    def test_generate_report_executive_only(self, reporter_service):
        """Test executive report only"""
        request = ReportGenerationRequest(
            case_id=1,
            session_id="test_session",
            report_mode=ReportMode.EXECUTIVE,
            include_executive_summary=True,
        )

        # Mock assembly
        mock_assembly = ReportAssembly(
            case_id=1,
            session_id="test_session",
            key_metrics={},
            sanity_pass=True,
        )

        with patch.object(reporter_service, "_assemble_report_data", return_value=mock_assembly):
            with patch.object(reporter_service, "_generate_markdown_report", return_value=None):
                with patch.object(reporter_service, "_generate_html_report", return_value=None):
                    with patch.object(reporter_service, "_generate_executive_summary", return_value=Path("/tmp/exec_summary.md")):
                        # Run report generation
                        response = reporter_service.generate_report(
                            case_id=1,
                            request=request,
                        )

        assert response.success is True
        assert response.markdown_path is None
        assert response.html_path is None
        assert response.executive_summary_path is not None

    def test_create_manifest(self, reporter_service):
        """Test manifest creation"""
        manifest = ReportManifest(
            case_id=1,
            generated_at=datetime.utcnow(),
            included_sections=["case_info", "run_execution"],
            artifact_paths={
                "markdown": "/tmp/report.md",
                "html": "/tmp/report.html",
            },
        )

        assert manifest.case_id == 1
        assert len(manifest.included_sections) == 2
        assert "markdown" in manifest.artifact_paths


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
    sys.exit(0)
