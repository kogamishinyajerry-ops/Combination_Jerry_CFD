"""Boundary Reporter - Reports on boundary condition status"""

from typing import Dict, Any, List
from .readiness import BoundaryReadinessReporter


class BoundaryConditionReporter:
    """
    Reports on boundary condition specification status.

    Provides detailed information about:
    - Which patches have BCs defined
    - Which patches are missing BCs
    - Which BCs have unresolved values
    - Overall BC readiness
    """

    def __init__(self):
        self.readiness_reporter = BoundaryReadinessReporter()

    def generate_boundary_report(
        self,
        boundary_conditions: List[Dict[str, Any]],
        patch_map: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Generate comprehensive boundary condition report.

        Args:
            boundary_conditions: BC specs from case_plan
            patch_map: Patch map from Step 4

        Returns:
            Report dictionary with detailed BC status
        """
        readiness_report = self.readiness_reporter.generate_report(
            boundary_conditions, patch_map
        )

        # Enhance with additional details
        report = {
            "readiness": readiness_report,
            "by_role": self._group_by_role(boundary_conditions),
            "by_field": self._group_by_field(boundary_conditions),
            "unresolved_summary": self._summarize_unresolved(boundary_conditions),
        }

        return report

    def _group_by_role(
        self,
        boundary_conditions: List[Dict[str, Any]],
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Group boundary conditions by role (inlet, outlet, wall, etc.)"""
        by_role: Dict[str, List[Dict[str, Any]]] = {}

        for bc in boundary_conditions:
            role = bc.get("role", "unknown")
            if role not in by_role:
                by_role[role] = []

            by_role[role].append({
                "patch_name": bc.get("patch_name"),
                "field": bc.get("field_name"),
                "value": bc.get("value"),
                "has_unresolved": bool(bc.get("unresolved_items")),
            })

        return by_role

    def _group_by_field(
        self,
        boundary_conditions: List[Dict[str, Any]],
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Group boundary conditions by field (U, p, k, epsilon, nut)"""
        by_field: Dict[str, List[Dict[str, Any]]] = {}

        for bc in boundary_conditions:
            field = bc.get("field_name", "unknown")
            if field not in by_field:
                by_field[field] = []

            by_field[field].append({
                "patch_name": bc.get("patch_name"),
                "role": bc.get("role"),
                "value": bc.get("value"),
                "bc_type": bc.get("bc_type"),
            })

        return by_field

    def _summarize_unresolved(
        self,
        boundary_conditions: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Summarize unresolved boundary condition items"""
        unresolved_items = []

        for bc in boundary_conditions:
            if bc.get("unresolved_items"):
                for item in bc["unresolved_items"]:
                    unresolved_items.append({
                        "patch": bc.get("patch_name"),
                        "field": bc.get("field_name"),
                        "missing": item,
                    })

        return {
            "total_unresolved": len(unresolved_items),
            "items": unresolved_items,
        }

    def format_report_text(self, report: Dict[str, Any]) -> str:
        """Format report as human-readable text"""
        lines = ["=" * 60]
        lines.append("BOUNDARY CONDITION REPORT")
        lines.append("=" * 60)

        readiness = report.get("readiness", {})
        lines.append(f"\nTotal patches: {readiness.get('total_patches', 0)}")
        lines.append(f"Patches with BC: {readiness.get('patches_with_bc', 0)}")
        lines.append(f"Patches without BC: {readiness.get('patches_without_bc', 0)}")
        lines.append(f"Ready: {'YES' if readiness.get('ready') else 'NO'}")

        # Missing BCs
        missing = readiness.get("missing_bc_list", [])
        if missing:
            lines.append("\nPatches missing BCs:")
            for patch in missing:
                lines.append(f"  - {patch['patch_name']} ({patch['patch_type']})")

        # Incomplete BCs
        incomplete = readiness.get("incomplete_bc_list", [])
        if incomplete:
            lines.append("\nPatches with incomplete BCs:")
            for patch in incomplete:
                lines.append(f"  - {patch['patch_name']}: {patch['unresolved_items']}")

        # By role
        by_role = report.get("by_role", {})
        if by_role:
            lines.append("\nBoundary conditions by role:")
            for role, bcs in by_role.items():
                lines.append(f"\n  {role}:")
                for bc in bcs:
                    status = " [INCOMPLETE]" if bc["has_unresolved"] else ""
                    lines.append(f"    - {bc['patch_name']}: {bc['field']} = {bc['value']}{status}")

        lines.append("\n" + "=" * 60)

        return "\n".join(lines)
