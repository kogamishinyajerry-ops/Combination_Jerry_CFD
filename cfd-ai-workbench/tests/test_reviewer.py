"""Tests for Reviewer/Corrector Service"""

from __future__ import annotations

import pytest
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock, patch

from services.reviewer_corrector import (
    ReviewerCorrectorService,
    LogClassifier,
    ErrorType,
    PatchType,
    RetryableStatus,
)
from services.reviewer_corrector.schemas import (
    ReviewReport,
    RetryDecision,
    PatchRecord,
    FinalRunOutcome,
)


@pytest.fixture
def sample_mesh_error_log():
    """Sample log with mesh quality error"""
    return """checkMesh output:
    Mesh non-orthogonality Max: 75.5
    Max skewness = 2.5
    Highly non-orthogonal cells detected
    """


@pytest.fixture
def sample_boundary_error_log():
    """Sample log with boundary condition error"""
    return """--> FOAM FATAL IO ERROR:
    Cannot find patchEntry for patch inlet
    unknown patch outlet in boundary field
    """


@pytest.fixture
def sample_dictionary_error_log():
    """Sample log with dictionary syntax error"""
    return """--> FOAM FATAL IO ERROR:
    parse error
    expected ';', found '}'
    malformed dictionary in constant/polyMesh/boundary
    """


@pytest.fixture
def sample_numerical_error_log():
    """Sample log with numerical instability"""
    return """Floating point exception
    SIGFPE
    residual NaN detected in Ux
    """


@pytest.fixture
def sample_success_log():
    """Sample successful run log"""
    return """Starting simpleFoam
    Create mesh
    SIMPLE iteration 1
    solving for Ux, Initial residual = 0.01
    SIMPLE iteration 2
    solving for Ux, Initial residual = 0.001
    End
    ExecutionTime = 10.5 s
    """


class TestLogClassifier:
    """Test LogClassifier"""

    def test_init(self):
        """Test classifier initialization"""
        classifier = LogClassifier()
        assert classifier is not None

    def test_classify_mesh_error(self, sample_mesh_error_log):
        """Test classification of mesh quality error"""
        classifier = LogClassifier()
        report = classifier.classify(
            log_content=sample_mesh_error_log,
            case_id=1,
            session_id="test_session",
        )

        assert report.primary_error_type == ErrorType.MESH_QUALITY_ISSUE
        assert report.retryable == RetryableStatus.NO
        assert report.confidence >= 0.8
        assert len(report.evidence_lines) > 0

    def test_classify_boundary_error(self, sample_boundary_error_log):
        """Test classification of boundary condition error"""
        classifier = LogClassifier()
        report = classifier.classify(
            log_content=sample_boundary_error_log,
            case_id=1,
            session_id="test_session",
        )

        assert report.primary_error_type == ErrorType.BOUNDARY_CONDITION_ISSUE
        assert report.retryable == RetryableStatus.YES
        assert PatchType.BOUNDARY_PATCH in report.recommended_patch_types

    def test_classify_dictionary_error(self, sample_dictionary_error_log):
        """Test classification of dictionary syntax error"""
        classifier = LogClassifier()
        report = classifier.classify(
            log_content=sample_dictionary_error_log,
            case_id=1,
            session_id="test_session",
        )

        assert report.primary_error_type == ErrorType.DICTIONARY_SYNTAX_ISSUE
        assert report.retryable == RetryableStatus.YES
        assert PatchType.DICTIONARY_PATCH in report.recommended_patch_types

    def test_classify_numerical_error(self, sample_numerical_error_log):
        """Test classification of numerical instability"""
        classifier = LogClassifier()
        report = classifier.classify(
            log_content=sample_numerical_error_log,
            case_id=1,
            session_id="test_session",
        )

        assert report.primary_error_type == ErrorType.NUMERICAL_INSTABILITY
        assert report.retryable == RetryableStatus.NO

    def test_classify_success(self, sample_success_log):
        """Test classification of successful run"""
        classifier = LogClassifier()
        report = classifier.classify(
            log_content=sample_success_log,
            case_id=1,
            session_id="test_session",
        )

        assert report.primary_error_type == ErrorType.UNKNOWN
        assert len(report.evidence_lines) == 0

    def test_secondary_error_types(self):
        """Test detection of secondary error types"""
        classifier = LogClassifier()
        mixed_log = """Cannot find patchEntry for patch inlet
        parse error in dictionary
        """

        report = classifier.classify(
            log_content=mixed_log,
            case_id=1,
            session_id="test_session",
        )

        # Should have primary and secondary error types
        assert len(report.secondary_error_types) >= 1


class TestReviewerCorrectorService:
    """Test ReviewerCorrectorService"""

    @pytest.fixture
    def service(self):
        """Create a service instance"""
        return ReviewerCorrectorService(max_retry=1)

    def test_init(self, service):
        """Test service initialization"""
        assert service.max_retry == 1
        assert service.classifier is not None
        assert service._review_reports == {}
        assert service._retry_decisions == {}
        assert service._patch_records == {}

    def test_review_mesh_error(self, service, sample_mesh_error_log):
        """Test reviewing a mesh error"""
        report = service.review(
            case_id=1,
            session_id="test_session",
            run_log=sample_mesh_error_log,
        )

        assert report.case_id == 1
        assert report.session_id == "test_session"
        assert report.primary_error_type == ErrorType.MESH_QUALITY_ISSUE
        assert "test_session" in service._review_reports

    def test_review_boundary_error(self, service, sample_boundary_error_log):
        """Test reviewing a boundary error"""
        report = service.review(
            case_id=1,
            session_id="test_session",
            run_log=sample_boundary_error_log,
        )

        assert report.primary_error_type == ErrorType.BOUNDARY_CONDITION_ISSUE
        assert report.retryable == RetryableStatus.YES

    def test_decide_retry_with_retryable_error(self, service, sample_boundary_error_log):
        """Test retry decision for retryable error"""
        report = service.review(
            case_id=1,
            session_id="test_session",
            run_log=sample_boundary_error_log,
        )

        decision = service.decide_retry(
            case_id=1,
            session_id="test_session",
            review_report=report,
            retry_count=0,
        )

        assert decision.should_retry is True
        assert decision.retry_count == 0
        assert decision.retries_remaining == 1
        assert len(decision.patch_types) > 0

    def test_decide_retry_with_non_retryable_error(self, service, sample_mesh_error_log):
        """Test retry decision for non-retryable error"""
        report = service.review(
            case_id=1,
            session_id="test_session",
            run_log=sample_mesh_error_log,
        )

        decision = service.decide_retry(
            case_id=1,
            session_id="test_session",
            review_report=report,
            retry_count=0,
        )

        assert decision.should_retry is False
        assert "not retryable" in decision.reason.lower()

    def test_decide_retry_max_retries_exceeded(self, service, sample_boundary_error_log):
        """Test retry decision when max retries exceeded"""
        report = service.review(
            case_id=1,
            session_id="test_session",
            run_log=sample_boundary_error_log,
        )

        decision = service.decide_retry(
            case_id=1,
            session_id="test_session",
            review_report=report,
            retry_count=2,  # Exceeds max_retry=1
        )

        assert decision.should_retry is False
        assert "max retries" in decision.reason.lower()

    def test_get_review_report(self, service, sample_boundary_error_log):
        """Test retrieving stored review report"""
        report = service.review(
            case_id=1,
            session_id="test_session",
            run_log=sample_boundary_error_log,
        )

        retrieved = service.get_review_report("test_session")
        assert retrieved is not None
        assert retrieved.session_id == "test_session"

    def test_get_retry_decision(self, service, sample_boundary_error_log):
        """Test retrieving stored retry decision"""
        report = service.review(
            case_id=1,
            session_id="test_session",
            run_log=sample_boundary_error_log,
        )

        decision = service.decide_retry(
            case_id=1,
            session_id="test_session",
            review_report=report,
            retry_count=0,
        )

        retrieved = service.get_retry_decision("test_session")
        assert retrieved is not None
        assert retrieved.session_id == "test_session"

    def test_build_final_outcome_success(self, service):
        """Test building final outcome for successful run"""
        outcome = service.build_final_outcome(
            case_id=1,
            original_session_id="session1",
            final_session_id="session2",
            run_success=True,
            retry_attempted=True,
            retry_count=1,
            retry_success=True,
        )

        assert outcome.case_id == 1
        assert outcome.run_success is True
        assert outcome.review_status == "completed"
        assert outcome.recommended_next_step == "proceed_to_step7"

    def test_build_final_outcome_failure(self, service):
        """Test building final outcome for failed run"""
        # First create a review report
        service.review(
            case_id=1,
            session_id="session1",
            run_log="Mesh non-orthogonality Max: 75.5",
        )

        outcome = service.build_final_outcome(
            case_id=1,
            original_session_id="session1",
            final_session_id=None,
            run_success=False,
            retry_attempted=True,
            retry_count=1,
            retry_success=False,
        )

        assert outcome.run_success is False
        assert len(outcome.blocking_reasons) > 0
        assert outcome.recommended_next_step == "manual_review_required"


class TestSchemas:
    """Test Pydantic schemas"""

    def test_review_report_schema(self):
        """Test ReviewReport schema"""
        report = ReviewReport(
            report_id="review_1",
            case_id=1,
            session_id="session1",
            primary_error_type=ErrorType.BOUNDARY_CONDITION_ISSUE,
            retryable=RetryableStatus.YES,
            confidence=0.9,
            recommended_patch_types=[PatchType.BOUNDARY_PATCH],
            summary="Boundary condition issue detected",
        )

        assert report.case_id == 1
        assert report.primary_error_type == ErrorType.BOUNDARY_CONDITION_ISSUE

    def test_retry_decision_schema(self):
        """Test RetryDecision schema"""
        decision = RetryDecision(
            case_id=1,
            session_id="session1",
            should_retry=True,
            reason="Can fix with boundary patch",
            patch_types=[PatchType.BOUNDARY_PATCH],
            max_retry_allowed=1,
            retry_count=0,
            retries_remaining=1,
            confidence=0.9,
        )

        assert decision.should_retry is True
        assert decision.retries_remaining == 1

    def test_patch_record_schema(self):
        """Test PatchRecord schema"""
        record = PatchRecord(
            patch_id="patch_1",
            case_id=1,
            session_id="session1",
            patch_type=PatchType.BOUNDARY_PATCH,
            target_files=["0/U"],
            description="Added missing boundary condition",
            changes=[{"file": "0/U", "patch": "inlet"}],
            success=True,
        )

        assert record.patch_type == PatchType.BOUNDARY_PATCH
        assert record.success is True

    def test_final_run_outcome_schema(self):
        """Test FinalRunOutcome schema"""
        outcome = FinalRunOutcome(
            case_id=1,
            original_session_id="session1",
            final_session_id="session2",
            run_success=True,
            review_status="completed",
            retry_attempted=True,
            retry_count=1,
            retry_success=True,
            recommended_next_step="proceed_to_step7",
        )

        assert outcome.run_success is True
        assert outcome.retry_success is True


class TestErrorTypes:
    """Test error type enumerations"""

    def test_error_type_values(self):
        """Test ErrorType enum values"""
        assert ErrorType.MESH_QUALITY_ISSUE.value == "mesh_quality_issue"
        assert ErrorType.BOUNDARY_CONDITION_ISSUE.value == "boundary_condition_issue"
        assert ErrorType.DICTIONARY_SYNTAX_ISSUE.value == "dictionary_syntax_issue"
        assert ErrorType.NUMERICAL_INSTABILITY.value == "numerical_instability"

    def test_patch_type_values(self):
        """Test PatchType enum values"""
        assert PatchType.BOUNDARY_PATCH.value == "boundary_patch"
        assert PatchType.DICTIONARY_PATCH.value == "dictionary_patch"
        assert PatchType.TURBULENCE_PATCH.value == "turbulence_patch"

    def test_retryable_status_values(self):
        """Test RetryableStatus enum values"""
        assert RetryableStatus.YES.value == "yes"
        assert RetryableStatus.NO.value == "no"
        assert RetryableStatus.MAYBE.value == "maybe"


class TestBoundaryPatcher:
    """Test BoundaryPatcher"""

    def test_init(self):
        """Test patcher initialization"""
        from services.reviewer_corrector.patchers.boundary_patch import BoundaryPatcher
        patcher = BoundaryPatcher()
        assert patcher.patch_type == PatchType.BOUNDARY_PATCH

    def test_default_bcs(self):
        """Test default boundary conditions"""
        from services.reviewer_corrector.patchers.boundary_patch import BoundaryPatcher
        assert BoundaryPatcher.DEFAULT_BCS["U"] == "zeroGradient"
        assert BoundaryPatcher.DEFAULT_BCS["p"] == "zeroGradient"


class TestDictionaryPatcher:
    """Test DictionaryPatcher"""

    def test_init(self):
        """Test patcher initialization"""
        from services.reviewer_corrector.patchers.dictionary_patch import DictionaryPatcher
        patcher = DictionaryPatcher()
        assert patcher.patch_type == PatchType.DICTIONARY_PATCH

    def test_invalid_value_fixes(self):
        """Test invalid value fixes"""
        from services.reviewer_corrector.patchers.dictionary_patch import DictionaryPatcher
        assert DictionaryPatcher.INVALID_VALUE_FIXES["None"] == "0"
        assert DictionaryPatcher.INVALID_VALUE_FIXES["none"] == "0"


class TestTurbulencePatcher:
    """Test TurbulencePatcher"""

    def test_init(self):
        """Test patcher initialization"""
        from services.reviewer_corrector.patchers.turbulence_patch import TurbulencePatcher
        patcher = TurbulencePatcher()
        assert patcher.patch_type == PatchType.TURBULENCE_PATCH


class TestPatcherRegistry:
    """Test PatcherRegistry"""

    def test_get_patcher(self):
        """Test getting a patcher by type"""
        from services.reviewer_corrector.patchers.base import PatcherRegistry
        from services.reviewer_corrector.patchers.boundary_patch import BoundaryPatcher

        patcher = PatcherRegistry.get_patcher(PatchType.BOUNDARY_PATCH)
        assert patcher is not None
        assert isinstance(patcher, BoundaryPatcher)

    def test_get_all_patchers(self):
        """Test getting all registered patchers"""
        from services.reviewer_corrector.patchers.base import PatcherRegistry

        patchers = PatcherRegistry.get_all_patchers()
        assert len(patchers) >= 3  # At least boundary, dictionary, turbulence
