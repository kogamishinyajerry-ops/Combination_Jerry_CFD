"""Case Planning Rules"""

from typing import Dict, Any, List

from ..schemas import CaseType


class CasePlanningRules:
    """Rules for case planning"""

    def __init__(self, config=None):
        self.config = config

    def detect_case_type_from_patch_map(self, patch_map: Dict[str, Any]) -> CaseType:
        """Detect case type from patch map"""
        patches = patch_map.get("patches", [])

        # Check for inlet/outlet patches
        has_inlet = any(self._is_inlet_patch(p) for p in patches)
        has_outlet = any(self._is_outlet_patch(p) for p in patches)

        # Check for farfield indicator
        has_farfield = any(
            "farfield" in p.get("patch_name", "").lower() or
            "external" in p.get("patch_name", "").lower()
            for p in patches
        )

        if has_farfield or (has_inlet and has_outlet):
            return CaseType.EXTERNAL_FLOW_STEADY
        else:
            return CaseType.INTERNAL_FLOW_STEADY

    def _is_inlet_patch(self, patch: Dict[str, Any]) -> bool:
        """Check if patch is an inlet"""
        patch_type = patch.get("patch_type", "").lower()
        patch_name = patch.get("patch_name", "").lower()
        return (
            patch_type == "inlet" or
            "inlet" in patch_name
        )

    def _is_outlet_patch(self, patch: Dict[str, Any]) -> bool:
        """Check if patch is an outlet"""
        patch_type = patch.get("patch_type", "").lower()
        patch_name = patch.get("patch_name", "").lower()
        return (
            patch_type == "outlet" or
            "outlet" in patch_name
        )

    def validate_case_type_for_solver(
        self,
        case_type: CaseType,
        solver: str,
    ) -> tuple[bool, List[str]]:
        """Validate if case type is supported by solver"""
        errors = []

        # v1 supports both case types with simpleFoam
        if solver == "simpleFoam":
            return True, []

        # Reserved solvers
        if solver == "pimpleFoam":
            errors.append("pimpleFoam is reserved in v1")

        return len(errors) == 0, errors

    def get_default_boundary_conditions_for_case_type(
        self,
        case_type: CaseType,
    ) -> Dict[str, Any]:
        """Get default boundary conditions for a case type"""
        if case_type == CaseType.EXTERNAL_FLOW_STEADY:
            return {
                "inlet": {"U": 10.0},
                "outlet": {"p": 0.0},
                "walls": {"U": 0.0},
                "farfield": {"U": 10.0},
            }
        elif case_type == CaseType.INTERNAL_FLOW_STEADY:
            return {
                "inlet": {"U": 1.0},
                "outlet": {"p": 0.0},
                "walls": {"U": 0.0},
            }
        else:
            return {}

    def get_turbulence_model_for_case_type(
        self,
        case_type: CaseType,
    ) -> str:
        """Get recommended turbulence model for case type"""
        # v1 defaults
        return "kEpsilon"
