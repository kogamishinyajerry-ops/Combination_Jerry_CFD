"""
Real STEP File Validation Testing Framework (Phase F.3)

Tests the CAD+Simulation system with real aircraft STEP files to:
1. Validate recognition on actual geometries (not simplified boxes)
2. Verify complex curved surface recognition
3. Establish performance baselines
4. Identify areas for improvement

Author: Multi-Agent CAD+Sim Team
Date: 2026-03-24
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Import CAD parsing modules
from services.cad_semantic_parser import (
    ComponentRecognizer,
    AircraftComponentType,
    AircraftAssembly,
)

logger = logging.getLogger(__name__)


@dataclass
class ValidationTest:
    """A single validation test case"""
    name: str
    step_file_path: Path
    expected_components: Dict[str, AircraftComponentType]
    min_confidence: float = 0.7
    description: str = ""


@dataclass
class ValidationResult:
    """Result of running a validation test"""
    test_name: str
    passed: bool
    overall_confidence: float
    recognition_coverage: float

    # Component-level results
    expected_components: Dict[str, AircraftComponentType]
    recognized_components: Dict[str, AircraftComponentType]
    correct_detections: int
    false_positives: int
    false_negatives: int

    # Metrics
    precision: float
    recall: float
    f1_score: float

    # Details
    notes: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class StepFileValidator:
    """
    Validates component recognition on real STEP files.

    Features:
    1. Loads STEP files from test fixtures
    2. Runs full recognition pipeline
    3. Compares against expected components
    4. Calculates precision/recall/F1 scores
    5. Generates detailed reports
    """

    def __init__(self, fixture_dir: Optional[Path] = None):
        self.fixture_dir = fixture_dir or Path(__file__).parent.parent / "tests" / "fixtures" / "step_files"
        self.test_results: List[ValidationResult] = []

    def run_validation_test(self, test: ValidationTest) -> ValidationResult:
        """
        Run a single validation test.

        Args:
            test: The validation test to run

        Returns:
            ValidationResult with detailed metrics
        """
        logger.info(f"Running validation test: {test.name}")

        # Check if STEP file exists
        if not test.step_file_path.exists():
            return ValidationResult(
                test_name=test.name,
                passed=False,
                overall_confidence=0.0,
                recognition_coverage=0.0,
                expected_components=test.expected_components,
                recognized_components={},
                correct_detections=0,
                false_positives=0,
                false_negatives=len(test.expected_components),
                precision=0.0,
                recall=0.0,
                f1_score=0.0,
                errors=[f"STEP file not found: {test.step_file_path}"],
            )

        try:
            # Load and parse STEP file
            from services.cad_semantic_parser.parser import parse_step_file

            shape = parse_step_file(str(test.step_file_path))

            # Run recognition
            recognizer = ComponentRecognizer(merge_components=True)
            assembly = recognizer.recognize_from_shape(shape, test.name)

            # Evaluate results
            result = self._evaluate_results(
                test,
                assembly,
            )

            return result

        except Exception as e:
            logger.error(f"Validation test failed: {e}", exc_info=True)
            return ValidationResult(
                test_name=test.name,
                passed=False,
                overall_confidence=0.0,
                recognition_coverage=0.0,
                expected_components=test.expected_components,
                recognized_components={},
                correct_detections=0,
                false_positives=0,
                false_negatives=len(test.expected_components),
                precision=0.0,
                recall=0.0,
                f1_score=0.0,
                errors=[str(e)],
            )

    def _evaluate_results(
        self,
        test: ValidationTest,
        assembly: AircraftAssembly,
    ) -> ValidationResult:
        """Evaluate recognition results against expected components"""

        recognized_types = {comp.component_type for comp in assembly.components.values()}
        expected_types = set(test.expected_components.values())

        # Calculate confusion matrix elements
        true_positives = recognized_types & expected_types
        false_positives = recognized_types - expected_types
        false_negatives = expected_types - recognized_types

        tp_count = len(true_positives)
        fp_count = len(false_positives)
        fn_count = len(false_negatives)

        # Calculate metrics
        precision = tp_count / (tp_count + fp_count) if (tp_count + fp_count) > 0 else 0.0
        recall = tp_count / (tp_count + fn_count) if (tp_count + fn_count) > 0 else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

        # Determine if test passed
        passed = (
            assembly.recognition_confidence >= test.min_confidence and
            f1 >= 0.7  # At least 70% F1 score
        )

        # Generate notes
        notes = []
        notes.append(f"Recognized {len(assembly.components)} components")
        notes.append(f"Overall confidence: {assembly.recognition_confidence:.2%}")
        notes.append(f"Coverage: {assembly.recognition_coverage:.2%}")

        if tp_count > 0:
            notes.append(f"Correctly detected: {[ct.value for ct in true_positives]}")
        if fp_count > 0:
            notes.append(f"False positives: {[ct.value for ct in false_positives]}")
        if fn_count > 0:
            notes.append(f"Missed components: {[ct.value for ct in false_negatives]}")

        return ValidationResult(
            test_name=test.name,
            passed=passed,
            overall_confidence=assembly.recognition_confidence,
            recognition_coverage=assembly.recognition_coverage,
            expected_components=test.expected_components,
            recognized_components={name: comp.component_type for name, comp in assembly.components.items()},
            correct_detections=tp_count,
            false_positives=fp_count,
            false_negatives=fn_count,
            precision=precision,
            recall=recall,
            f1_score=f1,
            notes=notes,
        )

    def generate_report(self) -> str:
        """Generate a comprehensive validation report"""
        if not self.test_results:
            return "No validation results available."

        lines = []
        lines.append("=" * 70)
        lines.append("STEP File Validation Report")
        lines.append("=" * 70)

        # Summary
        passed = sum(1 for r in self.test_results if r.passed)
        total = len(self.test_results)

        avg_confidence = sum(r.overall_confidence for r in self.test_results) / total if total > 0 else 0
        avg_precision = sum(r.precision for r in self.test_results) / total if total > 0 else 0
        avg_recall = sum(r.recall for r in self.test_results) / total if total > 0 else 0
        avg_f1 = sum(r.f1_score for r in self.test_results) / total if total > 0 else 0

        lines.append(f"\nSummary:")
        lines.append(f"  Tests Passed: {passed}/{total} ({passed/total*100:.1f}%)")
        lines.append(f"  Average Confidence: {avg_confidence:.2%}")
        lines.append(f"  Average Precision: {avg_precision:.2%}")
        lines.append(f"  Average Recall: {avg_recall:.2%}")
        lines.append(f"  Average F1 Score: {avg_f1:.2%}")

        # Individual test results
        lines.append(f"\nIndividual Test Results:")
        lines.append("-" * 70)

        for result in self.test_results:
            status = "PASS" if result.passed else "FAIL"
            lines.append(f"\n{result.test_name}: {status}")
            lines.append(f"  Confidence: {result.overall_confidence:.2%}")
            lines.append(f"  Precision: {result.precision:.2%}")
            lines.append(f"  Recall: {result.recall:.2%}")
            lines.append(f"  F1 Score: {result.f1_score:.2%}")

            for note in result.notes:
                lines.append(f"  - {note}")

            if result.errors:
                lines.append(f"  Errors:")
                for error in result.errors:
                    lines.append(f"    {error}")

        # Component-level statistics
        lines.append(f"\nComponent-Level Statistics:")
        lines.append("-" * 70)

        component_stats = self._calculate_component_statistics()
        for comp_type, stats in sorted(component_stats.items()):
            lines.append(f"\n  {comp_type}:")
            lines.append(f"    Detected: {stats['detected']}/{stats['total']} tests")
            lines.append(f"    Avg Confidence: {stats['avg_confidence']:.2%}")
            lines.append(f"    Precision: {stats['precision']:.2%}")
            lines.append(f"    Recall: {stats['recall']:.2%}")

        lines.append("\n" + "=" * 70)

        return "\n".join(lines)

    def _calculate_component_statistics(self) -> Dict[str, Dict[str, float]]:
        """Calculate statistics per component type"""
        stats = {}

        for result in self.test_results:
            for comp_type in result.expected_components.values():
                comp_name = comp_type.value
                if comp_name not in stats:
                    stats[comp_name] = {
                        'detected': 0,
                        'total': 0,
                        'confidence_sum': 0.0,
                        'true_positives': 0,
                        'false_positives': 0,
                        'false_negatives': 0,
                    }

                s = stats[comp_name]
                s['total'] += 1

                # Check if this component was detected
                if comp_type in result.recognized_components.values():
                    s['detected'] += 1
                    s['true_positives'] += 1
                    # Get confidence for this component
                    for comp in result.recognized_components.values():
                        s['confidence_sum'] += getattr(comp, 'confidence', result.overall_confidence)

                # Count false positives (same type detected when not expected)
                # This is simplified - a full implementation would need more tracking

        # Calculate derived metrics
        for comp_name, s in stats.items():
            if s['detected'] > 0:
                s['avg_confidence'] = s['confidence_sum'] / s['detected']
            else:
                s['avg_confidence'] = 0.0

            s['precision'] = s['true_positives'] / (s['true_positives'] + s['false_positives']) if (s['true_positives'] + s['false_positives']) > 0 else 0.0
            s['recall'] = s['true_positives'] / s['total'] if s['total'] > 0 else 0.0

        return stats

    def run_all_tests(self, tests: List[ValidationTest]) -> None:
        """Run multiple validation tests"""
        self.test_results = []

        for test in tests:
            result = self.run_validation_test(test)
            self.test_results.append(result)


# Built-in test cases
def get_builtin_tests() -> List[ValidationTest]:
    """
    Get built-in validation tests.

    These are synthetic test cases since real STEP files may not be available.
    """
    tests = []

    # Note: In a real implementation, these would reference actual STEP files
    # For now, we create placeholder tests that can be updated with real files

    tests.append(ValidationTest(
        name="Simplified Wing",
        step_file_path=Path("/tmp/simplified_wing.step"),
        expected_components={
            "wing_main": AircraftComponentType.WING_MAIN,
        },
        min_confidence=0.8,
        description="Simple wing geometry for basic validation",
    ))

    tests.append(ValidationTest(
        name="Full Aircraft",
        step_file_path=Path("/tmp/full_aircraft.step"),
        expected_components={
            "fuselage": AircraftComponentType.FUSELAGE,
            "wing_main": AircraftComponentType.WING_MAIN,
            "horizontal_stabilizer": AircraftComponentType.HORIZONTAL_STABILIZER,
            "vertical_stabilizer": AircraftComponentType.VERTICAL_STABILIZER,
        },
        min_confidence=0.7,
        description="Complete aircraft with major components",
    ))

    return tests


def main():
    """Run validation tests and generate report"""
    logging.basicConfig(level=logging.INFO)

    validator = StepFileValidator()
    tests = get_builtin_tests()

    print("Running STEP file validation tests...")
    validator.run_all_tests(tests)

    report = validator.generate_report()
    print(report)

    # Write report to file
    report_path = Path(__file__).parent.parent / "validation_report.txt"
    with open(report_path, 'w') as f:
        f.write(report)

    print(f"\nReport saved to: {report_path}")


if __name__ == "__main__":
    main()
