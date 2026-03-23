"""Boundary Mapper - Converts Step 4 patch_map to OpenFOAM boundary conditions"""

from typing import Dict, Any, List, Optional

from ..schemas import (
    BoundaryRole,
    FieldType,
    BCType,
    BoundaryConditionSpec,
    PatchType,
)


class BoundaryMapper:
    """Maps Step 4 patch_map entries to OpenFOAM boundary conditions"""

    # Mapping from Step 4 patch types to OpenFOAM boundary roles
    PATCH_TYPE_TO_ROLE = {
        PatchType.INLET: BoundaryRole.INLET,
        PatchType.OUTLET: BoundaryRole.OUTLET,
        PatchType.WALL: BoundaryRole.WALL,
        PatchType.SYMMETRY: BoundaryRole.SYMMETRY,
        PatchType.EMPTY: BoundaryRole.EMPTY,
        PatchType.UNKNOWN: BoundaryRole.WALL,  # Default unknown to wall
    }

    # Mapping from boundary roles to required fields
    ROLE_TO_FIELDS = {
        BoundaryRole.INLET: [FieldType.U],
        BoundaryRole.OUTLET: [FieldType.P],
        BoundaryRole.WALL: [FieldType.U],
        BoundaryRole.SYMMETRY: [FieldType.U],
        BoundaryRole.EMPTY: [],
    }

    # Default field values based on boundary role
    DEFAULT_FIELD_VALUES = {
        (BoundaryRole.INLET, FieldType.U): 10.0,  # m/s
        (BoundaryRole.OUTLET, FieldType.P): 0.0,   # Pa
        (BoundaryRole.WALL, FieldType.U): 0.0,    # m/s (no-slip)
        (BoundaryRole.SYMMETRY, FieldType.U): 0.0,
    }

    # Default BC types
    DEFAULT_BC_TYPES = {
        (BoundaryRole.INLET, FieldType.U): BCType.FIXED_VALUE,
        (BoundaryRole.OUTLET, FieldType.P): BCType.FIXED_VALUE,
        (BoundaryRole.WALL, FieldType.U): BCType.FIXED_VALUE,
        (BoundaryRole.SYMMETRY, FieldType.U): BCType.ZERO_GRADIENT,
    }

    def __init__(self, config=None):
        self.config = config

    def patches_to_bc_specs(
        self,
        patches: List[Dict[str, Any]],
        template_defaults: Dict[str, Any],
        user_overrides: Dict[str, Any],
    ) -> List[BoundaryConditionSpec]:
        """
        Convert patch_map entries to boundary condition specifications

        Args:
            patches: List of patch entries from Step 4
            template_defaults: Default BC values from template
            user_overrides: User-provided overrides

        Returns:
            List of BoundaryConditionSpec
        """
        bc_specs = []

        for patch in patches:
            # Determine role
            patch_type_str = patch.get("patch_type", "unknown")
            patch_type = PatchType(patch_type_str) if patch_type_str in PatchType.__members__ else PatchType.UNKNOWN
            role = self.PATCH_TYPE_TO_ROLE.get(patch_type, BoundaryRole.WALL)

            # Get required fields for this role
            field_types = self.ROLE_TO_FIELDS.get(role, [FieldType.U])

            for field_type in field_types:
                # Get BC type
                bc_type = self.DEFAULT_BC_TYPES.get((role, field_type), BCType.FIXED_VALUE)

                # Get value (priority: user override > template default > default)
                value = self._get_bc_value(
                    patch["patch_name"],
                    role,
                    field_type,
                    template_defaults,
                    user_overrides,
                )

                # Create spec
                bc_spec = BoundaryConditionSpec(
                    patch_name=patch["patch_name"],
                    role=role,
                    field_name=field_type,
                    bc_type=bc_type,
                    value=value,
                    source_candidate_type=patch.get("candidate_type"),
                    confidence=patch.get("confidence", 0.8),
                    notes=f"Generated from patch: {patch['patch_name']}",
                )

                # Check for unresolved items
                unresolved = self._check_unresolved_items(patch, role, field_type, user_overrides)
                if unresolved:
                    bc_spec.unresolved_items = unresolved

                bc_specs.append(bc_spec)

        return bc_specs

    def _get_bc_value(
        self,
        patch_name: str,
        role: BoundaryRole,
        field_type: FieldType,
        template_defaults: Dict[str, Any],
        user_overrides: Dict[str, Any],
    ) -> float:
        """Get boundary condition value"""
        # Check user overrides
        override_key = f"{patch_name}_{field_type.value}"
        if override_key in user_overrides:
            return user_overrides[override_key]

        # Check template defaults
        role_defaults = template_defaults.get(role.value, {})
        field_defaults = role_defaults.get(field_type.value, {})

        if "value" in field_defaults:
            return field_defaults["value"]

        # Use default value
        return self.DEFAULT_FIELD_VALUES.get((role, field_type), 0.0)

    def _check_unresolved_items(
        self,
        patch: Dict[str, Any],
        role: BoundaryRole,
        field_type: FieldType,
        user_overrides: Dict[str, Any],
    ) -> List[str]:
        """Check for unresolved boundary items"""
        unresolved = []

        # Check if value is explicitly provided
        override_key = f"{patch['patch_name']}_{field_type.value}"
        if override_key not in user_overrides:
            # Check if template has a default
            template_defaults = user_overrides.get("template_defaults", {}).get(role.value, {})
            field_defaults = template_defaults.get(field_type.value, {})
            if "value" not in field_defaults:
                unresolved.append(f"{field_type.value} value for {patch['patch_name']}")

        return unresolved
