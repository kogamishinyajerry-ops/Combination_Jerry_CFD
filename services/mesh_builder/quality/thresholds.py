"""
Mesh Quality Thresholds

Defines quality thresholds and criteria for mesh evaluation.
"""

from typing import Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class QualityThreshold:
    """
    Single quality threshold definition.

    Defines a pass/fail criterion for mesh quality evaluation.
    """
    name: str
    description: str
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    target_value: Optional[float] = None
    severity: str = "error"  # error, warning, info

    def check(self, value: float) -> tuple[bool, Optional[str]]:
        """
        Check if a value meets this threshold.

        Args:
            value: Value to check

        Returns:
            Tuple of (passed, message)
        """
        if self.min_value is not None and value < self.min_value:
            return False, f"{self.name}: {value:.4f} < {self.min_value:.4f}"

        if self.max_value is not None and value > self.max_value:
            return False, f"{self.name}: {value:.4f} > {self.max_value:.4f}"

        # Check against target (warning only)
        if self.target_value is not None:
            if self.severity == "warning" and abs(value - self.target_value) > (self.target_value * 0.2):
                return True, f"{self.name}: {value:.4f} (target: {self.target_value:.4f})"

        return True, None


class QualityThresholdRegistry:
    """
    Registry of quality thresholds for mesh evaluation.

    Provides conservative v1 thresholds that can be customized.
    """

    # Default thresholds (conservative v1 values)
    DEFAULT_THRESHOLDS = {
        # Element quality (0-1 scale, 1 is ideal)
        "min_element_quality": QualityThreshold(
            name="Minimum Element Quality",
            description="Worst element quality in the mesh",
            min_value=0.1,
            target_value=0.3,
            severity="error",
        ),

        # Element counts
        "min_element_count": QualityThreshold(
            name="Minimum Element Count",
            description="Minimum number of elements for a valid mesh",
            min_value=100,
            severity="error",
        ),

        "max_element_count": QualityThreshold(
            name="Maximum Element Count",
            description="Maximum number of elements (practical limit)",
            max_value=10_000_000,
            severity="warning",  # Warning, not error
        ),

        # Node counts
        "min_node_count": QualityThreshold(
            name="Minimum Node Count",
            description="Minimum number of nodes for a valid mesh",
            min_value=50,
            severity="error",
        ),

        "max_node_count": QualityThreshold(
            name="Maximum Node Count",
            description="Maximum number of nodes (practical limit)",
            max_value=5_000_000,
            severity="warning",
        ),

        # Invalid elements
        "max_invalid_elements": QualityThreshold(
            name="Maximum Invalid Elements",
            description="Maximum number of elements failing quality checks",
            max_value=0,  # Zero tolerance for v1
            severity="error",
        ),

        # Boundary patches
        "min_patch_count": QualityThreshold(
            name="Minimum Patch Count",
            description="Minimum number of boundary patches",
            min_value=1,
            severity="warning",  # Warning, not error (single-patch domain is possible)
        ),

        "max_patch_count": QualityThreshold(
            name="Maximum Patch Count",
            description="Maximum number of boundary patches (sanity check)",
            max_value=1000,
            severity="error",
        ),

        # Volume regions
        "expected_volume_regions": QualityThreshold(
            name="Volume Region Count",
            description="Expected number of volume regions (1 for single-domain)",
            min_value=1,
            max_value=1,
            severity="warning",  # Warning, not error (multi-region is possible)
        ),
    }

    def __init__(self, custom_thresholds: Optional[Dict[str, Dict[str, Any]]] = None):
        """
        Initialize threshold registry.

        Args:
            custom_thresholds: Custom thresholds to override defaults
        """
        self.thresholds = self.DEFAULT_THRESHOLDS.copy()

        # Apply custom thresholds
        if custom_thresholds:
            for name, config in custom_thresholds.items():
                if name in self.thresholds:
                    # Update existing threshold
                    existing = self.thresholds[name]
                    if 'min_value' in config:
                        existing.min_value = config['min_value']
                    if 'max_value' in config:
                        existing.max_value = config['max_value']
                    if 'target_value' in config:
                        existing.target_value = config['target_value']
                    if 'severity' in config:
                        existing.severity = config['severity']
                else:
                    # Add new threshold
                    self.thresholds[name] = QualityThreshold(
                        name=name,
                        description=config.get('description', ''),
                        **{k: v for k, v in config.items() if k != 'description'}
                    )

    def get_threshold(self, name: str) -> Optional[QualityThreshold]:
        """Get a threshold by name"""
        return self.thresholds.get(name)

    def check_all(self, metrics: Dict[str, float]) -> Dict[str, tuple[bool, Optional[str]]]:
        """
        Check all applicable thresholds against metrics.

        Args:
            metrics: Dictionary of metric names to values

        Returns:
            Dictionary of threshold names to (passed, message) tuples
        """
        results = {}

        for name, threshold in self.thresholds.items():
            # Extract metric value
            # Mapping: threshold_name -> metric_name in MeshQualityMetrics
            metric_name = self._map_threshold_to_metric(name)
            if metric_name not in metrics:
                continue

            value = metrics[metric_name]
            results[name] = threshold.check(value)

        return results

    def _map_threshold_to_metric(self, threshold_name: str) -> Optional[str]:
        """
        Map threshold name to metric name.

        Args:
            threshold_name: Name from threshold registry

        Returns:
            Corresponding metric name or None
        """
        mapping = {
            "min_element_quality": "min_quality",
            "min_element_count": "element_count",
            "max_element_count": "element_count",
            "min_node_count": "node_count",
            "max_node_count": "node_count",
            "max_invalid_elements": "invalid_element_count",
            "min_patch_count": "boundary_group_count",
            "max_patch_count": "boundary_group_count",
            "expected_volume_regions": "volume_region_count",
        }

        return mapping.get(threshold_name)

    def get_blocking_thresholds(self, metrics: Dict[str, float]) -> list[str]:
        """
        Get list of blocking threshold failures.

        Args:
            metrics: Dictionary of metric names to values

        Returns:
            List of threshold names that failed with severity="error"
        """
        blocking = []

        for name, (passed, _) in self.check_all(metrics).items():
            threshold = self.get_threshold(name)
            if not passed and threshold and threshold.severity == "error":
                blocking.append(name)

        return blocking

    def get_warnings(self, metrics: Dict[str, float]) -> list[str]:
        """
        Get list of warning threshold failures.

        Args:
            metrics: Dictionary of metric names to values

        Returns:
            List of warning messages
        """
        warnings = []

        for name, (passed, message) in self.check_all(metrics).items():
            if not passed:
                threshold = self.get_threshold(name)
                if threshold and threshold.severity == "warning":
                    warnings.append(message or f"{threshold.name} failed")
            elif message:  # Passed but with advisory message
                warnings.append(message)

        return warnings


# =============================================================================
# Convenience Functions
# =============================================================================

def create_default_thresholds() -> QualityThresholdRegistry:
    """Create a threshold registry with default values"""
    return QualityThresholdRegistry()


def create_conservative_thresholds() -> QualityThresholdRegistry:
    """
    Create conservative threshold registry (stricter than default).

    Use for high-quality mesh requirements.
    """
    custom = {
        "min_element_quality": {"min_value": 0.3, "target_value": 0.5},
        "max_invalid_elements": {"max_value": 0},
    }

    return QualityThresholdRegistry(custom_thresholds=custom)


def create_permissive_thresholds() -> QualityThresholdRegistry:
    """
    Create permissive threshold registry (more lenient than default).

    Use for rapid prototyping or debugging.
    """
    custom = {
        "min_element_quality": {"min_value": 0.05, "severity": "warning"},
        "max_invalid_elements": {"max_value": 10, "severity": "warning"},
    }

    return QualityThresholdRegistry(custom_thresholds=custom)
