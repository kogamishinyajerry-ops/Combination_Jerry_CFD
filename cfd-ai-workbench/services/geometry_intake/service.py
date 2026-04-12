"""Service skeleton for explicit geometry intelligence intake."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional, Type, Union

from pydantic import ValidationError

from core.domain.enums import CaseStatus

from .config import GeometryIntakeConfig
from .schemas import (
    BCStrategyArtifact,
    BoundaryRole,
    ConsumedArtifactRecord,
    GeometryContractArtifact,
    GeometryIntakeCheck,
    GeometryIntakeReport,
    GeometryIntakeSummary,
    GeometrySemanticTag,
    GeometrySemanticsArtifact,
    InitialFieldPriorsArtifact,
    IntakeCheckStatus,
    MeshStrategyArtifact,
    RepairActionType,
    RepairPlanArtifact,
)


class GeometryIntakeService:
    """Consume a geometry intelligence bundle and validate its contract."""

    REQUIRED_MODELS: Dict[str, Type[GeometryContractArtifact]] = {
        "geometry_semantics": GeometrySemanticsArtifact,
        "repair_plan": RepairPlanArtifact,
        "mesh_strategy": MeshStrategyArtifact,
        "bc_strategy": BCStrategyArtifact,
        "initial_field_priors": InitialFieldPriorsArtifact,
    }

    def __init__(self, config: Optional[GeometryIntakeConfig] = None) -> None:
        self.config = config or GeometryIntakeConfig()

    def run(
        self,
        *,
        case_id: int,
        project_id: int,
        geometry_id: str,
        case_status: Union[str, CaseStatus],
        bundle_path: Union[str, Path],
    ) -> GeometryIntakeReport:
        """Read, validate, and summarize a geometry intelligence artifact bundle."""

        normalized_status = self._normalize_status(case_status)
        bundle_dir = Path(bundle_path)
        consumed_artifacts: list[ConsumedArtifactRecord] = []
        validation_checks: list[GeometryIntakeCheck] = []
        loaded_artifacts: dict[str, GeometryContractArtifact] = {}

        validation_checks.append(self._check_case_status(normalized_status))
        validation_checks.append(self._check_bundle_directory(bundle_dir))

        for artifact_type, filename in self.config.required_artifacts.items():
            model_class = self.REQUIRED_MODELS[artifact_type]
            artifact, consumed, check = self._load_required_artifact(
                bundle_dir=bundle_dir,
                artifact_type=artifact_type,
                filename=filename,
                model_class=model_class,
            )
            consumed_artifacts.append(consumed)
            validation_checks.append(check)
            if artifact is not None:
                loaded_artifacts[artifact_type] = artifact

        if len(loaded_artifacts) == len(self.config.required_artifacts):
            validation_checks.extend(self._check_schema_versions(loaded_artifacts))
            validation_checks.extend(
                self._check_id_consistency(
                    expected_case_id=case_id,
                    expected_project_id=project_id,
                    expected_geometry_id=geometry_id,
                    artifacts=loaded_artifacts,
                )
            )
            validation_checks.extend(
                self._check_semantics_vs_bc(
                    semantics=loaded_artifacts["geometry_semantics"],
                    bc_strategy=loaded_artifacts["bc_strategy"],
                )
            )
            validation_checks.extend(
                self._check_semantics_vs_mesh(
                    semantics=loaded_artifacts["geometry_semantics"],
                    repair_plan=loaded_artifacts["repair_plan"],
                    mesh_strategy=loaded_artifacts["mesh_strategy"],
                )
            )

        blocking_failures = sum(
            1
            for check in validation_checks
            if check.status == IntakeCheckStatus.FAILED and check.severity == "blocking"
        )
        summary = GeometryIntakeSummary(
            total_checks=len(validation_checks),
            passed=sum(1 for check in validation_checks if check.status == IntakeCheckStatus.PASSED),
            warnings=sum(1 for check in validation_checks if check.status == IntakeCheckStatus.WARNING),
            failed=sum(1 for check in validation_checks if check.status == IntakeCheckStatus.FAILED),
        )
        warnings = self._collect_warnings(validation_checks, loaded_artifacts)
        can_proceed = blocking_failures == 0

        return GeometryIntakeReport(
            case_id=case_id,
            project_id=project_id,
            geometry_id=geometry_id,
            case_status=normalized_status,
            bundle_path=str(bundle_dir),
            consumed_artifacts=consumed_artifacts,
            validation_checks=validation_checks,
            summary=summary,
            blocking_failures=blocking_failures,
            warnings=warnings,
            can_proceed=can_proceed,
            recommended_next_stage=(
                self.config.success_next_stage if can_proceed else self.config.failure_next_stage
            ),
            source_artifacts={
                item.artifact_type: item.expected_path
                for item in consumed_artifacts
                if item.exists
            },
            metadata={
                "expected_artifact_count": len(self.config.required_artifacts),
                "loaded_artifact_count": len(loaded_artifacts),
                "allowed_case_statuses": list(self.config.allowed_case_statuses),
            },
        )

    def _normalize_status(self, case_status: Union[str, CaseStatus]) -> str:
        if isinstance(case_status, CaseStatus):
            return case_status.value
        return str(case_status)

    def _check_case_status(self, case_status: str) -> GeometryIntakeCheck:
        if case_status in self.config.allowed_case_statuses:
            return GeometryIntakeCheck(
                check_id="GEOM-STATE",
                title="Case status is eligible for geometry intake",
                status=IntakeCheckStatus.PASSED,
                message=f"Case status '{case_status}' is eligible for intake.",
                details={"allowed_statuses": list(self.config.allowed_case_statuses)},
            )

        return GeometryIntakeCheck(
            check_id="GEOM-STATE",
            title="Case status is eligible for geometry intake",
            status=IntakeCheckStatus.FAILED,
            message=f"Case status '{case_status}' is not eligible for intake.",
            details={"allowed_statuses": list(self.config.allowed_case_statuses)},
        )

    def _check_bundle_directory(self, bundle_dir: Path) -> GeometryIntakeCheck:
        if bundle_dir.exists() and bundle_dir.is_dir():
            return GeometryIntakeCheck(
                check_id="GEOM-BUNDLE-DIR",
                title="Geometry bundle directory exists",
                status=IntakeCheckStatus.PASSED,
                message="Geometry intake bundle directory exists and is readable.",
                details={"bundle_path": str(bundle_dir)},
            )

        return GeometryIntakeCheck(
            check_id="GEOM-BUNDLE-DIR",
            title="Geometry bundle directory exists",
            status=IntakeCheckStatus.FAILED,
            message="Geometry intake bundle directory is missing or unreadable.",
            details={"bundle_path": str(bundle_dir)},
        )

    def _load_required_artifact(
        self,
        *,
        bundle_dir: Path,
        artifact_type: str,
        filename: str,
        model_class: Type[GeometryContractArtifact],
    ) -> tuple[Optional[GeometryContractArtifact], ConsumedArtifactRecord, GeometryIntakeCheck]:
        expected_path = bundle_dir / filename
        if not expected_path.exists():
            consumed = ConsumedArtifactRecord(
                artifact_type=artifact_type,
                expected_path=str(expected_path),
                exists=False,
                schema_valid=None,
                status=IntakeCheckStatus.FAILED,
                message="Required artifact file is missing.",
            )
            return None, consumed, self._artifact_check(consumed)

        try:
            raw_payload = json.loads(expected_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            consumed = ConsumedArtifactRecord(
                artifact_type=artifact_type,
                expected_path=str(expected_path),
                exists=True,
                schema_valid=False,
                status=IntakeCheckStatus.FAILED,
                message=f"Artifact JSON is invalid: {exc}",
            )
            return None, consumed, self._artifact_check(consumed)

        try:
            artifact = model_class.model_validate(raw_payload)
        except ValidationError as exc:
            consumed = ConsumedArtifactRecord(
                artifact_type=artifact_type,
                expected_path=str(expected_path),
                exists=True,
                schema_valid=False,
                schema_version=raw_payload.get("schema_version"),
                status=IntakeCheckStatus.FAILED,
                message=f"Artifact schema validation failed: {exc.errors()[0]['msg']}",
            )
            return None, consumed, self._artifact_check(consumed)

        consumed = ConsumedArtifactRecord(
            artifact_type=artifact_type,
            expected_path=str(expected_path),
            exists=True,
            schema_valid=True,
            schema_version=artifact.schema_version,
            status=IntakeCheckStatus.PASSED,
            message="Artifact loaded successfully.",
        )
        return artifact, consumed, self._artifact_check(consumed)

    def _artifact_check(self, consumed: ConsumedArtifactRecord) -> GeometryIntakeCheck:
        return GeometryIntakeCheck(
            check_id=f"GEOM-ARTIFACT-{consumed.artifact_type.upper()}",
            title=f"Required artifact present: {consumed.artifact_type}",
            status=consumed.status,
            message=consumed.message,
            details={"path": consumed.expected_path, "schema_version": consumed.schema_version},
        )

    def _check_schema_versions(
        self,
        artifacts: Dict[str, GeometryContractArtifact],
    ) -> list[GeometryIntakeCheck]:
        checks: list[GeometryIntakeCheck] = []
        supported = set(self.config.supported_schema_versions)
        for artifact_type, artifact in artifacts.items():
            if artifact.schema_version in supported:
                checks.append(
                    GeometryIntakeCheck(
                        check_id=f"GEOM-SCHEMA-VERSION-{artifact_type.upper()}",
                        title=f"Schema version supported: {artifact_type}",
                        status=IntakeCheckStatus.PASSED,
                        message=f"Schema version '{artifact.schema_version}' is supported.",
                        details={"supported_versions": sorted(supported)},
                    )
                )
            else:
                checks.append(
                    GeometryIntakeCheck(
                        check_id=f"GEOM-SCHEMA-VERSION-{artifact_type.upper()}",
                        title=f"Schema version supported: {artifact_type}",
                        status=IntakeCheckStatus.FAILED,
                        message=f"Schema version '{artifact.schema_version}' is not supported.",
                        details={"supported_versions": sorted(supported)},
                    )
                )
        return checks

    def _check_id_consistency(
        self,
        *,
        expected_case_id: int,
        expected_project_id: int,
        expected_geometry_id: str,
        artifacts: Dict[str, GeometryContractArtifact],
    ) -> list[GeometryIntakeCheck]:
        checks: list[GeometryIntakeCheck] = []
        checks.append(
            self._check_one_id(
                check_id="GEOM-ID-CASE",
                title="Bundle case_id consistency",
                expected=expected_case_id,
                field_name="case_id",
                artifacts=artifacts,
            )
        )
        checks.append(
            self._check_one_id(
                check_id="GEOM-ID-PROJECT",
                title="Bundle project_id consistency",
                expected=expected_project_id,
                field_name="project_id",
                artifacts=artifacts,
            )
        )
        checks.append(
            self._check_one_id(
                check_id="GEOM-ID-GEOMETRY",
                title="Bundle geometry_id consistency",
                expected=expected_geometry_id,
                field_name="geometry_id",
                artifacts=artifacts,
            )
        )
        return checks

    def _check_one_id(
        self,
        *,
        check_id: str,
        title: str,
        expected: Union[int, str],
        field_name: str,
        artifacts: Dict[str, GeometryContractArtifact],
    ) -> GeometryIntakeCheck:
        mismatches = {
            artifact_type: getattr(artifact, field_name)
            for artifact_type, artifact in artifacts.items()
            if getattr(artifact, field_name) != expected
        }
        if not mismatches:
            return GeometryIntakeCheck(
                check_id=check_id,
                title=title,
                status=IntakeCheckStatus.PASSED,
                message=f"All artifacts match expected {field_name}='{expected}'.",
                details={"expected": expected},
            )

        return GeometryIntakeCheck(
            check_id=check_id,
            title=title,
            status=IntakeCheckStatus.FAILED,
            message=f"One or more artifacts do not match expected {field_name}='{expected}'.",
            details={"expected": expected, "mismatches": mismatches},
        )

    def _check_semantics_vs_bc(
        self,
        *,
        semantics: GeometrySemanticsArtifact,
        bc_strategy: BCStrategyArtifact,
    ) -> list[GeometryIntakeCheck]:
        checks: list[GeometryIntakeCheck] = []
        all_component_ids = {component.component_id for component in semantics.components}

        checks.append(
            self._check_explicit_bc_coverage(
                semantics=semantics,
                bc_strategy=bc_strategy,
                semantic_tag=GeometrySemanticTag.INLET,
                boundary_role=BoundaryRole.INLET,
                check_id="GEOM-BC-INLET-COVERAGE",
            )
        )
        checks.append(
            self._check_explicit_bc_coverage(
                semantics=semantics,
                bc_strategy=bc_strategy,
                semantic_tag=GeometrySemanticTag.OUTLET,
                boundary_role=BoundaryRole.OUTLET,
                check_id="GEOM-BC-OUTLET-COVERAGE",
            )
        )

        if self.config.require_wall_bc_for_relevant_geometry:
            has_relevant_geometry = any(component.cfd_relevant for component in semantics.components)
            has_wall_mapping = any(
                mapping.boundary_role == BoundaryRole.WALL
                for mapping in bc_strategy.boundary_conditions
            )
            checks.append(
                GeometryIntakeCheck(
                    check_id="GEOM-BC-WALL-PRESENCE",
                    title="Relevant geometry has wall BC coverage",
                    status=(
                        IntakeCheckStatus.PASSED
                        if (not has_relevant_geometry or has_wall_mapping)
                        else IntakeCheckStatus.FAILED
                    ),
                    message=(
                        "Wall BC coverage is present for CFD-relevant geometry."
                        if (not has_relevant_geometry or has_wall_mapping)
                        else "CFD-relevant geometry exists but bc_strategy defines no wall boundary."
                    ),
                    details={"require_wall_bc": self.config.require_wall_bc_for_relevant_geometry},
                )
            )

        unknown_targets = sorted(
            {
                target_id
                for mapping in bc_strategy.boundary_conditions
                for target_id in mapping.target_component_ids
                if target_id not in all_component_ids
            }
        )
        checks.append(
            GeometryIntakeCheck(
                check_id="GEOM-BC-TARGET-REFERENCES",
                title="BC strategy targets known semantic components",
                status=IntakeCheckStatus.PASSED if not unknown_targets else IntakeCheckStatus.WARNING,
                message=(
                    "All bc_strategy target_component_ids resolve to semantic components."
                    if not unknown_targets
                    else "bc_strategy references component IDs not present in geometry_semantics."
                ),
                details={"unknown_target_component_ids": unknown_targets},
                severity="advisory",
            )
        )
        return checks

    def _check_explicit_bc_coverage(
        self,
        *,
        semantics: GeometrySemanticsArtifact,
        bc_strategy: BCStrategyArtifact,
        semantic_tag: GeometrySemanticTag,
        boundary_role: BoundaryRole,
        check_id: str,
    ) -> GeometryIntakeCheck:
        component_ids = {
            component.component_id
            for component in semantics.components
            if component.cfd_relevant and semantic_tag in component.tags
        }
        if not component_ids:
            return GeometryIntakeCheck(
                check_id=check_id,
                title=f"{semantic_tag.value.title()} semantics have BC coverage",
                status=IntakeCheckStatus.PASSED,
                message=f"No '{semantic_tag.value}' semantic components require BC validation.",
                details={},
            )

        covered = any(
            mapping.boundary_role == boundary_role
            and (
                semantic_tag in mapping.semantic_tags
                or bool(component_ids.intersection(mapping.target_component_ids))
            )
            for mapping in bc_strategy.boundary_conditions
        )
        if covered:
            return GeometryIntakeCheck(
                check_id=check_id,
                title=f"{semantic_tag.value.title()} semantics have BC coverage",
                status=IntakeCheckStatus.PASSED,
                message=f"{semantic_tag.value.title()} semantics are explicitly covered in bc_strategy.",
                details={"component_ids": sorted(component_ids)},
            )

        return GeometryIntakeCheck(
            check_id=check_id,
            title=f"{semantic_tag.value.title()} semantics have BC coverage",
            status=IntakeCheckStatus.FAILED,
            message=f"Semantic '{semantic_tag.value}' components exist but bc_strategy does not map them explicitly.",
            details={"component_ids": sorted(component_ids)},
        )

    def _check_semantics_vs_mesh(
        self,
        *,
        semantics: GeometrySemanticsArtifact,
        repair_plan: RepairPlanArtifact,
        mesh_strategy: MeshStrategyArtifact,
    ) -> list[GeometryIntakeCheck]:
        checks: list[GeometryIntakeCheck] = []
        rotating_component_ids = {
            component.component_id
            for component in semantics.components
            if component.cfd_relevant
            and ({GeometrySemanticTag.BLADE, GeometrySemanticTag.DUCT} & set(component.tags))
        }
        if self.config.require_rotating_mesh_targets and rotating_component_ids:
            has_rotating_target = any(
                (
                    {GeometrySemanticTag.BLADE, GeometrySemanticTag.DUCT}
                    & set(target.semantic_tags)
                )
                or bool(rotating_component_ids.intersection(target.target_component_ids))
                for target in mesh_strategy.refinement_targets
            )
            checks.append(
                GeometryIntakeCheck(
                    check_id="GEOM-MESH-ROTATING-TARGETS",
                    title="Rotating semantics have explicit mesh targets",
                    status=(
                        IntakeCheckStatus.PASSED
                        if has_rotating_target
                        else IntakeCheckStatus.WARNING
                    ),
                    message=(
                        "Rotating geometry is explicitly targeted by mesh_strategy."
                        if has_rotating_target
                        else "Rotating geometry exists but mesh_strategy has no explicit rotating refinement target."
                    ),
                    details={"rotating_component_ids": sorted(rotating_component_ids)},
                    severity="advisory",
                )
            )

        preserve_clearance_actions = [
            action
            for action in repair_plan.actions
            if action.action_type == RepairActionType.PRESERVE_CLEARANCE
        ]
        if preserve_clearance_actions:
            honors_repair_constraints = mesh_strategy.honor_repair_constraints
            checks.append(
                GeometryIntakeCheck(
                    check_id="GEOM-MESH-REPAIR-CONSTRAINTS",
                    title="Mesh strategy honors repair constraints",
                    status=(
                        IntakeCheckStatus.PASSED
                        if honors_repair_constraints
                        else IntakeCheckStatus.WARNING
                    ),
                    message=(
                        "mesh_strategy honors repair constraints from repair_plan."
                        if honors_repair_constraints
                        else "repair_plan preserves clearances but mesh_strategy does not declare honor_repair_constraints."
                    ),
                    details={"preserve_clearance_actions": len(preserve_clearance_actions)},
                    severity="advisory",
                )
            )

        return checks

    def _collect_warnings(
        self,
        validation_checks: list[GeometryIntakeCheck],
        loaded_artifacts: dict[str, GeometryContractArtifact],
    ) -> list[str]:
        warnings = [check.message for check in validation_checks if check.status == IntakeCheckStatus.WARNING]

        semantics = loaded_artifacts.get("geometry_semantics")
        if isinstance(semantics, GeometrySemanticsArtifact):
            warnings.extend(semantics.warnings)

        repair_plan = loaded_artifacts.get("repair_plan")
        if isinstance(repair_plan, RepairPlanArtifact):
            warnings.extend(repair_plan.risk_notes)
            warnings.extend(repair_plan.open_questions)

        deduped: list[str] = []
        for message in warnings:
            if message and message not in deduped:
                deduped.append(message)
        return deduped
