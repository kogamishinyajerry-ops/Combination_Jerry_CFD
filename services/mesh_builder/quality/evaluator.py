"""
Mesh Quality Evaluator

Evaluates mesh quality and produces quality reports.
"""

from typing import Optional, Dict, Any, List
from datetime import datetime

from ..schemas import MeshQualityMetrics, MeshReadiness, PatchMap
from .thresholds import QualityThresholdRegistry
from .readiness import assess_mesh_readiness


class MeshQualityEvaluator:
    """
    Mesh quality evaluator.

    Evaluates mesh quality metrics and determines readiness for Step 5.
    """

    def __init__(self, thresholds: Optional[QualityThresholdRegistry] = None):
        """
        Initialize quality evaluator.

        Args:
            thresholds: Quality threshold registry (uses defaults if None)
        """
        self.thresholds = thresholds or QualityThresholdRegistry()

    def evaluate(
        self,
        quality_metrics: MeshQualityMetrics,
        patch_map: PatchMap,
    ) -> tuple[bool, MeshReadiness, List[str]]:
        """
        Evaluate mesh quality.

        Args:
            quality_metrics: Mesh quality metrics
            patch_map: Patch map from mesh builder

        Returns:
            Tuple of (is_ready, readiness, warnings)
        """
        # Assess readiness
        readiness = assess_mesh_readiness(
            quality_metrics=quality_metrics,
            patch_map=patch_map,
            thresholds=self.thresholds,
        )

        # Extract warnings
        warnings = readiness.warnings.copy()

        return readiness.mesh_ready, readiness, warnings

    def check_blocking_issues(
        self,
        quality_metrics: MeshQualityMetrics,
    ) -> List[str]:
        """
        Get list of blocking quality issues.

        Args:
            quality_metrics: Mesh quality metrics

        Returns:
            List of blocking issue descriptions
        """
        metrics_dict = {
            'min_quality': quality_metrics.min_quality,
            'element_count': quality_metrics.element_count,
            'node_count': quality_metrics.node_count,
            'invalid_element_count': quality_metrics.invalid_element_count,
            'boundary_group_count': quality_metrics.boundary_group_count,
            'volume_region_count': quality_metrics.volume_region_count,
        }

        blocking = self.thresholds.get_blocking_thresholds(metrics_dict)

        # Convert to descriptive messages
        messages = []
        for threshold_name in blocking:
            threshold = self.thresholds.get_threshold(threshold_name)
            if threshold:
                messages.append(f"{threshold.description}: threshold not met")

        return messages

    def get_quality_warnings(
        self,
        quality_metrics: MeshQualityMetrics,
    ) -> List[str]:
        """
        Get list of quality warnings (non-blocking).

        Args:
            quality_metrics: Mesh quality metrics

        Returns:
            List of warning messages
        """
        warnings = []

        # Add warnings from metrics
        warnings.extend(quality_metrics.warnings)

        # Add threshold-based warnings
        metrics_dict = {
            'min_quality': quality_metrics.min_quality,
            'element_count': quality_metrics.element_count,
            'node_count': quality_metrics.node_count,
            'invalid_element_count': quality_metrics.invalid_element_count,
            'boundary_group_count': quality_metrics.boundary_group_count,
            'volume_region_count': quality_metrics.volume_region_count,
        }

        threshold_warnings = self.thresholds.get_warnings(metrics_dict)
        warnings.extend(threshold_warnings)

        return warnings

    def get_quality_score(
        self,
        quality_metrics: MeshQualityMetrics,
    ) -> float:
        """
        Compute overall quality score (0-1).

        v1 uses a simple weighted average. Future versions will use
        more sophisticated scoring.

        Args:
            quality_metrics: Mesh quality metrics

        Returns:
            Quality score between 0 and 1
        """
        score = 0.0
        weights = {
            'min_quality': 0.4,
            'avg_quality': 0.3,
            'invalid_penalty': 0.3,
        }

        # Minimum quality component
        score += weights['min_quality'] * quality_metrics.min_quality

        # Average quality component (if available)
        if quality_metrics.avg_quality is not None:
            score += weights['avg_quality'] * quality_metrics.avg_quality
        else:
            # Re-weight if avg not available
            score += weights['avg_quality'] * quality_metrics.max_quality

        # Invalid element penalty
        if quality_metrics.element_count > 0:
            invalid_ratio = quality_metrics.invalid_element_count / quality_metrics.element_count
            score -= weights['invalid_penalty'] * invalid_ratio

        # Clamp to [0, 1]
        return max(0.0, min(1.0, score))

    def get_quality_rating(
        self,
        quality_metrics: MeshQualityMetrics,
    ) -> str:
        """
        Get human-readable quality rating.

        Args:
            quality_metrics: Mesh quality metrics

        Returns:
            Quality rating string
        """
        score = self.get_quality_score(quality_metrics)

        if score >= 0.8:
            return "excellent"
        elif score >= 0.6:
            return "good"
        elif score >= 0.4:
            return "fair"
        elif score >= 0.2:
            return "poor"
        else:
            return "unacceptable"


# =============================================================================
# Convenience Functions
# =============================================================================

def evaluate_mesh_quality(
    quality_metrics: MeshQualityMetrics,
    patch_map: PatchMap,
    thresholds: Optional[QualityThresholdRegistry] = None,
) -> Dict[str, Any]:
    """
    Convenience function for mesh quality evaluation.

    Args:
        quality_metrics: Mesh quality metrics
        patch_map: Patch map
        thresholds: Optional custom thresholds

    Returns:
        Dictionary with evaluation results
    """
    evaluator = MeshQualityEvaluator(thresholds=thresholds)

    is_ready, readiness, warnings = evaluator.evaluate(
        quality_metrics=quality_metrics,
        patch_map=patch_map,
    )

    blocking_issues = evaluator.check_blocking_issues(quality_metrics)
    quality_warnings = evaluator.get_quality_warnings(quality_metrics)
    score = evaluator.get_quality_score(quality_metrics)
    rating = evaluator.get_quality_rating(quality_metrics)

    return {
        'is_ready': is_ready,
        'readiness': readiness,
        'blocking_issues': blocking_issues,
        'warnings': quality_warnings,
        'quality_score': score,
        'quality_rating': rating,
        'evaluated_at': datetime.utcnow().isoformat(),
    }
