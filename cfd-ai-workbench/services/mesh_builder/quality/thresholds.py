"""
Mesh Quality Thresholds
"""

from typing import Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class QualityThreshold:
    """Single quality threshold definition"""
    name: str
    description: str
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    target_value: Optional[float] = None
    severity: str = "error"

    def check(self, value: float) -> tuple[bool, Optional[str]]:
        """Check if a value meets this threshold"""
        if self.min_value is not None and value < self.min_value:
            return False, f"{self.name}: {value:.4f} < {self.min_value:.4f}"

        if self.max_value is not None and value > self.max_value:
            return False, f"{self.name}: {value:.4f} > {self.max_value:.4f}"

        if self.target_value is not None:
            if self.severity == "warning" and abs(value - self.target_value) > (self.target_value * 0.2):
                return True, f"{self.name}: {value:.4f} (target: {self.target_value:.4f})"

        return True, None


class QualityThresholdRegistry:
    """Registry of quality thresholds for mesh evaluation"""
    DEFAULT_THRESHOLDS = {
        "min_element_quality": QualityThreshold(
            name="Minimum Element Quality",
            description="Worst element quality in the mesh",
            min_value=0.1,
            target_value=0.3,
            severity="error",
        ),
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
            severity="warning",
        ),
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
        "max_invalid_elements": QualityThreshold(
            name="Maximum Invalid Elements",
            description="Maximum number of elements failing quality checks",
            max_value=0,
            severity="error",
        ),
        "min_patch_count": QualityThreshold(
            name="Minimum Patch Count",
            description="Minimum number of boundary patches",
            min_value=1,
            severity="warning",
        ),
        "max_patch_count": QualityThreshold(
            name="Maximum Patch Count",
            description="Maximum number of boundary patches (sanity check)",
            max_value=1000,
            severity="error",
        ),
        "expected_volume_regions": QualityThreshold(
            name="Volume Region Count",
            description="Expected number of volume regions (1 for single-domain)",
            min_value=1,
            max_value=1,
            severity="warning",
        ),
    }

    def __init__(self, custom_thresholds: Optional[Dict[str, Dict[str, Any]]] = None):
        self.thresholds = self.DEFAULT_THRESHOLDS.copy()

        if custom_thresholds:
            for name, config in custom_thresholds.items():
                if name in self.thresholds:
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
                    self.thresholds[name] = QualityThreshold(
                        name=name,
                        description=config.get('description', ''),
                        **{k: v for k, v in config.items() if k != 'description'}
                    )

    def get_threshold(self, name: str) -> Optional[QualityThreshold]:
        return self.thresholds.get(name)

    def check_all(self, metrics: Dict[str, float]) -> Dict[str, tuple[bool, Optional[str]]]:
        results = {}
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

        for name, threshold in self.thresholds.items():
            metric_name = mapping.get(name)
            if metric_name not in metrics:
                continue

            value = metrics[metric_name]
            results[name] = threshold.check(value)

        return results

    def get_blocking_thresholds(self, metrics: Dict[str, float]) -> list[str]:
        blocking = []
        for name, (passed, _) in self.check_all(metrics).items():
            threshold = self.get_threshold(name)
            if not passed and threshold and threshold.severity == "error":
                blocking.append(name)
        return blocking

    def get_warnings(self, metrics: Dict[str, float]) -> list[str]:
        warnings = []
        for name, (passed, message) in self.check_all(metrics).items():
            if not passed:
                threshold = self.get_threshold(name)
                if threshold and threshold.severity == "warning":
                    warnings.append(message or f"{threshold.name} failed")
            elif message:
                warnings.append(message)
        return warnings


def create_default_thresholds() -> QualityThresholdRegistry:
    return QualityThresholdRegistry()


def create_conservative_thresholds() -> QualityThresholdRegistry:
    custom = {
        "min_element_quality": {"min_value": 0.3, "target_value": 0.5},
        "max_invalid_elements": {"max_value": 0},
    }
    return QualityThresholdRegistry(custom_thresholds=custom)


def create_permissive_thresholds() -> QualityThresholdRegistry:
    custom = {
        "min_element_quality": {"min_value": 0.05, "severity": "warning"},
        "max_invalid_elements": {"max_value": 10, "severity": "warning"},
    }
    return QualityThresholdRegistry(custom_thresholds=custom)
