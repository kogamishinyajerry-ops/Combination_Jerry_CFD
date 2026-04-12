"""blockMeshDict writer for simple-geometry MVP cases."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Sequence

from .base import BaseWriter
from ..schemas import CaseWriteContext, DirectoryWriteResult, FileWriteResult, WriteStatus


class BlockMeshDictWriter(BaseWriter):
    """Write `system/blockMeshDict` when the case plan requests a simple-geometry MVP mesh."""

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        system_dir = self._create_directory(ctx, "system")
        spec = self._resolve_simple_geometry_spec(ctx)
        if spec is None:
            return DirectoryWriteResult(
                directory="system",
                file_results=[],
                total_files=0,
                successful=0,
                failed=0,
            )

        result = self._write_file(
            system_dir / "blockMeshDict",
            self._generate_block_mesh_content(spec),
            ctx,
        )
        return DirectoryWriteResult(
            directory="system",
            file_results=[result],
            total_files=1,
            successful=1 if result.status == WriteStatus.SUCCESS else 0,
            failed=1 if result.status == WriteStatus.FAILED else 0,
        )

    def get_directory_name(self) -> str:
        return "system"

    def _resolve_simple_geometry_spec(self, ctx: CaseWriteContext) -> Dict[str, Any] | None:
        mesh_inputs = ctx.case_plan.get("mesh_inputs") or {}
        mesh_strategy = mesh_inputs.get("mesh_strategy") or {}
        metadata = mesh_strategy.get("metadata") or {}
        simple_geometry = metadata.get("simple_geometry") or {}
        if simple_geometry.get("fixture_type") not in {
            "straight_pipe",
            "elbow_duct",
            "nozzle",
            "backward_facing_step",
            "backward_facing_step_benchmark",
            "lid_driven_cavity",
            "simple_bluff_body",
            "simple_airfoil_extrusion",
        }:
            return None
        return simple_geometry

    def _generate_block_mesh_content(self, spec: Dict[str, Any]) -> str:
        fixture_type = spec.get("fixture_type")
        if fixture_type == "straight_pipe":
            return self._generate_straight_pipe_content(spec)
        if fixture_type == "elbow_duct":
            return self._generate_elbow_duct_content(spec)
        if fixture_type == "nozzle":
            return self._generate_nozzle_content(spec)
        if fixture_type == "backward_facing_step":
            return self._generate_backward_facing_step_content(spec)
        if fixture_type == "backward_facing_step_benchmark":
            return self._generate_backward_facing_step_content(spec)
        if fixture_type == "lid_driven_cavity":
            return self._generate_lid_driven_cavity_content(spec)
        if fixture_type == "simple_bluff_body":
            return self._generate_simple_bluff_body_content(spec)
        if fixture_type == "simple_airfoil_extrusion":
            return self._generate_simple_airfoil_extrusion_content(spec)
        raise ValueError(f"Unsupported simple-geometry fixture_type for blockMeshDict: {fixture_type}")

    def _format_grading_component(self, value: Any) -> str:
        if value is None:
            return "1"
        if isinstance(value, (int, float)):
            numeric = float(value)
            return str(int(numeric)) if numeric.is_integer() else f"{numeric:g}"
        if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
            items = list(value)
            if len(items) != 3:
                raise ValueError("Nested simpleGrading components must contain exactly 3 values")
            inner = " ".join(self._format_grading_component(item) for item in items)
            return f"({inner})"
        raise TypeError(f"Unsupported simpleGrading component: {value!r}")

    def _format_simple_grading(self, x: Any = 1, y: Any = 1, z: Any = 1) -> str:
        return (
            "simpleGrading "
            f"({self._format_grading_component(x)} "
            f"{self._format_grading_component(y)} "
            f"{self._format_grading_component(z)})"
        )

    def _generate_straight_pipe_content(self, spec: Dict[str, Any]) -> str:
        pipe_length = float(spec.get("pipe_length_m", 1.0))
        pipe_radius = float(spec.get("pipe_radius_m", 0.05))
        patch_names = spec.get("patch_names") or {}
        inlet_name = patch_names.get("inlet", "inlet")
        outlet_name = patch_names.get("outlet", "outlet")
        wall_name = patch_names.get("wall", "walls")

        block_mesh = spec.get("block_mesh") or {}
        axial_cells = int(block_mesh.get("axial_cells", 40))
        transverse_cells = int(block_mesh.get("radial_cells", 8))
        axial_grading = block_mesh.get("axial_grading", 1)

        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="blockMeshDict",
                location="system",
            ),
            "// Straight-pipe MVP uses a structured rectangular proxy so the first",
            "// end-to-end demo stays deterministic and fast to debug.",
            "",
            "convertToMeters 1.0;",
            "",
            "vertices",
            "(",
            f"    (0 {-pipe_radius} {-pipe_radius})",
            f"    (0 {pipe_radius} {-pipe_radius})",
            f"    (0 {pipe_radius} {pipe_radius})",
            f"    (0 {-pipe_radius} {pipe_radius})",
            f"    ({pipe_length} {-pipe_radius} {-pipe_radius})",
            f"    ({pipe_length} {pipe_radius} {-pipe_radius})",
            f"    ({pipe_length} {pipe_radius} {pipe_radius})",
            f"    ({pipe_length} {-pipe_radius} {pipe_radius})",
            ");",
            "",
            "blocks",
            "(",
            f"    hex (0 1 2 3 4 5 6 7) ({axial_cells} {transverse_cells} {transverse_cells}) {self._format_simple_grading(axial_grading, 1, 1)}",
            ");",
            "",
            "edges",
            "(",
            ");",
            "",
            "boundary",
            "(",
            f"    {inlet_name}",
            "    {",
            "        type patch;",
            "        faces",
            "        (",
            "            (0 3 2 1)",
            "        );",
            "    }",
            "",
            f"    {outlet_name}",
            "    {",
            "        type patch;",
            "        faces",
            "        (",
            "            (4 5 6 7)",
            "        );",
            "    }",
            "",
            f"    {wall_name}",
            "    {",
            "        type wall;",
            "        faces",
            "        (",
            "            (0 1 5 4)",
            "            (1 2 6 5)",
            "            (2 3 7 6)",
            "            (3 0 4 7)",
            "        );",
            "    }",
            ");",
            "",
            "mergePatchPairs",
            "(",
            ");",
            "",
            self._format_foam_footer(),
        ]
        return "\n".join(lines)

    def _generate_elbow_duct_content(self, spec: Dict[str, Any]) -> str:
        inlet_leg_length = float(spec.get("inlet_leg_length_m", 0.6))
        outlet_leg_length = float(spec.get("outlet_leg_length_m", 0.6))
        duct_width = float(spec.get("duct_width_m", 0.1))
        half_width = duct_width / 2.0

        patch_names = spec.get("patch_names") or {}
        inlet_name = patch_names.get("inlet", "inlet")
        outlet_name = patch_names.get("outlet", "outlet")
        wall_name = patch_names.get("wall", "walls")

        block_mesh = spec.get("block_mesh") or {}
        inlet_leg_cells = int(block_mesh.get("inlet_leg_cells", 24))
        bend_cells = int(block_mesh.get("bend_cells", 8))
        outlet_leg_cells = int(block_mesh.get("outlet_leg_cells", 24))
        transverse_cells = int(block_mesh.get("transverse_cells", 6))
        inlet_leg_grading = block_mesh.get("inlet_leg_grading", 1)
        bend_grading = block_mesh.get("bend_grading", 1)
        outlet_leg_x_grading = block_mesh.get("outlet_leg_x_grading", 1)
        outlet_leg_y_grading = block_mesh.get("outlet_leg_y_grading", 1)

        x0 = 0.0
        x1 = inlet_leg_length
        x2 = inlet_leg_length + duct_width
        y0 = 0.0
        y1 = duct_width
        y2 = duct_width + outlet_leg_length
        z0 = -half_width
        z1 = half_width

        vertices = [
            (x0, y0, z0),
            (x1, y0, z0),
            (x2, y0, z0),
            (x0, y1, z0),
            (x1, y1, z0),
            (x2, y1, z0),
            (x0, y2, z0),
            (x1, y2, z0),
            (x2, y2, z0),
            (x0, y0, z1),
            (x1, y0, z1),
            (x2, y0, z1),
            (x0, y1, z1),
            (x1, y1, z1),
            (x2, y1, z1),
            (x0, y2, z1),
            (x1, y2, z1),
            (x2, y2, z1),
        ]

        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="blockMeshDict",
                location="system",
            ),
            "// Elbow-duct MVP uses a structured L-shaped rectangular proxy so the",
            "// second end-to-end demo stays deterministic, auditable, and fast to debug.",
            "",
            "convertToMeters 1.0;",
            "",
            "vertices",
            "(",
        ]
        for x, y, z in vertices:
            lines.append(f"    ({x} {y} {z})")
        lines.extend(
            [
                ");",
                "",
                "blocks",
                "(",
                f"    hex (0 1 4 3 9 10 13 12) ({inlet_leg_cells} {transverse_cells} {transverse_cells}) {self._format_simple_grading(inlet_leg_grading, 1, 1)}",
                f"    hex (1 2 5 4 10 11 14 13) ({bend_cells} {transverse_cells} {transverse_cells}) {self._format_simple_grading(bend_grading, 1, 1)}",
                f"    hex (4 5 8 7 13 14 17 16) ({bend_cells} {outlet_leg_cells} {transverse_cells}) {self._format_simple_grading(outlet_leg_x_grading, outlet_leg_y_grading, 1)}",
                ");",
                "",
                "edges",
                "(",
                ");",
                "",
                "boundary",
                "(",
                f"    {inlet_name}",
                "    {",
                "        type patch;",
                "        faces",
                "        (",
                "            (0 3 12 9)",
                "        );",
                "    }",
                "",
                f"    {outlet_name}",
                "    {",
                "        type patch;",
                "        faces",
                "        (",
                "            (7 8 17 16)",
                "        );",
                "    }",
                "",
                f"    {wall_name}",
                "    {",
                "        type wall;",
                "        faces",
                "        (",
                "            (0 1 10 9)",
                "            (3 4 13 12)",
                "            (0 3 4 1)",
                "            (9 10 13 12)",
                "            (1 2 11 10)",
                "            (2 5 14 11)",
                "            (1 4 5 2)",
                "            (10 11 14 13)",
                "            (4 7 16 13)",
                "            (5 8 17 14)",
                "            (4 5 8 7)",
                "            (13 14 17 16)",
                "        );",
                "    }",
                ");",
                "",
                "mergePatchPairs",
                "(",
                ");",
                "",
                self._format_foam_footer(),
            ]
        )
        return "\n".join(lines)

    def _generate_nozzle_content(self, spec: Dict[str, Any]) -> str:
        length = float(spec.get("length_m", 0.9))
        inlet_radius = float(spec.get("inlet_radius_m", 0.06))
        outlet_radius = float(spec.get("outlet_radius_m", 0.03))

        patch_names = spec.get("patch_names") or {}
        inlet_name = patch_names.get("inlet", "inlet")
        outlet_name = patch_names.get("outlet", "outlet")
        wall_name = patch_names.get("wall", "walls")

        block_mesh = spec.get("block_mesh") or {}
        axial_cells = int(block_mesh.get("axial_cells", 56))
        transverse_cells = int(block_mesh.get("radial_cells", 10))
        axial_grading = block_mesh.get("axial_grading", 1)

        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="blockMeshDict",
                location="system",
            ),
            "// Nozzle MVP uses a structured tapered rectangular proxy so the",
            "// third end-to-end demo stays deterministic, auditable, and fast to debug.",
            "",
            "convertToMeters 1.0;",
            "",
            "vertices",
            "(",
            f"    (0 {-inlet_radius} {-inlet_radius})",
            f"    (0 {inlet_radius} {-inlet_radius})",
            f"    (0 {inlet_radius} {inlet_radius})",
            f"    (0 {-inlet_radius} {inlet_radius})",
            f"    ({length} {-outlet_radius} {-outlet_radius})",
            f"    ({length} {outlet_radius} {-outlet_radius})",
            f"    ({length} {outlet_radius} {outlet_radius})",
            f"    ({length} {-outlet_radius} {outlet_radius})",
            ");",
            "",
            "blocks",
            "(",
            f"    hex (0 1 2 3 4 5 6 7) ({axial_cells} {transverse_cells} {transverse_cells}) {self._format_simple_grading(axial_grading, 1, 1)}",
            ");",
            "",
            "edges",
            "(",
            ");",
            "",
            "boundary",
            "(",
            f"    {inlet_name}",
            "    {",
            "        type patch;",
            "        faces",
            "        (",
            "            (0 3 2 1)",
            "        );",
            "    }",
            "",
            f"    {outlet_name}",
            "    {",
            "        type patch;",
            "        faces",
            "        (",
            "            (4 5 6 7)",
            "        );",
            "    }",
            "",
            f"    {wall_name}",
            "    {",
            "        type wall;",
            "        faces",
            "        (",
            "            (0 1 5 4)",
            "            (1 2 6 5)",
            "            (2 3 7 6)",
            "            (3 0 4 7)",
            "        );",
            "    }",
            ");",
            "",
            "mergePatchPairs",
            "(",
            ");",
            "",
            self._format_foam_footer(),
        ]
        return "\n".join(lines)

    def _generate_backward_facing_step_content(self, spec: Dict[str, Any]) -> str:
        upstream_length = float(spec.get("upstream_length_m", 0.4))
        downstream_length = float(spec.get("downstream_length_m", 1.2))
        inlet_channel_height = float(spec.get("inlet_channel_height_m", 0.08))
        step_height = float(spec.get("step_height_m", 0.04))
        spanwise_width = float(spec.get("spanwise_width_m", 0.08))
        total_height = inlet_channel_height + step_height
        half_span = spanwise_width / 2.0

        patch_names = spec.get("patch_names") or {}
        inlet_name = patch_names.get("inlet", "inlet")
        outlet_name = patch_names.get("outlet", "outlet")
        wall_name = patch_names.get("wall", "walls")
        front_back_name = patch_names.get("front_and_back")

        block_mesh = spec.get("block_mesh") or {}
        upstream_cells = int(block_mesh.get("upstream_cells", 20))
        downstream_cells = int(block_mesh.get("downstream_cells", 52))
        lower_channel_cells = int(block_mesh.get("lower_channel_cells", 6))
        upper_channel_cells = int(block_mesh.get("upper_channel_cells", 8))
        spanwise_cells = int(block_mesh.get("spanwise_cells", 6))
        planar_2d_proxy = bool(block_mesh.get("planar_2d_proxy")) or bool(front_back_name)
        upstream_grading = block_mesh.get("upstream_grading", 1)
        downstream_lower_grading = block_mesh.get("downstream_lower_grading", 1)
        downstream_upper_grading = block_mesh.get("downstream_upper_grading", 1)

        x0 = 0.0
        x1 = upstream_length
        x2 = upstream_length + downstream_length
        y0 = 0.0
        y1 = step_height
        y2 = total_height
        z0 = -half_span
        z1 = half_span

        vertices = [
            (x0, y0, z0),
            (x1, y0, z0),
            (x2, y0, z0),
            (x0, y1, z0),
            (x1, y1, z0),
            (x2, y1, z0),
            (x0, y2, z0),
            (x1, y2, z0),
            (x2, y2, z0),
            (x0, y0, z1),
            (x1, y0, z1),
            (x2, y0, z1),
            (x0, y1, z1),
            (x1, y1, z1),
            (x2, y1, z1),
            (x0, y2, z1),
            (x1, y2, z1),
            (x2, y2, z1),
        ]

        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="blockMeshDict",
                location="system",
            ),
            "// Backward-facing-step MVP uses a structured three-block sudden-expansion",
            "// proxy so the internal-flow separation demo stays deterministic and auditable.",
            "",
            "convertToMeters 1.0;",
            "",
            "vertices",
            "(",
        ]
        for x, y, z in vertices:
            lines.append(f"    ({x} {y} {z})")
        lines.extend(
            [
                ");",
                "",
                "blocks",
                "(",
                f"    hex (3 4 7 6 12 13 16 15) ({upstream_cells} {upper_channel_cells} {spanwise_cells}) {self._format_simple_grading(upstream_grading, 1, 1)}",
                f"    hex (1 2 5 4 10 11 14 13) ({downstream_cells} {lower_channel_cells} {spanwise_cells}) {self._format_simple_grading(downstream_lower_grading, 1, 1)}",
                f"    hex (4 5 8 7 13 14 17 16) ({downstream_cells} {upper_channel_cells} {spanwise_cells}) {self._format_simple_grading(downstream_upper_grading, 1, 1)}",
                ");",
                "",
                "edges",
                "(",
                ");",
                "",
                "boundary",
                "(",
                f"    {inlet_name}",
                "    {",
                "        type patch;",
                "        faces",
                "        (",
                "            (3 6 15 12)",
                "        );",
                "    }",
                "",
                f"    {outlet_name}",
                "    {",
                "        type patch;",
                "        faces",
                "        (",
                "            (2 5 14 11)",
                "            (5 8 17 14)",
                "        );",
                "    }",
                "",
                f"    {wall_name}",
                "    {",
                "        type wall;",
                "        faces",
                "        (",
                "            (3 4 13 12)",
                "            (6 7 16 15)",
                "            (7 8 17 16)",
                "            (1 2 11 10)",
                "            (1 4 13 10)",
            "        );",
            "    }",
            ]
        )
        if not planar_2d_proxy:
            lines.extend(
                [
                    "            (3 4 7 6)",
                    "            (12 13 16 15)",
                    "            (1 2 5 4)",
                    "            (10 11 14 13)",
                    "            (4 5 8 7)",
                    "            (13 14 17 16)",
                ]
            )
        lines.extend(
            [
                "        );",
                "    }",
                "",
            ]
        )
        if planar_2d_proxy:
            empty_name = front_back_name or "frontAndBack"
            lines.extend(
                [
                    f"    {empty_name}",
                    "    {",
                    "        type empty;",
                    "        faces",
                    "        (",
                    "            (3 4 7 6)",
                    "            (12 13 16 15)",
                    "            (1 2 5 4)",
                    "            (10 11 14 13)",
                    "            (4 5 8 7)",
                    "            (13 14 17 16)",
                    "        );",
                    "    }",
                    "",
                ]
            )
        lines.extend(
            [
                ");",
                "",
                "mergePatchPairs",
                "(",
                ");",
                "",
                self._format_foam_footer(),
            ]
        )
        return "\n".join(lines)

    def _generate_lid_driven_cavity_content(self, spec: Dict[str, Any]) -> str:
        cavity_length = float(spec.get("cavity_length_m", 1.0))
        cavity_height = float(spec.get("cavity_height_m", cavity_length))
        spanwise_width = float(spec.get("spanwise_width_m", 0.01))
        half_span = spanwise_width / 2.0

        patch_names = spec.get("patch_names") or {}
        lid_name = patch_names.get("lid", "lid")
        bottom_name = patch_names.get("bottom_wall", "bottomWall")
        left_name = patch_names.get("left_wall", "leftWall")
        right_name = patch_names.get("right_wall", "rightWall")
        front_back_name = patch_names.get("front_and_back", "frontAndBack")

        block_mesh = spec.get("block_mesh") or {}
        x_cells = int(block_mesh.get("x_cells", block_mesh.get("nx", 64)))
        y_cells = int(block_mesh.get("y_cells", block_mesh.get("ny", x_cells)))
        spanwise_cells = int(block_mesh.get("spanwise_cells", block_mesh.get("nz", 1)))
        x_grading = block_mesh.get("x_grading", 1)
        y_grading = block_mesh.get("y_grading", 1)
        z_grading = block_mesh.get("z_grading", 1)

        vertices = [
            (0.0, 0.0, -half_span),
            (cavity_length, 0.0, -half_span),
            (cavity_length, cavity_height, -half_span),
            (0.0, cavity_height, -half_span),
            (0.0, 0.0, half_span),
            (cavity_length, 0.0, half_span),
            (cavity_length, cavity_height, half_span),
            (0.0, cavity_height, half_span),
        ]

        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="blockMeshDict",
                location="system",
            ),
            "// Lid-driven-cavity Phase 1 uses a single structured square cavity",
            "// with empty front/back patches so the first runnable benchmark stays minimal and explicit.",
            "",
            "convertToMeters 1.0;",
            "",
            "vertices",
            "(",
        ]
        for x, y, z in vertices:
            lines.append(f"    ({x} {y} {z})")
        lines.extend(
            [
                ");",
                "",
                "blocks",
                "(",
                f"    hex (0 1 2 3 4 5 6 7) ({x_cells} {y_cells} {spanwise_cells}) {self._format_simple_grading(x_grading, y_grading, z_grading)}",
                ");",
                "",
                "edges",
                "(",
                ");",
                "",
                "boundary",
                "(",
                f"    {lid_name}",
                "    {",
                "        type wall;",
                "        faces",
                "        (",
                "            (3 2 6 7)",
                "        );",
                "    }",
                "",
                f"    {bottom_name}",
                "    {",
                "        type wall;",
                "        faces",
                "        (",
                "            (0 4 5 1)",
                "        );",
                "    }",
                "",
                f"    {left_name}",
                "    {",
                "        type wall;",
                "        faces",
                "        (",
                "            (0 3 7 4)",
                "        );",
                "    }",
                "",
                f"    {right_name}",
                "    {",
                "        type wall;",
                "        faces",
                "        (",
                "            (1 5 6 2)",
                "        );",
                "    }",
                "",
                f"    {front_back_name}",
                "    {",
                "        type empty;",
                "        faces",
                "        (",
                "            (0 1 2 3)",
                "            (4 7 6 5)",
                "        );",
                "    }",
                ");",
                "",
                "mergePatchPairs",
                "(",
                ");",
                "",
                self._format_foam_footer(),
            ]
        )
        return "\n".join(lines)

    def _generate_simple_bluff_body_content(self, spec: Dict[str, Any]) -> str:
        body_size = float(spec.get("body_size_m", 0.1))
        upstream_length = float(spec.get("upstream_length_m", 0.6))
        downstream_length = float(spec.get("downstream_length_m", 1.2))
        domain_half_height = float(spec.get("domain_half_height_m", 0.4))
        spanwise_thickness = float(spec.get("spanwise_thickness_m", 0.02))
        half_body = body_size / 2.0
        half_span = spanwise_thickness / 2.0

        patch_names = spec.get("patch_names") or {}
        inlet_name = patch_names.get("inlet", "inlet")
        outlet_name = patch_names.get("outlet", "outlet")
        wall_name = patch_names.get("wall", "walls")
        symmetry_top_name = patch_names.get("symmetry_top", "symmetryTop")
        symmetry_bottom_name = patch_names.get("symmetry_bottom", "symmetryBottom")
        front_back_name = patch_names.get("front_and_back", "frontAndBack")

        block_mesh = spec.get("block_mesh") or {}
        upstream_cells = int(block_mesh.get("upstream_cells", 24))
        body_cells = int(block_mesh.get("body_cells", 8))
        downstream_cells = int(block_mesh.get("downstream_cells", 48))
        outer_cross_stream_cells = int(block_mesh.get("outer_cross_stream_cells", 20))
        body_cross_stream_cells = int(block_mesh.get("body_cross_stream_cells", 8))
        spanwise_cells = int(block_mesh.get("spanwise_cells", 1))
        x_gradings = [
            block_mesh.get("upstream_x_grading", 1),
            block_mesh.get("body_x_grading", 1),
            block_mesh.get("downstream_x_grading", 1),
        ]
        y_gradings = [
            block_mesh.get("lower_outer_y_grading", 1),
            block_mesh.get("body_y_grading", 1),
            block_mesh.get("upper_outer_y_grading", 1),
        ]

        x_coords = [-upstream_length, -half_body, half_body, downstream_length]
        y_coords = [-domain_half_height, -half_body, half_body, domain_half_height]
        z_coords = [-half_span, half_span]

        def vertex_id(i: int, j: int, k: int) -> int:
            return k * 16 + j * 4 + i

        def hex_block(i: int, j: int) -> str:
            nx = [upstream_cells, body_cells, downstream_cells][i]
            ny = [outer_cross_stream_cells, body_cross_stream_cells, outer_cross_stream_cells][j]
            return (
                f"    hex ({vertex_id(i, j, 0)} {vertex_id(i + 1, j, 0)} "
                f"{vertex_id(i + 1, j + 1, 0)} {vertex_id(i, j + 1, 0)} "
                f"{vertex_id(i, j, 1)} {vertex_id(i + 1, j, 1)} "
                f"{vertex_id(i + 1, j + 1, 1)} {vertex_id(i, j + 1, 1)}) "
                f"({nx} {ny} {spanwise_cells}) {self._format_simple_grading(x_gradings[i], y_gradings[j], 1)}"
            )

        vertices = []
        for k in range(2):
            for j in range(4):
                for i in range(4):
                    vertices.append((x_coords[i], y_coords[j], z_coords[k]))

        inlet_faces = [
            f"            ({vertex_id(0, 0, 0)} {vertex_id(0, 1, 0)} {vertex_id(0, 1, 1)} {vertex_id(0, 0, 1)})",
            f"            ({vertex_id(0, 1, 0)} {vertex_id(0, 2, 0)} {vertex_id(0, 2, 1)} {vertex_id(0, 1, 1)})",
            f"            ({vertex_id(0, 2, 0)} {vertex_id(0, 3, 0)} {vertex_id(0, 3, 1)} {vertex_id(0, 2, 1)})",
        ]
        outlet_faces = [
            f"            ({vertex_id(3, 0, 0)} {vertex_id(3, 0, 1)} {vertex_id(3, 1, 1)} {vertex_id(3, 1, 0)})",
            f"            ({vertex_id(3, 1, 0)} {vertex_id(3, 1, 1)} {vertex_id(3, 2, 1)} {vertex_id(3, 2, 0)})",
            f"            ({vertex_id(3, 2, 0)} {vertex_id(3, 2, 1)} {vertex_id(3, 3, 1)} {vertex_id(3, 3, 0)})",
        ]
        symmetry_bottom_faces = [
            f"            ({vertex_id(0, 0, 0)} {vertex_id(1, 0, 0)} {vertex_id(1, 0, 1)} {vertex_id(0, 0, 1)})",
            f"            ({vertex_id(1, 0, 0)} {vertex_id(2, 0, 0)} {vertex_id(2, 0, 1)} {vertex_id(1, 0, 1)})",
            f"            ({vertex_id(2, 0, 0)} {vertex_id(3, 0, 0)} {vertex_id(3, 0, 1)} {vertex_id(2, 0, 1)})",
        ]
        symmetry_top_faces = [
            f"            ({vertex_id(0, 3, 0)} {vertex_id(0, 3, 1)} {vertex_id(1, 3, 1)} {vertex_id(1, 3, 0)})",
            f"            ({vertex_id(1, 3, 0)} {vertex_id(1, 3, 1)} {vertex_id(2, 3, 1)} {vertex_id(2, 3, 0)})",
            f"            ({vertex_id(2, 3, 0)} {vertex_id(2, 3, 1)} {vertex_id(3, 3, 1)} {vertex_id(3, 3, 0)})",
        ]

        active_blocks = (
            (0, 0),
            (1, 0),
            (2, 0),
            (0, 1),
            (2, 1),
            (0, 2),
            (1, 2),
            (2, 2),
        )
        front_back_faces = []
        for i, j in active_blocks:
            front_back_faces.append(
                f"            ({vertex_id(i, j, 0)} {vertex_id(i + 1, j, 0)} {vertex_id(i + 1, j + 1, 0)} {vertex_id(i, j + 1, 0)})"
            )
            front_back_faces.append(
                f"            ({vertex_id(i, j, 1)} {vertex_id(i, j + 1, 1)} {vertex_id(i + 1, j + 1, 1)} {vertex_id(i + 1, j, 1)})"
            )

        wall_faces = [
            f"            ({vertex_id(1, 1, 0)} {vertex_id(2, 1, 0)} {vertex_id(2, 1, 1)} {vertex_id(1, 1, 1)})",
            f"            ({vertex_id(1, 2, 0)} {vertex_id(1, 2, 1)} {vertex_id(2, 2, 1)} {vertex_id(2, 2, 0)})",
            f"            ({vertex_id(1, 1, 0)} {vertex_id(1, 1, 1)} {vertex_id(1, 2, 1)} {vertex_id(1, 2, 0)})",
            f"            ({vertex_id(2, 1, 0)} {vertex_id(2, 2, 0)} {vertex_id(2, 2, 1)} {vertex_id(2, 1, 1)})",
        ]

        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="blockMeshDict",
                location="system",
            ),
            "// Simple bluff-body MVP uses a structured 2D square-cylinder proxy inside",
            "// a runtime-owned outer box so the first external-flow demo stays deterministic.",
            "",
            "convertToMeters 1.0;",
            "",
            "vertices",
            "(",
        ]
        for x, y, z in vertices:
            lines.append(f"    ({x} {y} {z})")
        lines.extend(
            [
                ");",
                "",
                "blocks",
                "(",
                hex_block(0, 0),
                hex_block(1, 0),
                hex_block(2, 0),
                hex_block(0, 1),
                hex_block(2, 1),
                hex_block(0, 2),
                hex_block(1, 2),
                hex_block(2, 2),
                ");",
                "",
                "edges",
                "(",
                ");",
                "",
                "boundary",
                "(",
                f"    {inlet_name}",
                "    {",
                "        type patch;",
                "        faces",
                "        (",
                *inlet_faces,
                "        );",
                "    }",
                "",
                f"    {outlet_name}",
                "    {",
                "        type patch;",
                "        faces",
                "        (",
                *outlet_faces,
                "        );",
                "    }",
                "",
                f"    {symmetry_top_name}",
                "    {",
                "        type symmetry;",
                "        faces",
                "        (",
                *symmetry_top_faces,
                "        );",
                "    }",
                "",
                f"    {symmetry_bottom_name}",
                "    {",
                "        type symmetry;",
                "        faces",
                "        (",
                *symmetry_bottom_faces,
                "        );",
                "    }",
                "",
                f"    {front_back_name}",
                "    {",
                "        type empty;",
                "        faces",
                "        (",
                *front_back_faces,
                "        );",
                "    }",
                "",
                f"    {wall_name}",
                "    {",
                "        type wall;",
                "        faces",
                "        (",
                *wall_faces,
                "        );",
                "    }",
                ");",
                "",
                "mergePatchPairs",
                "(",
                ");",
                "",
                self._format_foam_footer(),
            ]
        )
        return "\n".join(lines)

    def _generate_simple_airfoil_extrusion_content(self, spec: Dict[str, Any]) -> str:
        chord_length = float(spec.get("chord_length_m", 0.3))
        max_thickness = float(spec.get("max_thickness_m", 0.04))
        upstream_length = float(spec.get("upstream_length_m", 0.8))
        downstream_length = float(spec.get("downstream_length_m", 1.6))
        domain_half_height = float(spec.get("domain_half_height_m", 0.35))
        spanwise_thickness = float(spec.get("spanwise_thickness_m", 0.02))
        half_chord = chord_length / 2.0
        half_thickness = max_thickness / 2.0
        half_span = spanwise_thickness / 2.0

        patch_names = spec.get("patch_names") or {}
        inlet_name = patch_names.get("inlet", "inlet")
        outlet_name = patch_names.get("outlet", "outlet")
        wall_name = patch_names.get("wall", "walls")
        symmetry_top_name = patch_names.get("symmetry_top", "symmetryTop")
        symmetry_bottom_name = patch_names.get("symmetry_bottom", "symmetryBottom")
        front_back_name = patch_names.get("front_and_back", "frontAndBack")

        block_mesh = spec.get("block_mesh") or {}
        upstream_cells = int(block_mesh.get("upstream_cells", 28))
        chord_cells = int(block_mesh.get("chord_cells", 16))
        downstream_cells = int(block_mesh.get("downstream_cells", 56))
        outer_cross_stream_cells = int(block_mesh.get("outer_cross_stream_cells", 18))
        body_cross_stream_cells = int(block_mesh.get("body_cross_stream_cells", 6))
        spanwise_cells = int(block_mesh.get("spanwise_cells", 1))
        x_gradings = [
            block_mesh.get("upstream_x_grading", 1),
            block_mesh.get("chord_x_grading", 1),
            block_mesh.get("downstream_x_grading", 1),
        ]
        y_gradings = [
            block_mesh.get("lower_outer_y_grading", 1),
            block_mesh.get("body_y_grading", 1),
            block_mesh.get("upper_outer_y_grading", 1),
        ]

        x_coords = [-upstream_length, -half_chord, half_chord, downstream_length]
        y_coords = [-domain_half_height, -half_thickness, half_thickness, domain_half_height]
        z_coords = [-half_span, half_span]

        def vertex_id(i: int, j: int, k: int) -> int:
            return k * 16 + j * 4 + i

        def hex_block(i: int, j: int) -> str:
            nx = [upstream_cells, chord_cells, downstream_cells][i]
            ny = [outer_cross_stream_cells, body_cross_stream_cells, outer_cross_stream_cells][j]
            return (
                f"    hex ({vertex_id(i, j, 0)} {vertex_id(i + 1, j, 0)} "
                f"{vertex_id(i + 1, j + 1, 0)} {vertex_id(i, j + 1, 0)} "
                f"{vertex_id(i, j, 1)} {vertex_id(i + 1, j, 1)} "
                f"{vertex_id(i + 1, j + 1, 1)} {vertex_id(i, j + 1, 1)}) "
                f"({nx} {ny} {spanwise_cells}) {self._format_simple_grading(x_gradings[i], y_gradings[j], 1)}"
            )

        vertices = []
        for k in range(2):
            for j in range(4):
                for i in range(4):
                    vertices.append((x_coords[i], y_coords[j], z_coords[k]))

        inlet_faces = [
            f"            ({vertex_id(0, 0, 0)} {vertex_id(0, 1, 0)} {vertex_id(0, 1, 1)} {vertex_id(0, 0, 1)})",
            f"            ({vertex_id(0, 1, 0)} {vertex_id(0, 2, 0)} {vertex_id(0, 2, 1)} {vertex_id(0, 1, 1)})",
            f"            ({vertex_id(0, 2, 0)} {vertex_id(0, 3, 0)} {vertex_id(0, 3, 1)} {vertex_id(0, 2, 1)})",
        ]
        outlet_faces = [
            f"            ({vertex_id(3, 0, 0)} {vertex_id(3, 0, 1)} {vertex_id(3, 1, 1)} {vertex_id(3, 1, 0)})",
            f"            ({vertex_id(3, 1, 0)} {vertex_id(3, 1, 1)} {vertex_id(3, 2, 1)} {vertex_id(3, 2, 0)})",
            f"            ({vertex_id(3, 2, 0)} {vertex_id(3, 2, 1)} {vertex_id(3, 3, 1)} {vertex_id(3, 3, 0)})",
        ]
        symmetry_bottom_faces = [
            f"            ({vertex_id(0, 0, 0)} {vertex_id(1, 0, 0)} {vertex_id(1, 0, 1)} {vertex_id(0, 0, 1)})",
            f"            ({vertex_id(1, 0, 0)} {vertex_id(2, 0, 0)} {vertex_id(2, 0, 1)} {vertex_id(1, 0, 1)})",
            f"            ({vertex_id(2, 0, 0)} {vertex_id(3, 0, 0)} {vertex_id(3, 0, 1)} {vertex_id(2, 0, 1)})",
        ]
        symmetry_top_faces = [
            f"            ({vertex_id(0, 3, 0)} {vertex_id(0, 3, 1)} {vertex_id(1, 3, 1)} {vertex_id(1, 3, 0)})",
            f"            ({vertex_id(1, 3, 0)} {vertex_id(1, 3, 1)} {vertex_id(2, 3, 1)} {vertex_id(2, 3, 0)})",
            f"            ({vertex_id(2, 3, 0)} {vertex_id(2, 3, 1)} {vertex_id(3, 3, 1)} {vertex_id(3, 3, 0)})",
        ]

        active_blocks = (
            (0, 0),
            (1, 0),
            (2, 0),
            (0, 1),
            (2, 1),
            (0, 2),
            (1, 2),
            (2, 2),
        )
        front_back_faces = []
        for i, j in active_blocks:
            front_back_faces.append(
                f"            ({vertex_id(i, j, 0)} {vertex_id(i + 1, j, 0)} {vertex_id(i + 1, j + 1, 0)} {vertex_id(i, j + 1, 0)})"
            )
            front_back_faces.append(
                f"            ({vertex_id(i, j, 1)} {vertex_id(i, j + 1, 1)} {vertex_id(i + 1, j + 1, 1)} {vertex_id(i + 1, j, 1)})"
            )

        wall_faces = [
            f"            ({vertex_id(1, 1, 0)} {vertex_id(2, 1, 0)} {vertex_id(2, 1, 1)} {vertex_id(1, 1, 1)})",
            f"            ({vertex_id(1, 2, 0)} {vertex_id(1, 2, 1)} {vertex_id(2, 2, 1)} {vertex_id(2, 2, 0)})",
            f"            ({vertex_id(1, 1, 0)} {vertex_id(1, 1, 1)} {vertex_id(1, 2, 1)} {vertex_id(1, 2, 0)})",
            f"            ({vertex_id(2, 1, 0)} {vertex_id(2, 2, 0)} {vertex_id(2, 2, 1)} {vertex_id(2, 1, 1)})",
        ]

        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="blockMeshDict",
                location="system",
            ),
            "// Simple airfoil-extrusion MVP uses a structured 2D thin-plate proxy inside",
            "// a runtime-owned outer box so the second external-flow demo stays deterministic.",
            "",
            "convertToMeters 1.0;",
            "",
            "vertices",
            "(",
        ]
        for x, y, z in vertices:
            lines.append(f"    ({x} {y} {z})")
        lines.extend(
            [
                ");",
                "",
                "blocks",
                "(",
                hex_block(0, 0),
                hex_block(1, 0),
                hex_block(2, 0),
                hex_block(0, 1),
                hex_block(2, 1),
                hex_block(0, 2),
                hex_block(1, 2),
                hex_block(2, 2),
                ");",
                "",
                "edges",
                "(",
                ");",
                "",
                "boundary",
                "(",
                f"    {inlet_name}",
                "    {",
                "        type patch;",
                "        faces",
                "        (",
                *inlet_faces,
                "        );",
                "    }",
                "",
                f"    {outlet_name}",
                "    {",
                "        type patch;",
                "        faces",
                "        (",
                *outlet_faces,
                "        );",
                "    }",
                "",
                f"    {symmetry_top_name}",
                "    {",
                "        type symmetry;",
                "        faces",
                "        (",
                *symmetry_top_faces,
                "        );",
                "    }",
                "",
                f"    {symmetry_bottom_name}",
                "    {",
                "        type symmetry;",
                "        faces",
                "        (",
                *symmetry_bottom_faces,
                "        );",
                "    }",
                "",
                f"    {front_back_name}",
                "    {",
                "        type empty;",
                "        faces",
                "        (",
                *front_back_faces,
                "        );",
                "    }",
                "",
                f"    {wall_name}",
                "    {",
                "        type wall;",
                "        faces",
                "        (",
                *wall_faces,
                "        );",
                "    }",
                ");",
                "",
                "mergePatchPairs",
                "(",
                ");",
                "",
                self._format_foam_footer(),
            ]
        )
        return "\n".join(lines)
