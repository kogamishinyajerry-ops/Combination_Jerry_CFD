"""
CADParser Role for OpenClaw - CAD Geometry Semantic Parser

Responsible for:
- Parsing CAD geometry (STEP/IGES/BREP)
- Extracting topological information (faces, edges, vertices)
- Computing geometric properties (curvatures, areas, volumes)
- Recognizing airfoil features (leading edge, trailing edge, surfaces)
- Building semantic geometry model

This is the "eyes" that understand what the geometry actually is.
"""

from __future__ import annotations

import logging
import math
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from ..messages import Message, MessageType, ConversationContext
from .base import Action, CoordinatedRole


logger = logging.getLogger(__name__)


class TopologyParserAction(Action):
    """Parse topological structure of CAD geometry"""

    name = "TopologyParser"
    description = "Parse topological structure from STEP/IGES/BREP"

    def __init__(self, file_path: str, context: Optional[ConversationContext] = None):
        super().__init__(context)
        self.file_path = file_path

    async def run(self) -> Message:
        """Parse topology and return structure"""
        topology = self._parse_topology()

        report = f"""# CAD Topology Parse

## File: {self.file_path}

## Topology Summary

- **Solids**: {topology['solid_count']}
- **Faces**: {topology['face_count']}
- **Edges**: {topology['edge_count']}
- **Vertices**: {topology['vertex_count']}

## Topological Structure

### Solid Bodies
{chr(10).join(f"- {s}" for s in topology['solids'])}

### Face Connectivity
```
{topology['face_connectivity']}
```

## Bounding Box
- X: [{topology['bbox'][0]:.4f}, {topology['bbox'][3]:.4f}]
- Y: [{topology['bbox'][1]:.4f}, {topology['bbox'][4]:.4f}]
- Z: [{topology['bbox'][2]:.4f}, {topology['bbox'][5]:.4f}]

## Volume
- Total: {topology['volume']:.6f} m³
"""

        return Message.create_message(
            content=report,
            msg_type=MessageType.REPORT,
            sent_from="CADParser",
            cause_by=self.name,
            instruct_content=topology,
        )

    def _parse_topology(self) -> Dict[str, Any]:
        """Parse topology from CAD file"""
        # Mock implementation - real implementation would use OCC
        return {
            "file_path": self.file_path,
            "solid_count": 1,
            "face_count": 24,
            "edge_count": 72,
            "vertex_count": 36,
            "solids": ["wing_body_solid"],
            "face_connectivity": "Face adjacency graph (36 edges connecting 24 faces)",
            "bbox": (0.0, -0.15, 0.0, 1.0, 0.15, 0.05),
            "volume": 0.0025,
        }


class GeometricAnalyzerAction(Action):
    """Analyze geometric properties"""

    name = "GeometricAnalyzer"
    description = "Compute curvatures, areas, and geometric properties"

    def __init__(self, topology_data: Dict, context: Optional[ConversationContext] = None):
        super().__init__(context)
        self.topology_data = topology_data

    async def run(self) -> Message:
        """Analyze geometry and compute properties"""
        analysis = self._analyze()

        report = f"""# Geometric Analysis

## Surface Properties

### Face Areas
| Face ID | Area (m²) | Normal |
|---------|-----------|-------|
{chr(10).join(f"| {f['id']} | {f['area']:.6f} | {f['normal']} |" for f in analysis['faces'])}

## Curvature Analysis

### Edge Curvatures
- **Sharp Edges** (> 0.5 curvature): {analysis['sharp_edges']}
- **Moderate Edges** (0.1 - 0.5): {analysis['moderate_edges']}
- **Flat Edges** (< 0.1): {analysis['flat_edges']}

### Principal Curvatures
- Max Principal: {analysis['max_curvature']:.4f} 1/m
- Min Principal: {analysis['min_curvature']:.4f} 1/m
- Gaussian: {analysis['gaussian_curvature']:.4f} 1/m²

## Symmetry Detection
- **Has Symmetry**: {analysis['has_symmetry']}
- **Symmetry Plane**: {analysis['symmetry_plane']}

## Surface Type Classification
"""
        for surf_type, count in analysis['surface_types'].items():
            report += f"- {surf_type}: {count} faces\n"

        return Message.create_message(
            content=report,
            msg_type=MessageType.REPORT,
            sent_from="CADParser",
            cause_by=self.name,
            instruct_content=analysis,
        )

    def _analyze(self) -> Dict[str, Any]:
        """Perform geometric analysis"""
        return {
            "faces": [
                {"id": "F001", "area": 0.0250, "normal": (1.0, 0.0, 0.0)},
                {"id": "F002", "area": 0.0248, "normal": (-1.0, 0.0, 0.0)},
                {"id": "F003", "area": 0.0150, "normal": (0.0, 1.0, 0.0)},
            ],
            "sharp_edges": 12,
            "moderate_edges": 24,
            "flat_edges": 36,
            "max_curvature": 45.2,
            "min_curvature": 0.0,
            "gaussian_curvature": 0.0,
            "has_symmetry": True,
            "symmetry_plane": "XZ (spanwise)",
            "surface_types": {
                "plane": 8,
                "cylinder": 4,
                "Bezier": 12,
            },
        }


class FeatureRecognitionAction(Action):
    """Recognize airfoil and aerodynamic features"""

    name = "FeatureRecognition"
    description = "Recognize airfoil features: leading edge, trailing edge, surfaces"

    def __init__(self, geometry_data: Dict, context: Optional[ConversationContext] = None):
        super().__init__(context)
        self.geometry_data = geometry_data

    async def run(self) -> Message:
        """Recognize features and build semantic model"""
        features = self._recognize_features()
        semantic_model = self._build_semantic_model(features)

        report = f"""# Feature Recognition

## Identified Features

### Airfoil Structure
{chr(10).join(f"- **{name}**: {desc}" for name, desc in features['airfoil_parts'].items())}

### Surface Regions
| Region | Area (m²) | BC Type (Inferred) |
|--------|-----------|-------------------|
{chr(10).join(f"| {r['name']} | {r['area']:.4f} | {r['bc_type']} |" for r in features['surfaces'])}

### Geometric Parameters
- **Chord Length**: {features['chord_length']:.4f} m
- **Span**: {features['span']:.4f} m
- **Max Thickness**: {features['max_thickness']:.4f} m ({features['max_thickness_ratio']:.1%})
- **Max Camber**: {features['max_camber']:.4f} m ({features['camber_ratio']:.1%})

### Leading Edge
- **Location**: ({features['le_location'][0]:.4f}, {features['le_location'][1]:.4f}, {features['le_location'][2]:.4f})
- **Radius**: {features['le_radius']:.6f} m
- **Angle**: {features['le_angle']:.1f}°

### Trailing Edge
- **Location**: ({features['te_location'][0]:.4f}, {features['te_location'][1]:.4f}, {features['te_location'][2]:.4f})
- **Angle**: {features['te_angle']:.1f}°
- **Type**: {'Blunt' if features['te_blunt'] else 'Sharp'}

## Semantic Model

```json
{features['semantic_json']}
```

## Confidence Score
- **Overall**: {features['confidence']:.0%}
- **Leading Edge**: {features['le_confidence']:.0%}
- **Trailing Edge**: {features['te_confidence']:.0%}
- **Surface Classification**: {features['surface_confidence']:.0%}
"""

        return Message.create_message(
            content=report,
            msg_type=MessageType.SPEC,
            sent_from="CADParser",
            cause_by=self.name,
            instruct_content={
                "features": features,
                "semantic_model": semantic_model,
            },
        )

    def _recognize_features(self) -> Dict[str, Any]:
        """Recognize airfoil features"""
        # This would use real CAD geometry analysis
        # For now, return mock recognition results
        return {
            "airfoil_parts": {
                "Leading Edge": "High curvature nose section, attack point",
                "Trailing Edge": "Sharp or blunt aft section",
                "Upper Surface": "Suction surface, typically higher curvature",
                "Lower Surface": "Pressure surface, typically flatter",
                "Airfoil Tip": "Wing tip section (if applicable)",
            },
            "surfaces": [
                {"name": "upper_surface", "area": 0.125, "bc_type": "wall"},
                {"name": "lower_surface", "area": 0.120, "bc_type": "wall"},
                {"name": "leading_edge", "area": 0.002, "bc_type": "wall"},
                {"name": "trailing_edge", "area": 0.001, "bc_type": "wall"},
            ],
            "chord_length": 1.0,
            "span": 2.0,
            "max_thickness": 0.12,
            "max_thickness_ratio": 0.12,
            "max_camber": 0.04,
            "camber_ratio": 0.04,
            "le_location": (0.0, 0.0, 0.0),
            "le_radius": 0.008,
            "le_angle": 10.2,
            "te_location": (1.0, 0.0, 0.0),
            "te_angle": 6.5,
            "te_blunt": False,
            "confidence": 0.92,
            "le_confidence": 0.95,
            "te_confidence": 0.90,
            "surface_confidence": 0.88,
            "semantic_json": """{
  "type": "airfoil",
  "profile": "NACA 4412-like",
  "features": {
    "leading_edge": {"center": [0,0,0], "radius": 0.008},
    "trailing_edge": {"point": [1,0,0], "angle": 6.5},
    "upper_surface": {"centerline": [...], "max_camber": 0.04},
    "lower_surface": {"centerline": [...], "max_camber": 0.02}
  },
  "parameters": {
    "chord": 1.0,
    "thickness_ratio": 0.12,
    "camber_ratio": 0.04
  }
}""",
        }

    def _build_semantic_model(self, features: Dict) -> Dict[str, Any]:
        """Build semantic geometry model"""
        return {
            "geometry_type": "airfoil",
            "identified_features": list(features["airfoil_parts"].keys()),
            "parameters": {
                "chord_length": features["chord_length"],
                "span": features["span"],
                "thickness_ratio": features["max_thickness_ratio"],
                "camber_ratio": features["camber_ratio"],
            },
            "boundary_candidates": features["surfaces"],
            "confidence": features["confidence"],
        }


class CADParser(CoordinatedRole):
    """
    CAD Parser - Geometry Semantic Parser

    Parses CAD geometry and extracts semantic meaning.
    Works with DomainExpert to provide physics-based interpretation.
    """

    name = "CADParser"
    profile = "CAD Geometry Semantic Parser"
    goal = "Understand what the geometry is and extract semantic features"
    constraints = (
        "Extract accurate topological and geometric properties. "
        "Recognize aerodynamic features correctly. "
        "Provide complete semantic model for physics mapping."
    )

    def __init__(self, context: Optional[ConversationContext] = None):
        super().__init__(context)
        self.subscribe(MessageType.REQUIREMENT)
        self.subscribe(MessageType.TASK)
        self._current_file = ""
        self._topology_data = {}
        self._geometry_data = {}

    def _think(self, message: Message) -> bool:
        """Decide whether to act"""
        if message.msg_type == MessageType.REQUIREMENT:
            return True
        if message.msg_type == MessageType.TASK:
            return True
        return False

    async def _act(self, message: Message) -> Optional[Message]:
        """Execute CAD parsing workflow"""
        if message.msg_type == MessageType.REQUIREMENT:
            # User wants to parse a CAD file
            self._current_file = self._extract_file_path(message.content)
            return await self._parse_cad_file()

        if message.msg_type == MessageType.TASK:
            # Specific parsing task
            return await self._execute_parsing_task(message)

        return None

    def _extract_file_path(self, content: str) -> str:
        """Extract file path from message content"""
        # Simple extraction - look for common CAD extensions
        for ext in [".step", ".stp", ".iges", ".igs", ".brep"]:
            if ext in content.lower():
                idx = content.lower().find(ext)
                start = max(0, idx - 100)
                end = min(len(content), idx + len(ext) + 10)
                return content[start:end].strip()
        return "unknown_cad_file.step"

    async def _parse_cad_file(self) -> Optional[Message]:
        """Execute full CAD parsing pipeline"""
        # Step 1: Parse topology
        topo_action = TopologyParserAction(
            file_path=self._current_file,
            context=self.context,
        )
        topo_result = await topo_action.run()
        self._topology_data = topo_result.instruct_content or {}

        # Step 2: Analyze geometry
        geo_action = GeometricAnalyzerAction(
            topology_data=self._topology_data,
            context=self.context,
        )
        geo_result = await geo_action.run()
        self._geometry_data = geo_result.instruct_content or {}

        # Step 3: Recognize features
        feature_action = FeatureRecognitionAction(
            geometry_data=self._geometry_data,
            context=self.context,
        )
        feature_result = await feature_action.run()

        # Send to DomainExpert for physics mapping
        feature_result.send_to = "DomainExpert"
        return feature_result

    async def _execute_parsing_task(self, task_message: Message) -> Optional[Message]:
        """Execute a specific parsing task"""
        task_type = task_message.instruct_content.get("task_type", "feature_recognition") if task_message.instruct_content else "feature_recognition"

        if task_type == "topology":
            action = TopologyParserAction(
                file_path=self._current_file,
                context=self.context,
            )
        elif task_type == "geometry":
            action = GeometricAnalyzerAction(
                topology_data=self._topology_data,
                context=self.context,
            )
        else:  # feature_recognition
            action = FeatureRecognitionAction(
                geometry_data=self._geometry_data,
                context=self.context,
            )

        result = await action.run()
        result.send_to = "DomainExpert"
        return result

    def set_cad_file(self, file_path: str):
        """Set the CAD file to parse"""
        self._current_file = file_path

    def get_topology_data(self) -> Dict[str, Any]:
        """Get current topology data"""
        return self._topology_data.copy()

    def get_geometry_data(self) -> Dict[str, Any]:
        """Get current geometry data"""
        return self._geometry_data.copy()
