#!/usr/bin/env python3
"""Debug test for component recognition"""

import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import cadquery as cq

def create_test_geometry():
    """Create multi-component test geometry"""
    aircraft = cq.Workplane()

    # Main wing
    wing1 = cq.Workplane().box(3.0, 0.15, 1.5)
    wing1_right = cq.Workplane().center(0, -1).workplane().add(wing1.val())
    aircraft = aircraft.union(wing1_right)

    # Fuselage
    fuselage = cq.Workplane().box(8.0, 1.0, 1.0)
    aircraft = aircraft.union(fuselage)

    return aircraft

def main():
    shape = create_test_geometry()

    # Extract regions manually to debug
    from services.cad_semantic_parser.component_recognizer import ComponentRecognizer
    import logging

    # Enable debug logging
    logging.basicConfig(level=logging.DEBUG)

    recognizer = ComponentRecognizer(merge_components=True)
    faces = recognizer._extract_faces(shape)

    print(f"Extracted {len(faces)} faces")
    print("\nFace details:")
    for i, f in enumerate(faces[:10]):  # First 10
        print(f"  Face {i}: area={f['area']:.3f}, centroid={f['centroid']}")
        if f.get('face_bbox'):
            bbox = f['face_bbox']
            span_x = bbox[3] - bbox[0]
            span_y = bbox[4] - bbox[1]
            span_z = bbox[5] - bbox[2]
            print(f"    BBox spans: X={span_x:.2f}, Y={span_y:.2f}, Z={span_z:.2f}")
        else:
            print(f"    BBox: None (using centroid only)")

    regions = recognizer._segment_faces(faces, shape)
    print(f"\nSegmented into {len(regions)} regions")

    for i, r in enumerate(regions):
        bbox = r.bounding_box
        span_x = bbox[3] - bbox[0]
        span_y = bbox[4] - bbox[1]
        span_z = bbox[5] - bbox[2]
        thickness = min(span_x, span_y, span_z)
        max_dim = max(span_x, span_y, span_z)
        thickness_ratio = thickness / max_dim if max_dim > 0 else 0

        print(f"\n  Region {i}:")
        print(f"    Area: {r.area:.3f}")
        print(f"    Centroid: {r.centroid}")
        print(f"    Spans: X={span_x:.2f}, Y={span_y:.2f}, Z={span_z:.2f}")
        print(f"    Thickness ratio: {thickness_ratio:.3f}")
        print(f"    Face types: {r.face_types}")

    # Detect coordinate system
    coord_system = recognizer._detect_coordinate_system(regions)
    print(f"\nCoordinate system: {coord_system}")

    return 0

if __name__ == "__main__":
    sys.exit(main())
