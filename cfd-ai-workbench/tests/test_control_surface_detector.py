#!/usr/bin/env python3
"""
Test script for Control Surface Detection (Phase F.2)

Tests the enhanced control surface detection system.
"""

import sys
from pathlib import Path
from typing import List, Dict, Any, Tuple

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.cad_semantic_parser.control_surface_detector import (
    ControlSurfaceDetector,
    ControlSurfaceResult,
    HingeLine,
)
from services.cad_semantic_parser.aircraft_components import (
    AircraftComponentType,
    ComponentFeatures,
)


def create_mock_hinge_lines() -> List[HingeLine]:
    """Create mock hinge lines for testing"""
    hinge_lines = [
        # Trailing edge flap hinge (spanwise, at rear of wing)
        HingeLine(
            start_point=(1.5, -1.0, 0),
            end_point=(1.5, 1.0, 0),
            length=2.0,
            orientation="spanwise",
            confidence=0.9,
        ),
        # Another flap hinge (parallel)
        HingeLine(
            start_point=(1.5, -0.9, 0.05),
            end_point=(1.5, 0.9, 0.05),
            length=1.8,
            orientation="spanwise",
            confidence=0.88,
        ),
    ]
    return hinge_lines


def create_mock_components() -> Dict[str, Any]:
    """Create mock known components for testing"""
    # Main wing component
    wing = ComponentFeatures(
        component_type=AircraftComponentType.WING_MAIN,
        name="wing_main",
        chord_length=3.0,
        span=12.0,
        thickness_ratio=0.12,
        centroid=(0, 0, 0),
        bounding_box=(-1.5, -0.15, -6.0, 1.5, 0.15, 6.0),
        confidence=0.9,
    )

    return {"wing_main": wing}


def test_hinge_detection():
    """Test hinge line detection"""
    print("=" * 70)
    print("Test: Hinge Line Detection")
    print("=" * 70)

    detector = ControlSurfaceDetector()

    # Test distance calculation
    p1 = (0, 0, 0)
    p2 = (3, 4, 0)
    dist = detector._distance(p1, p2)
    print(f"Distance between {p1} and {p2}: {dist:.2f}")
    assert abs(dist - 5.0) < 0.01, "Distance calculation failed"
    print("✓ Distance calculation correct")

    # Test midpoint calculation
    mid = detector._midpoint(p1, p2)
    print(f"Midpoint: {mid}")
    assert abs(mid[0] - 1.5) < 0.01, "Midpoint X failed"
    assert abs(mid[1] - 2.0) < 0.01, "Midpoint Y failed"
    print("✓ Midpoint calculation correct")

    # Test vector calculation
    vec = detector._vector_from_points(p1, p2)
    print(f"Vector: {vec}")
    assert abs(vec[0] - 3.0) < 0.01, "Vector X failed"
    assert abs(vec[1] - 4.0) < 0.01, "Vector Y failed"
    print("✓ Vector calculation correct")

    return True


def test_hinge_grouping():
    """Test hinge line grouping"""
    print("\n" + "=" * 70)
    print("Test: Hinge Line Grouping")
    print("=" * 70)

    detector = ControlSurfaceDetector()
    hinge_lines = create_mock_hinge_lines()

    # Test if hinges should be grouped
    should_group = detector._should_group_hinges(hinge_lines[0], hinge_lines[1])
    print(f"Hinges should be grouped: {should_group}")
    assert should_group, "Parallel nearby hinges should be grouped"
    print("✓ Hinge grouping logic correct")

    return True


def test_control_surface_classification():
    """Test control surface classification"""
    print("\n" + "=" * 70)
    print("Test: Control Surface Classification")
    print("=" * 70)

    detector = ControlSurfaceDetector()
    hinge_lines = create_mock_hinge_lines()
    known_components = create_mock_components()

    # Classify the hinge group
    result = detector._classify_control_surface(
        hinge_lines,
        known_components,
    )

    if result:
        print(f"\nDetected Control Surface:")
        print(f"  Type: {result.component_type.value}")
        print(f"  Name: {result.name}")
        print(f"  Confidence: {result.confidence:.2%}")
        print(f"  Span: {result.span:.2f}m")
        print(f"  Chord: {result.chord:.2f}m")
        print(f"  Area: {result.area:.2f}m²")
        print(f"  Deflection range: {result.deflection_range}")
        print(f"  Parent: {result.parent_component}")
        print(f"  Features: {', '.join(result.features)}")
        print(f"  Detection method: {result.detection_method}")

        # Verify expected properties
        assert result.component_type in [
            AircraftComponentType.FLAP_TE,
            AircraftComponentType.AILERON,
        ], "Should detect flap or aileron"
        print("\n✓ Classification correct")

        return True
    else:
        print("✗ No control surface detected")
        return False


def main():
    """Run all tests"""
    print("\n" + "=" * 70)
    print("Control Surface Detection Tests (Phase F.2)")
    print("=" * 70)

    tests = [
        test_hinge_detection,
        test_hinge_grouping,
        test_control_surface_classification,
    ]

    results = []
    for test in tests:
        try:
            result = test()
            results.append((test.__name__, result))
        except Exception as e:
            print(f"\n✗ Test failed with error: {e}")
            import traceback
            traceback.print_exc()
            results.append((test.__name__, False))

    # Summary
    print("\n" + "=" * 70)
    print("Test Summary")
    print("=" * 70)
    passed = sum(1 for _, r in results if r)
    total = len(results)

    for name, result in results:
        status = "PASS" if result else "FAIL"
        print(f"  {name}: {status}")

    print(f"\nTotal: {passed}/{total} tests passed")

    if passed == total:
        print("\n✓ All tests passed!")
        return 0
    else:
        print(f"\n✗ {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
