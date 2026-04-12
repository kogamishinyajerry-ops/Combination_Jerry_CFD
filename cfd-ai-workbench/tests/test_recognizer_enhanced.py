#!/usr/bin/env python3
"""
Test script for Enhanced Component Recognition

Demonstrates the improved component recognition with:
- Component merging logic
- Spatial consistency validation
- Enhanced confidence scoring
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import cadquery as cq
from services.cad_semantic_parser import ComponentRecognizer, AircraftAssembly

def create_test_wing():
    """Create a simplified wing geometry for testing"""
    # Create a wing-like box (span > chord > thickness)
    wing = cq.Workplane().box(3.0, 0.15, 1.5)  # chord, thickness, span
    return wing

def create_multi_component_assembly():
    """
    Create a multi-component test geometry with:
    - Main wing (2 segments that should merge)
    - Horizontal stabilizer
    - Vertical stabilizer
    - Fuselage
    """
    aircraft = cq.Workplane()

    # Main wing - two segments at different Y positions
    wing1 = cq.Workplane().box(3.0, 0.15, 1.5)
    wing1_right = cq.Workplane().center(0, -1).workplane().add(wing1.val())
    aircraft = aircraft.union(wing1_right)

    wing2_left = cq.Workplane().center(0, 1).workplane().box(3.0, 0.15, 1.5)
    aircraft = aircraft.union(wing2_left)

    # Horizontal stabilizer (at X = -4, rear of aircraft)
    h_stab = cq.Workplane().center(-4, 0).workplane().box(1.5, 0.08, 1.0)
    aircraft = aircraft.union(h_stab)

    # Vertical stabilizer (at X = -4, elevated)
    # First create at origin, then move up and back
    v_stab = cq.Workplane().box(1.5, 0.08, 1.5)
    v_stab_pos = cq.Workplane().center(-4, 0.75).workplane().add(v_stab.val())
    aircraft = aircraft.union(v_stab_pos)

    # Fuselage (central body)
    fuselage = cq.Workplane().box(8.0, 1.0, 1.0)
    aircraft = aircraft.union(fuselage)

    return aircraft

def main():
    print("=" * 70)
    print("Enhanced Component Recognition Test")
    print("=" * 70)

    # Test 1: Single wing component
    print("\n[Test 1] Single Wing Recognition")
    print("-" * 70)
    wing = create_test_wing()
    recognizer = ComponentRecognizer(merge_components=True)
    assembly = recognizer.recognize_from_shape(wing, "SingleWing")
    print(f"Recognized: {len(assembly.components)} components")
    for name, comp in assembly.components.items():
        print(f"  - {name}: {comp.component_type.value} (confidence: {comp.confidence:.2%})")

    # Test 2: Multi-component assembly with merging
    print("\n[Test 2] Multi-Component Assembly (with Merging)")
    print("-" * 70)
    multi = create_multi_component_assembly()
    recognizer = ComponentRecognizer(merge_components=True)
    assembly = recognizer.recognize_from_shape(multi, "TestAircraft")

    print(f"Recognized {len(assembly.components)} components:")
    print(f"Overall confidence: {assembly.recognition_confidence:.2%}")
    print(f"Recognition coverage: {assembly.recognition_coverage:.2%}")
    print()

    # Group by component type
    by_type = {}
    for name, comp in assembly.components.items():
        ctype = comp.component_type.value
        if ctype not in by_type:
            by_type[ctype] = []
        by_type[ctype].append((name, comp))

    for ctype, items in sorted(by_type.items()):
        print(f"\n{ctype.upper()}:")
        for name, comp in items:
            merged_flag = " [MERGED]" if "merged" in comp.recognition_method else ""
            print(f"  - {name}:")
            print(f"      Confidence: {comp.confidence:.2%}{merged_flag}")
            span_str = f"{comp.span:.2f}m" if comp.span else "N/A"
            chord_str = f"{comp.chord_length:.2f}m" if comp.chord_length else "N/A"
            print(f"      Span: {span_str}, Chord: {chord_str}")
            if comp.notes:
                print(f"      Features: {', '.join(comp.notes)}")

    # Assembly properties
    print(f"\nAssembly Properties:")
    print(f"  Overall length: {assembly.overall_length:.2f}m")
    print(f"  Overall span: {assembly.overall_span:.2f}m")
    print(f"  Overall height: {assembly.overall_height:.2f}m")
    print(f"  Wing area: {assembly.wing_area:.2f}m²")

    # Lifting surfaces
    print(f"\nLifting surfaces: {assembly.lifting_surfaces}")

    print("\n" + "=" * 70)
    print("Test Complete")
    print("=" * 70)

    # Return success if we recognized at least 3 components
    return 0 if len(assembly.components) >= 3 else 1

if __name__ == "__main__":
    sys.exit(main())
