"""
Mesh Readiness Assessment
"""

from typing import List, Dict, Any, Optional

from ..schemas import (
    MeshQualityMetrics,
    PatchMap,
    MeshReadiness,
    PatchMapEntry,
    PatchType,
    CandidateType,
)
from .thresholds import QualityThresholdRegistry


def assess_mesh_readiness(
    quality_metrics: MeshQualityMetrics,
    patch_map: PatchMap,
    thresholds: Optional[QualityThresholdRegistry] = None,
) -> MeshReadiness:
    """Assess whether a mesh is ready for Step 5"""
    if thresholds is None:
        thresholds = QualityThresholdRegistry()

    blocking_reasons: List[str] = []
    warnings: List[str] = []

    metrics_dict = {
        'min_quality': quality_metrics.min_quality,
        'element_count': quality_metrics.element_count,
        'node_count': quality_metrics.node_count,
        'invalid_element_count': quality_metrics.invalid_element_count,
        'boundary_group_count': quality_metrics.boundary_group_count,
        'volume_region_count': quality_metrics.volume_region_count,
    }

    blocking = thresholds.get_blocking_thresholds(metrics_dict)
    if blocking:
        blocking_reasons.extend([f"Quality threshold failed: {name}" for name in blocking])

    threshold_warnings = thresholds.get_warnings(metrics_dict)
    warnings.extend(threshold_warnings)

    if not patch_map or len(patch_map.patches) == 0:
        blocking_reasons.append("No patches defined in patch map")

    has_inlet = any(p.patch_type == PatchType.INLET for p in patch_map.patches)
    has_outlet = any(p.patch_type == PatchType.OUTLET for p in patch_map.patches)
    has_wall = any(p.patch_type == PatchType.WALL for p in patch_map.patches)

    if not has_inlet and not has_outlet:
        warnings.append("No inlet or outlet patches identified")

    if not has_wall:
        warnings.append("No wall patches identified")

    mesh_ready = len(blocking_reasons) == 0
    quality_gate_passed = len(blocking_reasons) == 0
    patch_map_complete = len(patch_map.patches) > 0

    if not mesh_ready:
        recommended_next_step = "review_blocking_issues"
    elif quality_metrics.invalid_element_count > 0:
        recommended_next_step = "review_quality_warnings"
    elif len(warnings) > 0:
        recommended_next_step = "review_warnings"
    else:
        recommended_next_step = "proceed_to_step5"

    return MeshReadiness(
        mesh_ready=mesh_ready,
        blocking_reasons=blocking_reasons,
        warnings=warnings,
        recommended_next_step=recommended_next_step,
        quality_gate_passed=quality_gate_passed,
        patch_map_complete=patch_map_complete,
    )


def generate_patch_map_from_candidates(
    case_id: int,
    boundary_candidates: List[Dict[str, Any]],
    region_map: Dict[str, Any],
    gmsh_model: Optional[Any] = None,
) -> PatchMap:
    """
    Generate patch map from Step 3 boundary candidates.

    This is the bridge between Step 3 (domain builder) and Step 5 (foam_case_generator).
    """
    patches: List[PatchMapEntry] = []

    for idx, candidate in enumerate(boundary_candidates):
        candidate_id = candidate.get('id', f'candidate_{idx}')
        candidate_type = candidate.get('type', 'unknown')
        name = candidate.get('name', f'boundary_{idx}')

        patch_type, confidence = _classify_patch_type(candidate)

        entry = PatchMapEntry(
            patch_name=_normalize_patch_name(name, patch_type, idx),
            patch_type=patch_type,
            candidate_type=CandidateType(candidate_type) if candidate_type in CandidateType.__members__ else CandidateType.UNKNOWN,
            source_refs=[candidate_id],
            confidence=confidence,
            notes=f"Generated from boundary candidate: {name}",
            original_candidate_id=candidate_id,
        )

        patches.append(entry)

    patch_map = PatchMap(
        case_id=case_id,
        patches=patches,
        metadata={
            'generation_method': 'boundary_candidate_mapping',
            'source_step': 'step3_domain_builder',
            'gmsh_enhanced': gmsh_model is not None,
        }
    )

    return patch_map


def _classify_patch_type(candidate: Dict[str, Any]) -> tuple[PatchType, float]:
    """
    Classify patch type based on candidate properties.

    v1 uses simple heuristics. Future versions will use ML or user input.
    """
    from ..constants import PatchClassificationRules

    name = candidate.get('name', '').lower()
    candidate_type = candidate.get('type', '').lower()
    surface_area = candidate.get('surface_area', None)
    normal = candidate.get('normal', None)

    if 'inlet' in name:
        return PatchType.INLET, PatchClassificationRules.HIGH_CONFIDENCE
    if 'outlet' in name:
        return PatchType.OUTLET, PatchClassificationRules.HIGH_CONFIDENCE
    if 'wall' in name or 'surface' in name:
        return PatchType.WALL, PatchClassificationRules.HIGH_CONFIDENCE
    if 'symmetry' in name:
        return PatchType.SYMMETRY, PatchClassificationRules.HIGH_CONFIDENCE

    if candidate_type == 'plane':
        if normal:
            if normal[2] > 0.9 or normal[0] > 0.9:
                return PatchType.OUTLET, PatchClassificationRules.MEDIUM_CONFIDENCE
            if normal[2] < -0.9 or normal[0] < -0.9:
                return PatchType.INLET, PatchClassificationRules.MEDIUM_CONFIDENCE
        return PatchType.WALL, PatchClassificationRules.MEDIUM_CONFIDENCE

    if candidate_type == 'cylinder':
        return PatchType.WALL, PatchClassificationRules.MEDIUM_CONFIDENCE

    if candidate_type == 'box':
        return PatchType.WALL, PatchClassificationRules.MEDIUM_CONFIDENCE

    return PatchType.UNKNOWN, PatchClassificationRules.LOW_CONFIDENCE


def _normalize_patch_name(name: str, patch_type: PatchType, index: int) -> str:
    """Normalize patch name for OpenFOAM"""
    from ..constants import PatchClassificationRules

    if name and not name.startswith('boundary_'):
        return name.replace(' ', '_').replace('-', '_')

    if patch_type == PatchType.INLET:
        return f"{PatchClassificationRules.INLET_PREFIX}_{index}"
    if patch_type == PatchType.OUTLET:
        return f"{PatchClassificationRules.OUTLET_PREFIX}_{index}"
    if patch_type == PatchType.WALL:
        return f"{PatchClassificationRules.WALL_PREFIX}_{index}"
    if patch_type == PatchType.SYMMETRY:
        return f"{PatchClassificationRules.SYMMETRY_PREFIX}_{index}"

    return f"patch_{index}"


def enhance_patch_map_with_gmsh(
    patch_map: PatchMap,
    gmsh_model: Any,
) -> PatchMap:
    """Enhance patch map with Gmsh model information"""
    try:
        physical_groups = gmsh_model.getPhysicalGroups(2)

        for group_dim, group_tag in physical_groups:
            name = gmsh_model.getPhysicalName(group_dim, group_tag)

            for patch in patch_map.patches:
                if name in patch.patch_name or patch.patch_name in name:
                    entities = gmsh_model.getEntitiesForPhysicalGroup(group_dim, group_tag)

                    element_count = 0
                    for entity_dim, entity_tag in entities:
                        element_tags = gmsh_model.getElements()[0][0]
                        element_count += len(element_tags) if element_tags else 0

                    patch.element_count = element_count
                    break

    except Exception as e:
        patch_map.metadata['gmsh_enhancement_error'] = str(e)

    return patch_map
