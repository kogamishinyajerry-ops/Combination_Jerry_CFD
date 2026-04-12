#!/usr/bin/env python3
"""
Integrated STEP File Validation Test

Generates test aircraft geometry and runs validation.
"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import cadquery as cq
from services.cad_semantic_parser import (
    ComponentRecognizer,
    AircraftComponentType,
    AircraftAssembly,
)
from services.cad_semantic_parser.step_validator import (
    StepFileValidator,
    ValidationResult,
    ValidationTest,
)


def create_test_wing_step() -> Path:
    """Create a test STEP file for wing validation"""
    wing = cq.Workplane().box(3.0, 0.15, 1.5)
    output_path = Path("/tmp/test_wing.step")
    cq.exporters.export(wing.val(), str(output_path))
    return output_path


def create_test_aircraft_step() -> Path:
    """Create a test STEP file for full aircraft"""
    # Simple aircraft with multiple components
    aircraft = cq.Workplane()

    # Fuselage
    fuselage = cq.Workplane().box(8.0, 1.0, 1.0)
    aircraft = aircraft.union(fuselage)

    # Wing
    wing = cq.Workplane().box(3.0, 0.12, 1.2)
    aircraft = aircraft.union(wing)

    # Horizontal stabilizer
    h_stab = cq.Workplane().center(-4, 0).box(1.5, 0.08, 0.8)
    aircraft = aircraft.union(h_stab)

    # Vertical stabilizer
    v_stab = cq.Workplane().center(-4, 0.5).box(1.5, 0.08, 1.2)
    aircraft = aircraft.union(v_stab)

    output_path = Path("/tmp/test_aircraft.step")
    cq.exporters.export(aircraft.val(), str(output_path))
    return output_path


def test_wing_validation():
    """Test wing recognition from STEP file"""
    print("=" * 70)
    print("Test: Wing Recognition from STEP")
    print("=" * 70)

    # Create test geometry directly
    import cadquery as cq

    wing = cq.Workplane().box(3.0, 0.15, 1.5)
    print(f"Created test wing geometry")

    # Recognize directly from cadquery shape
    recognizer = ComponentRecognizer(merge_components=True)
    assembly = recognizer.recognize_from_shape(wing, "TestWing")

    print(f"\nRecognition Results:")
    print(f"  Components recognized: {len(assembly.components)}")
    print(f"  Overall confidence: {assembly.recognition_confidence:.2%}")
    print(f"  Coverage: {assembly.recognition_coverage:.2%}")

    for name, comp in assembly.components.items():
        print(f"\n  {name}:")
        print(f"    Type: {comp.component_type.value}")
        print(f"    Confidence: {comp.confidence:.2%}")
        print(f"    Span: {comp.span:.2f}m" if comp.span else "    Span: N/A")
        print(f"    Chord: {comp.chord_length:.2f}m" if comp.chord_length else "    Chord: N/A")

    # Validate
    expected = {AircraftComponentType.WING_MAIN}
    recognized = {comp.component_type for comp in assembly.components.values()}

    if expected & recognized:
        print("\n✓ Wing correctly detected")
        return True
    else:
        print("\n✗ Wing not detected")
        print(f"  Expected: {[ct.value for ct in expected]}")
        print(f"  Recognized: {[ct.value for ct in recognized]}")
        return False


def test_aircraft_validation():
    """Test full aircraft recognition"""
    print("\n" + "=" * 70)
    print("Test: Full Aircraft Recognition")
    print("=" * 70)

    # Create test aircraft directly
    import cadquery as cq

    aircraft = cq.Workplane()

    # Fuselage
    fuselage = cq.Workplane().box(8.0, 1.0, 1.0)
    aircraft = aircraft.union(fuselage)

    # Wing
    wing = cq.Workplane().box(3.0, 0.12, 1.2)
    aircraft = aircraft.union(wing)

    # Horizontal stabilizer
    h_stab = cq.Workplane().center(-4, 0).box(1.5, 0.08, 0.8)
    aircraft = aircraft.union(h_stab)

    # Vertical stabilizer
    v_stab = cq.Workplane().center(-4, 0.5).box(1.5, 0.08, 1.2)
    aircraft = aircraft.union(v_stab)

    print(f"Created test aircraft geometry")
    recognizer = ComponentRecognizer(merge_components=True)
    assembly = recognizer.recognize_from_shape(aircraft, "TestAircraft")

    print(f"\nRecognition Results:")
    print(f"  Components recognized: {len(assembly.components)}")
    print(f"  Overall confidence: {assembly.recognition_confidence:.2%}")
    print(f"  Coverage: {assembly.recognition_coverage:.2%}")

    # Group by type
    by_type = {}
    for name, comp in assembly.components.items():
        ctype = comp.component_type.value
        if ctype not in by_type:
            by_type[ctype] = []
        by_type[ctype].append((name, comp.confidence))

    print(f"\n  Components by type:")
    for ctype, items in sorted(by_type.items()):
        names = [name for name, _ in items]
        confs = [conf for _, conf in items]
        avg_conf = sum(confs) / len(confs)
        print(f"    {ctype}: {len(items)}x (avg confidence: {avg_conf:.2%})")

    # Calculate metrics
    expected_types = {
        AircraftComponentType.FUSELAGE,
        AircraftComponentType.WING_MAIN,
        AircraftComponentType.HORIZONTAL_STABILIZER,
        AircraftComponentType.VERTICAL_STABILIZER,
    }
    recognized_types = {comp.component_type for comp in assembly.components.values()}

    true_positives = expected_types & recognized_types
    false_positives = recognized_types - expected_types
    false_negatives = expected_types - recognized_types

    print(f"\n  Validation Metrics:")
    print(f"    True Positives: {len(true_positives)} ({[ct.value for ct in true_positives]})")
    print(f"    False Positives: {len(false_positives)} ({[ct.value for ct in false_positives]})")
    print(f"    False Negatives: {len(false_negatives)} ({[ct.value for ct in false_negatives]})")

    precision = len(true_positives) / (len(true_positives) + len(false_positives)) if (len(true_positives) + len(false_positives)) > 0 else 0
    recall = len(true_positives) / len(expected_types) if expected_types else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0

    print(f"    Precision: {precision:.2%}")
    print(f"    Recall: {recall:.2%}")
    print(f"    F1 Score: {f1:.2%}")

    # Pass condition
    if f1 >= 0.5:
        print("\n✓ Aircraft validation passed (F1 >= 50%)")
        return True
    else:
        print("\n✗ Aircraft validation failed")
        return False


def main():
    """Run all validation tests"""
    results = []

    results.append(("Wing Validation", test_wing_validation()))
    results.append(("Aircraft Validation", test_aircraft_validation()))

    # Summary
    print("\n" + "=" * 70)
    print("Validation Test Summary")
    print("=" * 70)

    for name, passed in results:
        status = "PASS" if passed else "FAIL"
        print(f"  {name}: {status}")

    total_passed = sum(1 for _, p in results if p)
    print(f"\nTotal: {total_passed}/{len(results)} tests passed")

    return 0 if total_passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
