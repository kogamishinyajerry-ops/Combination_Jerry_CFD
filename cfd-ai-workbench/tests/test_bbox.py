#!/usr/bin/env python3
"""Test bounding box calculation methods"""

import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import cadquery as cq

# Create a simple box
box = cq.Workplane().box(3, 0.15, 1.5)

# Method 1: CadQuery's bounding box
print("Method 1: CadQuery BoundingBox")
try:
    bbox = box.BoundingBox()
    print(f"  x_min: {bbox.xmin}, x_max: {bbox.xmax}")
    print(f"  y_min: {bbox.ymin}, y_max: {bbox.ymax}")
    print(f"  z_min: {bbox.zmin}, z_max: {bbox.zmax}")
    print(f"  X span: {bbox.xmax - bbox.xmin}")
    print(f"  Y span: {bbox.ymax - bbox.ymin}")
    print(f"  Z span: {bbox.zmax - bbox.zmin}")
except Exception as e:
    print(f"  Error: {e}")

# Method 2: OCP Bnd_Box
print("\nMethod 2: OCP Bnd_Box + BRepBndLib")
try:
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    ocp_shape = box.val().wrapped if hasattr(box.val(), 'wrapped') else box.val()
    bbox = Bnd_Box()
    BRepBndLib.Add_s(ocp_shape, bbox)
    xmin, ymin, zmin, xmax, ymax, zmax = bbox.Get()
    print(f"  x_min: {xmin}, x_max: {xmax}")
    print(f"  y_min: {ymin}, y_max: {ymax}")
    print(f"  z_min: {zmin}, z_max: {zmax}")
    print(f"  X span: {xmax - xmin}")
    print(f"  Y span: {ymax - ymin}")
    print(f"  Z span: {zmax - zmin}")
except Exception as e:
    print(f"  Error: {e}")

# Method 3: Using compound iterator
print("\nMethod 3: Using face-level bounding boxes")
try:
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_FACE

    ocp_shape = box.val().wrapped if hasattr(box.val(), 'wrapped') else box.val()
    exp = TopExp_Explorer(ocp_shape, TopAbs_FACE)

    all_xmin, all_ymin, all_zmin = [], [], []
    all_xmax, all_ymax, all_zmax = [], [], []

    face_count = 0
    while exp.More():
        face = exp.Current()
        bbox = Bnd_Box()
        BRepBndLib.Add_s(face, bbox)
        xmin, ymin, zmin, xmax, ymax, zmax = bbox.Get()
        all_xmin.append(xmin)
        all_ymin.append(ymin)
        all_zmin.append(zmin)
        all_xmax.append(xmax)
        all_ymax.append(ymax)
        all_zmax.append(zmax)
        face_count += 1
        exp.Next()

    print(f"  Processed {face_count} faces")
    if all_xmin:
        print(f"  Overall X: {min(all_xmin):.3f} to {max(all_xmax):.3f}, span: {max(all_xmax) - min(all_xmin):.3f}")
        print(f"  Overall Y: {min(all_ymin):.3f} to {max(all_ymax):.3f}, span: {max(all_ymax) - min(all_ymin):.3f}")
        print(f"  Overall Z: {min(all_zmin):.3f} to {max(all_zmax):.3f}, span: {max(all_zmax) - min(all_zmin):.3f}")
except Exception as e:
    print(f"  Error: {e}")
    import traceback
    traceback.print_exc()
