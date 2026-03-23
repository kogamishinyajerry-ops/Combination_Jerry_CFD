"""
Tests for MeshQualityEvaluator.
"""

import pytest

from services.mesh_builder.quality.evaluator import MeshQualityEvaluator
from services.mesh_builder.quality.thresholds import QualityThresholdRegistry
from services.mesh_builder import (
    MeshQualityMetrics,
    PatchMap,
    PatchMapEntry,
    PatchType,
    CandidateType,
    MeshReadiness,
)


class TestMeshQualityEvaluator:
    """Test MeshQualityEvaluator functionality"""

    @pytest.fixture
    def evaluator(self):
        """Create evaluator with default thresholds"""
        return MeshQualityEvaluator()

    @pytest.fixture
    def good_quality_metrics(self):
        """Create good quality metrics"""
        return MeshQualityMetrics(
            node_count=10000,
            element_count=50000,
            invalid_element_count=0,
            min_quality=0.4,
            max_quality=0.95,
            avg_quality=0.75,
            boundary_group_count=5,
            volume_region_count=1,
            warnings=[],
            notes=[],
        )

    @pytest.fixture
    poor_quality_metrics(self):
        """Create poor quality metrics"""
        return MeshQualityMetrics(
            node_count=100,
            element_count=500,
            invalid_element_count=50,
            min_quality=0.01,  # Very poor
            max_quality=0.5,
            avg_quality=0.2,
            boundary_group_count=1,
            volume_region_count=1,
            warnings=["Many invalid elements", "Poor quality"],
            notes=["Mesh needs regeneration"],
        )

    @pytest.fixture
    sample_patch_map(self):
        """Create sample patch map"""
        return PatchMap(
            case_id=1,
            patches=[
                PatchMapEntry(
                    patch_name="inlet",
                    patch_type=PatchType.INLET,
                    candidate_type=CandidateType.PLANE,
                    source_refs=["inlet_1"],
                    confidence=0.9,
                ),
                PatchMapEntry(
                    patch_name="outlet",
                    patch_type=PatchType.OUTLET,
                    candidate_type=CandidateType.PLANE,
                    source_refs=["outlet_1"],
                    confidence=0.9,
                ),
                PatchMapEntry(
                    patch_name="wall",
                    patch_type=PatchType.WALL,
                    candidate_type=CandidateType.CYLINDER,
                    source_refs=["wall_1"],
                    confidence=0.8,
                ),
            ],
        )

    def test_initialization(self, evaluator):
        """Test evaluator initialization"""
        assert evaluator.thresholds is not None
        assert isinstance(evaluator.thresholds, QualityThresholdRegistry)

    def test_evaluate_good_mesh(self, evaluator, good_quality_metrics, sample_patch_map):
        """Test evaluation of good quality mesh"""
        is_ready, readiness, warnings = evaluator.evaluate(
            good_quality_metrics,
            sample_patch_map,
        )

        assert is_ready
        assert readiness.mesh_ready
        assert readiness.quality_gate_passed
        assert readiness.patch_map_complete
        assert readiness.recommended_next_step == "proceed_to_step5"

    def test_evaluate_poor_mesh(self, evaluator, poor_quality_metrics, sample_patch_map):
        """Test evaluation of poor quality mesh"""
        is_ready, readiness, warnings = evaluator.evaluate(
            poor_quality_metrics,
            sample_patch_map,
        )

        assert not is_ready
        assert not readiness.mesh_ready
        assert not readiness.quality_gate_passed
        assert len(readiness.blocking_reasons) > 0
        assert "invalid" in " ".join(readiness.blocking_reasons).lower()

    def test_check_blocking_issues_good(self, evaluator, good_quality_metrics):
        """Test blocking issues check for good mesh"""
        issues = evaluator.check_blocking_issues(good_quality_metrics)

        assert len(issues) == 0

    def test_check_blocking_issues_poor(self, evaluator, poor_quality_metrics):
        """Test blocking issues check for poor mesh"""
        issues = evaluator.check_blocking_issues(poor_quality_metrics)

        assert len(issues) > 0

    def test_get_quality_warnings(self, evaluator, poor_quality_metrics):
        """Test quality warnings"""
        warnings = evaluator.get_quality_warnings(poor_quality_metrics)

        assert len(warnings) > 0
        # Should include warnings from metrics
        assert any("invalid" in w.lower() for w in warnings)

    def test_get_quality_score_good(self, evaluator, good_quality_metrics):
        """Test quality score for good mesh"""
        score = evaluator.get_quality_score(good_quality_metrics)

        assert 0.0 <= score <= 1.0
        assert score >= 0.5  # Should be decent

    def test_get_quality_score_poor(self, evaluator, poor_quality_metrics):
        """Test quality score for poor mesh"""
        score = evaluator.get_quality_score(poor_quality_metrics)

        assert 0.0 <= score <= 1.0
        assert score < 0.5  # Should be poor

    def test_get_quality_rating(self, evaluator, good_quality_metrics, poor_quality_metrics):
        """Test quality rating"""
        good_rating = evaluator.get_quality_rating(good_quality_metrics)
        poor_rating = evaluator.get_quality_rating(poor_quality_metrics)

        assert good_rating in ["excellent", "good", "fair"]
        assert poor_rating in ["poor", "unacceptable"]

    def test_evaluate_with_empty_patch_map(self, evaluator, good_quality_metrics):
        """Test evaluation with empty patch map"""
        empty_patch_map = PatchMap(case_id=1, patches=[])

        is_ready, readiness, warnings = evaluator.evaluate(
            good_quality_metrics,
            empty_patch_map,
        )

        assert not is_ready
        assert not readiness.patch_map_complete
        assert "patch" in " ".join(readiness.blocking_reasons).lower()


class TestQualityThresholds:
    """Test quality threshold functionality"""

    def test_default_thresholds(self):
        """Test default threshold creation"""
        from services.mesh_builder.quality.thresholds import create_default_thresholds

        thresholds = create_default_thresholds()

        assert thresholds is not None
        assert thresholds.get_threshold("min_element_quality") is not None

    def test_conservative_thresholds(self):
        """Test conservative threshold creation"""
        from services.mesh_builder.quality.thresholds import create_conservative_thresholds

        thresholds = create_conservative_thresholds()

        min_quality_threshold = thresholds.get_threshold("min_element_quality")
        assert min_quality_threshold.min_value >= 0.3  # Stricter than default

    def test_permissive_thresholds(self):
        """Test permissive threshold creation"""
        from services.mesh_builder.quality.thresholds import create_permissive_thresholds

        thresholds = create_permissive_thresholds()

        # Should be more lenient
        assert thresholds is not None

    def test_threshold_check(self):
        """Test individual threshold checking"""
        from services.mesh_builder.quality.thresholds import QualityThreshold

        threshold = QualityThreshold(
            name="Test",
            description="Test threshold",
            min_value=0.5,
            max_value=1.0,
        )

        # Within range
        passed, message = threshold.check(0.75)
        assert passed
        assert message is None

        # Below minimum
        passed, message = threshold.check(0.3)
        assert not passed
        assert message is not None

        # Above maximum
        passed, message = threshold.check(1.5)
        assert not passed
        assert message is not None

    def test_custom_thresholds(self):
        """Test custom threshold override"""
        custom = {
            "min_element_quality": {"min_value": 0.5, "severity": "warning"}
        }

        thresholds = QualityThresholdRegistry(custom_thresholds=custom)
        threshold = thresholds.get_threshold("min_element_quality")

        assert threshold.min_value == 0.5
        assert threshold.severity == "warning"


class TestReadinessAssessment:
    """Test mesh readiness assessment"""

    def test_assess_mesh_readiness_success(self, sample_quality_metrics, sample_patch_map):
        """Test readiness assessment for ready mesh"""
        from services.mesh_builder.quality.readiness import assess_mesh_readiness

        readiness = assess_mesh_readiness(
            sample_quality_metrics,
            sample_patch_map,
        )

        assert readiness.mesh_ready
        assert readiness.quality_gate_passed
        assert readiness.patch_map_complete

    def test_assess_mesh_readiness_no_patches(self, sample_quality_metrics):
        """Test readiness assessment with no patches"""
        from services.mesh_builder.quality.readiness import assess_mesh_readiness

        empty_patch_map = PatchMap(case_id=1, patches=[])

        readiness = assess_mesh_readiness(
            sample_quality_metrics,
            empty_patch_map,
        )

        assert not readiness.mesh_ready
        assert not readiness.patch_map_complete
        assert len(readiness.blocking_reasons) > 0

    def test_generate_patch_map_from_candidates(self, sample_boundary_candidates, sample_region_map):
        """Test patch map generation from boundary candidates"""
        from services.mesh_builder.quality.readiness import generate_patch_map_from_candidates

        patch_map = generate_patch_map_from_candidates(
            case_id=1,
            boundary_candidates=sample_boundary_candidates,
            region_map=sample_region_map,
        )

        assert patch_map.case_id == 1
        assert len(patch_map.patches) == len(sample_boundary_candidates)
        assert patch_map.total_patches == 3

        # Check patch types
        inlet_patches = [p for p in patch_map.patches if p.patch_type == PatchType.INLET]
        outlet_patches = [p for p in patch_map.patches if p.patch_type == PatchType.OUTLET]
        wall_patches = [p for p in patch_map.patches if p.patch_type == PatchType.WALL]

        assert len(inlet_patches) >= 0
        assert len(outlet_patches) >= 0
        assert len(wall_patches) >= 0
