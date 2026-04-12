"""Runtime physics validation after numerical validation passes."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType, CaseStatus, EventType
from core.domain.models import Artifact, Case
from core.orchestrator.state_machine import CaseStateMachine
from core.persistence import get_governance
from core.persistence.helpers import EventRecorder
from core.storage.artifact_store import ArtifactStore, get_artifact_store

from .config import PhysicsValidationConfig
from .schemas import (
    BoundaryConsistencyMetrics,
    ForceCoefficientMetrics,
    MassBalanceMetrics,
    NonPhysicalMarkerMetrics,
    PhysicsCheckResult,
    PhysicsValidationReport,
    PhysicsValidationStatus,
    PhysicsValidationSummary,
    PhysicsValidationThresholds,
    ResidualsForPhysics,
)


class PhysicsValidationService:
    """
    Validate solver output physical plausibility after numerics validation.

    This service consumes post-solver data (forces, residuals, runtime signals)
    and judges whether the results are physically credible, not just numerically
    converged.

    Checks performed:
    - Mass continuity / mass balance
    - Force coefficient sanity ranges
    - Non-physical output markers (negative density, supersonic, NaN)
    - Turbulence field plausibility
    - Boundary condition consistency signals
    """

    def __init__(
        self,
        config: Optional[PhysicsValidationConfig] = None,
        artifact_store: Optional[ArtifactStore] = None,
    ) -> None:
        self.config = config or PhysicsValidationConfig()
        self._artifact_store = artifact_store

    @property
    def artifact_store(self) -> ArtifactStore:
        """Get or create the canonical artifact store for runner-side physics QA."""
        if self._artifact_store is None:
            self._artifact_store = get_artifact_store()
        return self._artifact_store

    def run_governed(
        self,
        *,
        case_id: int,
        case_status: Union[str, CaseStatus],
        session_id: str,
        db: Optional[Session] = None,
        governance: Any | None = None,
        runtime_status: Optional[Dict[str, Any]] = None,
        residual_summary: Optional[Dict[str, Any]] = None,
        forces_summary: Optional[Dict[str, Any]] = None,
    ) -> PhysicsValidationReport:
        """Run physics validation with canonical persistence, audit events, and state progression."""

        gov = governance or (get_governance(db, "physics_validation") if db else None)
        if gov is not None:
            gov.emit_started(
                case_id=case_id,
                message=f"Starting physics validation for case {case_id}",
                metadata={
                    "session_id": session_id,
                    "runtime_status_provided": runtime_status is not None,
                    "residual_summary_provided": residual_summary is not None,
                    "forces_summary_provided": forces_summary is not None,
                },
            )

        try:
            report = self.run(
                case_id=case_id,
                case_status=case_status,
                session_id=session_id,
                runtime_status=runtime_status,
                residual_summary=residual_summary,
                forces_summary=forces_summary,
            )
            report_path = self.artifact_store.get_physics_validation_report_path(case_id)
            report = report.model_copy(
                update={
                    "metadata": {
                        **report.metadata,
                        "artifact_paths": {
                            **report.metadata.get("artifact_paths", {}),
                            "physics_validation_report": str(report_path),
                        },
                    }
                }
            )
            self.artifact_store.save_physics_validation_report(case_id, report)

            if db is not None:
                self._upsert_artifact_record(
                    case_id=case_id,
                    file_path=report_path,
                    db=db,
                    metadata={
                        "can_proceed": report.can_proceed,
                        "blocking_failures": report.blocking_failures,
                        "total_checks": report.summary.total_checks,
                        "session_id": report.session_id,
                    },
                )
                self._record_outcome(
                    case_id=case_id,
                    db=db,
                    report=report,
                    report_path=report_path,
                )

            return report
        except Exception as exc:
            if gov is not None:
                gov.emit_failed(
                    case_id=case_id,
                    message=f"Physics validation execution failed: {exc}",
                    error=exc,
                    metadata={"session_id": session_id},
                )
            raise

    def run(
        self,
        *,
        case_id: int,
        case_status: Union[str, CaseStatus],
        session_id: str,
        runtime_status: Optional[Dict[str, Any]] = None,
        residual_summary: Optional[Dict[str, Any]] = None,
        forces_summary: Optional[Dict[str, Any]] = None,
    ) -> PhysicsValidationReport:
        """
        Run physics validation checks.

        Args:
            case_id: Case identifier
            case_status: Current case status string (expected: "numerically_valid")
            session_id: Session identifier for this run
            runtime_status: Runtime status dict from RuntimeMonitor
            residual_summary: Residual summary dict from RuntimeMonitor
            forces_summary: Optional forces/forceCoeffs summary dict from postprocessor

        Returns:
            PhysicsValidationReport with validation verdict and check details
        """
        normalized_status = self._normalize_status(case_status)
        checks: List[PhysicsCheckResult] = []

        # Parse metric containers
        mass_balance = self._dict_to_mass_balance(runtime_status or {})
        force_coeffs = self._dict_to_force_coefficients(forces_summary or {})
        non_physical = self._dict_to_non_physical_markers(runtime_status or {})
        boundary = self._dict_to_boundary_consistency(runtime_status or {})
        residuals = self._dict_to_residuals(residual_summary or {})

        # ---- Run physics checks ----

        # 1. Mass balance / continuity
        checks.append(self._check_mass_balance(mass_balance))

        # 2. Force coefficient ranges
        checks.append(self._check_force_coefficients(force_coeffs))

        # 3. Non-physical output markers
        checks.extend(self._check_non_physical_markers(non_physical))

        # 4. Turbulence field sanity
        checks.extend(self._check_turbulence_sanity(non_physical))

        # 5. Velocity magnitude sanity
        checks.append(self._check_velocity_sanity(non_physical, runtime_status or {}))

        # 6. Boundary condition consistency
        checks.append(self._check_boundary_consistency(boundary))

        # 7. Residual quality (final residuals should be small)
        checks.extend(self._check_residual_quality(residuals))

        # Compute summary
        blocking_failures = sum(
            1 for c in checks
            if c.status == PhysicsValidationStatus.FAILED and c.severity == "blocking"
        )
        summary = PhysicsValidationSummary(
            total_checks=len(checks),
            passed=sum(1 for c in checks if c.status == PhysicsValidationStatus.PASSED),
            warnings=sum(1 for c in checks if c.status == PhysicsValidationStatus.WARNING),
            failed=sum(1 for c in checks if c.status == PhysicsValidationStatus.FAILED),
        )

        can_proceed = blocking_failures == 0

        return PhysicsValidationReport(
            case_id=case_id,
            case_status=normalized_status,
            session_id=session_id,
            can_proceed=can_proceed,
            blocking_failures=blocking_failures,
            summary=summary,
            checks=checks,
            mass_balance=mass_balance if mass_balance is not None else None,
            force_coefficients=force_coeffs if force_coeffs is not None else None,
            boundary_consistency=boundary if boundary is not None else None,
            non_physical_markers=non_physical if non_physical is not None else None,
            residuals=residuals if residuals is not None else None,
            thresholds=self.config.thresholds,
        )

    @staticmethod
    def _upsert_artifact_record(
        *,
        case_id: int,
        file_path: Path,
        db: Session,
        metadata: dict[str, Any],
    ) -> Artifact:
        relative_path = f"case_{case_id}/physics_validation/physics_validation_report.json"
        artifact = (
            db.query(Artifact)
            .filter(
                Artifact.case_id == case_id,
                Artifact.artifact_type == ArtifactType.PHYSICS_VALIDATION_REPORT.value,
                Artifact.relative_path == relative_path,
            )
            .first()
        )
        if artifact is None:
            artifact = Artifact(
                case_id=case_id,
                artifact_type=ArtifactType.PHYSICS_VALIDATION_REPORT.value,
                status=ArtifactStatus.COMPLETED.value,
                relative_path=relative_path,
            )

        artifact.status = ArtifactStatus.COMPLETED.value
        artifact.file_path = str(file_path)
        artifact.metadata_path = str(file_path)
        artifact.metadata_json = metadata
        artifact.size_bytes = file_path.stat().st_size if file_path.exists() else None
        db.add(artifact)
        db.flush()
        return artifact

    def _record_outcome(
        self,
        *,
        case_id: int,
        db: Session,
        report: PhysicsValidationReport,
        report_path: Path,
    ) -> None:
        case = db.query(Case).filter(Case.id == case_id).first()
        event_type = (
            EventType.PHYSICS_VALIDATION_COMPLETED
            if report.can_proceed
            else EventType.PHYSICS_VALIDATION_FAILED
        )
        target_status = (
            CaseStatus.PHYSICALLY_VALID
            if report.can_proceed
            else CaseStatus.NEEDS_REVIEW
        )
        message = (
            "Physics validation passed, results are physically credible"
            if report.can_proceed
            else (
                f"Physics validation failed with {report.blocking_failures} "
                "blocking failures — needs review"
            )
        )
        metadata = {
            "can_proceed": report.can_proceed,
            "blocking_failures": report.blocking_failures,
            "report_path": str(report_path),
            "session_id": report.session_id,
        }

        if isinstance(case, Case):
            current_status = case.get_status()
            if current_status == target_status:
                EventRecorder(db).record_event(
                    case_id=case_id,
                    event_type=event_type,
                    message=message,
                    metadata=metadata,
                )
                db.commit()
                return

            if current_status.can_transition_to(target_status):
                CaseStateMachine(db).transition(
                    case=case,
                    new_status=target_status,
                    message=message,
                    event_type=event_type,
                    metadata=metadata,
                )
                return

            EventRecorder(db).record_event(
                case_id=case_id,
                event_type=event_type,
                message=message,
                from_status=current_status,
                to_status=target_status,
                metadata={**metadata, "state_transition_skipped": True},
            )
            db.commit()
            return

        if case is not None:
            case.status = target_status.value

        EventRecorder(db).record_event(
            case_id=case_id,
            event_type=event_type,
            message=message,
            metadata={**metadata, "transition_mode": "direct_assignment_fallback"},
        )
        db.commit()

    # ------------------------------------------------------------------
    # Dict -> model converters
    # ------------------------------------------------------------------

    def _normalize_status(self, case_status: Union[str, CaseStatus]) -> str:
        if isinstance(case_status, CaseStatus):
            return case_status.value
        return str(case_status)

    def _dict_to_mass_balance(self, data: Dict[str, Any]) -> Optional[MassBalanceMetrics]:
        if not data:
            return None
        return MassBalanceMetrics(
            net_mass_flow_inlet=data.get("net_mass_flow_inlet"),
            net_mass_flow_outlet=data.get("net_mass_flow_outlet"),
            mass_imbalance_ratio=data.get("mass_imbalance_ratio"),
            continuity_residual=data.get("continuity_residual"),
            cumulative_mass_error=data.get("cumulative_mass_error"),
            continuity_converged=data.get("continuity_converged", False),
        )

    def _dict_to_force_coefficients(self, data: Dict[str, Any]) -> Optional[ForceCoefficientMetrics]:
        if not data:
            return None
        return ForceCoefficientMetrics(
            Cd=data.get("Cd"),
            Cl=data.get("Cl"),
            Cm=data.get("Cm"),
            Cd_final=data.get("Cd_final"),
            Cl_final=data.get("Cl_final"),
            Cd_avg=data.get("Cd_avg"),
            Cl_avg=data.get("Cl_avg"),
            max_Cd=data.get("max_Cd"),
            max_Cl=data.get("max_Cl"),
            min_Cl=data.get("min_Cl"),
            drag_force=data.get("drag_force"),
            lift_force=data.get("lift_force"),
            moment=data.get("moment"),
            reference_area=data.get("reference_area"),
            reference_length=data.get("reference_length"),
            fluid_density=data.get("fluid_density"),
            inlet_velocity=data.get("inlet_velocity"),
        )

    def _dict_to_non_physical_markers(
        self, data: Dict[str, Any]
    ) -> Optional[NonPhysicalMarkerMetrics]:
        if not data:
            return None
        return NonPhysicalMarkerMetrics(
            negative_density_cells=data.get("negative_density_cells", 0),
            negative_pressure_cells=data.get("negative_pressure_cells", 0),
            supersonic_velocity_cells=data.get("supersonic_velocity_cells", 0),
            extreme_temperature_cells=data.get("extreme_temperature_cells", 0),
            NaN_fields=data.get("NaN_fields", []),
            k_below_min=data.get("k_below_min", 0),
            epsilon_above_max=data.get("epsilon_above_max", 0),
            omega_above_max=data.get("omega_above_max", 0),
            velocity_magnitude_max=data.get("velocity_magnitude_max"),
            velocity_magnitude_avg=data.get("velocity_magnitude_avg"),
            max_residual_continuity=data.get("max_residual_continuity"),
            max_residual_momentum=data.get("max_residual_momentum"),
        )

    def _dict_to_boundary_consistency(
        self, data: Dict[str, Any]
    ) -> Optional[BoundaryConsistencyMetrics]:
        if not data:
            return None
        return BoundaryConsistencyMetrics(
            inlet_violations=data.get("inlet_violations", []),
            outlet_violations=data.get("outlet_violations", []),
            wall_violations=data.get("wall_violations", []),
            symmetry_violations=data.get("symmetry_violations", []),
            all_bc_consistent=data.get("all_bc_consistent", True),
            bc_summary=data.get("bc_summary", {}),
        )

    def _dict_to_residuals(self, data: Dict[str, Any]) -> Optional[ResidualsForPhysics]:
        if not data:
            return None
        field_records = data.get("field_records", [])
        final = {}
        for f in field_records:
            name = f.get("field_name", "")
            final[name] = f.get("final_residual")
        return ResidualsForPhysics(
            p_final=final.get("p"),
            U_final=final.get("U"),
            k_final=final.get("k"),
            epsilon_final=final.get("epsilon"),
            omega_final=final.get("omega"),
            phi_final=final.get("phi"),
        )

    # ------------------------------------------------------------------
    # Individual check methods
    # ------------------------------------------------------------------

    def _check_mass_balance(
        self, metrics: Optional[MassBalanceMetrics]
    ) -> PhysicsCheckResult:
        """Check mass continuity / conservation."""
        if metrics is None:
            return PhysicsCheckResult(
                check_id="PHYSICS-MASS-BALANCE",
                title="Mass continuity",
                status=PhysicsValidationStatus.WARNING,
                message="No mass balance data available.",
                details={},
                severity="advisory",
            )

        t = self.config.thresholds
        imbalance = metrics.mass_imbalance_ratio

        if imbalance is None:
            return PhysicsCheckResult(
                check_id="PHYSICS-MASS-BALANCE",
                title="Mass continuity",
                status=PhysicsValidationStatus.WARNING,
                message="Mass imbalance ratio not computed.",
                details={},
                severity="advisory",
            )

        if abs(imbalance) <= t.warn_mass_imbalance_ratio:
            return PhysicsCheckResult(
                check_id="PHYSICS-MASS-BALANCE",
                title="Mass continuity",
                status=PhysicsValidationStatus.PASSED,
                message=f"Mass imbalance {imbalance:.4f} within acceptable range.",
                details={"mass_imbalance_ratio": imbalance},
            )
        elif abs(imbalance) <= t.max_mass_imbalance_ratio:
            return PhysicsCheckResult(
                check_id="PHYSICS-MASS-BALANCE",
                title="Mass continuity",
                status=PhysicsValidationStatus.WARNING,
                message=f"Mass imbalance {imbalance:.4f} is elevated but within tolerance.",
                details={"mass_imbalance_ratio": imbalance},
            )
        else:
            return PhysicsCheckResult(
                check_id="PHYSICS-MASS-BALANCE",
                title="Mass continuity",
                status=PhysicsValidationStatus.FAILED,
                message=f"Mass imbalance {imbalance:.4f} exceeds threshold ({t.max_mass_imbalance_ratio:.4f}).",
                details={"mass_imbalance_ratio": imbalance},
            )

    def _check_force_coefficients(
        self, metrics: Optional[ForceCoefficientMetrics]
    ) -> PhysicsCheckResult:
        """Check force coefficient sanity ranges."""
        if metrics is None:
            return PhysicsCheckResult(
                check_id="PHYSICS-FORCE-COEFFICIENTS",
                title="Force coefficient sanity",
                status=PhysicsValidationStatus.WARNING,
                message="No force coefficient data available.",
                details={},
                severity="advisory",
            )

        t = self.config.thresholds
        violations = []

        Cd = metrics.Cd_final or metrics.Cd_avg
        Cl = metrics.Cl_final or metrics.Cl_avg

        if Cd is not None:
            if Cd < t.min_Cd or Cd > t.max_Cd:
                violations.append(f"Cd={Cd:.4f} outside [{t.min_Cd}, {t.max_Cd}]")
            elif Cd < 0:
                violations.append(f"Cd={Cd:.4f} is negative (physically impossible)")
        else:
            return PhysicsCheckResult(
                check_id="PHYSICS-FORCE-COEFFICIENTS",
                title="Force coefficient sanity",
                status=PhysicsValidationStatus.WARNING,
                message="No Cd value found in forces summary.",
                details={},
                severity="advisory",
            )

        if Cl is not None:
            if Cl < t.min_Cl or Cl > t.max_Cl:
                violations.append(f"Cl={Cl:.4f} outside [{t.min_Cl}, {t.max_Cl}]")

        if violations:
            if self.config.allow_coefficient_warnings:
                return PhysicsCheckResult(
                    check_id="PHYSICS-FORCE-COEFFICIENTS",
                    title="Force coefficient sanity",
                    status=PhysicsValidationStatus.WARNING,
                    message="; ".join(violations),
                    details={"Cd": Cd, "Cl": Cl, "violations": violations},
                )
            else:
                return PhysicsCheckResult(
                    check_id="PHYSICS-FORCE-COEFFICIENTS",
                    title="Force coefficient sanity",
                    status=PhysicsValidationStatus.FAILED,
                    message="; ".join(violations),
                    details={"Cd": Cd, "Cl": Cl, "violations": violations},
                )

        # Check convergence: Cd/Cl should not drift too much from average
        if metrics.Cd_avg is not None and metrics.Cd_final is not None:
            rate = abs(metrics.Cd_final - metrics.Cd_avg) / max(abs(metrics.Cd_avg), 1e-9)
            if rate > t.warn_Cd_change_rate:
                return PhysicsCheckResult(
                    check_id="PHYSICS-FORCE-COEFFICIENTS",
                    title="Force coefficient sanity",
                    status=PhysicsValidationStatus.WARNING,
                    message=f"Cd drift {rate:.1%} from average indicates unresolved oscillations.",
                    details={
                        "Cd_avg": metrics.Cd_avg,
                        "Cd_final": metrics.Cd_final,
                        "drift_rate": rate,
                    },
                )

        return PhysicsCheckResult(
            check_id="PHYSICS-FORCE-COEFFICIENTS",
            title="Force coefficient sanity",
            status=PhysicsValidationStatus.PASSED,
            message=f"Force coefficients in expected range: Cd={Cd:.4f}, Cl={Cl:.4f}",
            details={"Cd": Cd, "Cl": Cl},
        )

    def _check_non_physical_markers(
        self, metrics: Optional[NonPhysicalMarkerMetrics]
    ) -> List[PhysicsCheckResult]:
        """Check for non-physical solver output markers."""
        checks: List[PhysicsCheckResult] = []
        if metrics is None:
            return checks

        t = self.config.thresholds

        # Negative density
        if metrics.negative_density_cells > t.max_negative_density_cells:
            checks.append(
                PhysicsCheckResult(
                    check_id="PHYSICS-NEGATIVE-DENSITY",
                    title="Density field validity",
                    status=PhysicsValidationStatus.FAILED,
                    message=f"{metrics.negative_density_cells} cells with negative density.",
                    details={"count": metrics.negative_density_cells},
                )
            )

        # Negative pressure
        if metrics.negative_pressure_cells > t.max_negative_pressure_cells:
            checks.append(
                PhysicsCheckResult(
                    check_id="PHYSICS-NEGATIVE-PRESSURE",
                    title="Pressure field validity",
                    status=PhysicsValidationStatus.FAILED,
                    message=f"{metrics.negative_pressure_cells} cells with negative pressure.",
                    details={"count": metrics.negative_pressure_cells},
                )
            )

        # Supersonic cells (shouldn't happen in incompressible)
        if metrics.supersonic_velocity_cells > t.max_supersonic_cells:
            checks.append(
                PhysicsCheckResult(
                    check_id="PHYSICS-SUPERSONIC-CELLS",
                    title="Compressibility check",
                    status=PhysicsValidationStatus.FAILED,
                    message=f"{metrics.supersonic_velocity_cells} cells exceed local speed of sound.",
                    details={"count": metrics.supersonic_velocity_cells},
                )
            )

        # NaN fields
        for field_name in metrics.NaN_fields:
            checks.append(
                PhysicsCheckResult(
                    check_id=f"PHYSICS-NAN-{field_name.upper()}",
                    title=f"NaN detected in {field_name}",
                    status=PhysicsValidationStatus.FAILED,
                    message=f"Field {field_name} contains NaN values.",
                    details={"field": field_name},
                )
            )

        if not checks:
            checks.append(
                PhysicsCheckResult(
                    check_id="PHYSICS-NON-PHYSICAL-MARKERS",
                    title="Non-physical output markers",
                    status=PhysicsValidationStatus.PASSED,
                    message="No non-physical output markers detected.",
                    details={},
                )
            )

        return checks

    def _check_turbulence_sanity(
        self, metrics: Optional[NonPhysicalMarkerMetrics]
    ) -> List[PhysicsCheckResult]:
        """Check turbulence field physical plausibility."""
        checks: List[PhysicsCheckResult] = []
        if metrics is None:
            return checks

        t = self.config.thresholds

        if metrics.k_below_min > 0:
            checks.append(
                PhysicsCheckResult(
                    check_id="PHYSICS-TKE-FLOOR",
                    title="Turbulent kinetic energy floor",
                    status=PhysicsValidationStatus.WARNING,
                    message=f"{metrics.k_below_min} cells have k below physical floor.",
                    details={"cells": metrics.k_below_min},
                )
            )

        if metrics.epsilon_above_max > 0:
            checks.append(
                PhysicsCheckResult(
                    check_id="PHYSICS-EPSILON-CEILING",
                    title="Turbulent dissipation rate ceiling",
                    status=PhysicsValidationStatus.WARNING,
                    message=f"{metrics.epsilon_above_max} cells have epsilon above physical ceiling.",
                    details={"cells": metrics.epsilon_above_max},
                )
            )

        return checks

    def _check_velocity_sanity(
        self,
        metrics: Optional[NonPhysicalMarkerMetrics],
        runtime_status: Dict[str, Any],
    ) -> PhysicsCheckResult:
        """Check velocity magnitude plausibility."""
        t = self.config.thresholds

        v_max = None
        if metrics is not None:
            v_max = metrics.velocity_magnitude_max

        # Also check runtime status for velocity warnings
        if v_max is None:
            v_max = runtime_status.get("velocity_magnitude_max")

        if v_max is None:
            return PhysicsCheckResult(
                check_id="PHYSICS-VELOCITY-MAGNITUDE",
                title="Velocity magnitude sanity",
                status=PhysicsValidationStatus.WARNING,
                message="No velocity magnitude data available.",
                details={},
                severity="advisory",
            )

        if v_max > t.warn_velocity_magnitude:
            return PhysicsCheckResult(
                check_id="PHYSICS-VELOCITY-MAGNITUDE",
                title="Velocity magnitude sanity",
                status=PhysicsValidationStatus.FAILED,
                message=f"Max velocity {v_max:.1f} m/s exceeds physically plausible threshold.",
                details={"velocity_magnitude_max": v_max},
            )

        if v_max > t.max_velocity_mach * 343:  # approximate speed of sound
            return PhysicsCheckResult(
                check_id="PHYSICS-VELOCITY-MAGNITUDE",
                title="Velocity magnitude sanity",
                status=PhysicsValidationStatus.WARNING,
                message=f"Max velocity {v_max:.1f} m/s suggests compressibility effects.",
                details={"velocity_magnitude_max": v_max},
            )

        return PhysicsCheckResult(
            check_id="PHYSICS-VELOCITY-MAGNITUDE",
            title="Velocity magnitude sanity",
            status=PhysicsValidationStatus.PASSED,
            message=f"Velocity magnitude {v_max:.1f} m/s within plausible range.",
            details={"velocity_magnitude_max": v_max},
        )

    def _check_boundary_consistency(
        self, metrics: Optional[BoundaryConsistencyMetrics]
    ) -> PhysicsCheckResult:
        """Check boundary condition consistency signals."""
        if metrics is None:
            return PhysicsCheckResult(
                check_id="PHYSICS-BOUNDARY-CONSISTENCY",
                title="Boundary condition consistency",
                status=PhysicsValidationStatus.WARNING,
                message="No boundary condition data available.",
                details={},
                severity="advisory",
            )

        if metrics.all_bc_consistent and not any(
            [
                metrics.inlet_violations,
                metrics.outlet_violations,
                metrics.wall_violations,
                metrics.symmetry_violations,
            ]
        ):
            return PhysicsCheckResult(
                check_id="PHYSICS-BOUNDARY-CONSISTENCY",
                title="Boundary condition consistency",
                status=PhysicsValidationStatus.PASSED,
                message="Boundary conditions are consistent.",
                details={},
            )

        violations = (
            metrics.inlet_violations
            + metrics.outlet_violations
            + metrics.wall_violations
            + metrics.symmetry_violations
        )

        return PhysicsCheckResult(
            check_id="PHYSICS-BOUNDARY-CONSISTENCY",
            title="Boundary condition consistency",
            status=PhysicsValidationStatus.WARNING,
            message=f"{len(violations)} boundary condition inconsistency (ies) detected.",
            details={
                "inlet_violations": metrics.inlet_violations,
                "outlet_violations": metrics.outlet_violations,
                "wall_violations": metrics.wall_violations,
                "symmetry_violations": metrics.symmetry_violations,
            },
            severity="advisory",
        )

    def _check_residual_quality(
        self, residuals: Optional[ResidualsForPhysics]
    ) -> List[PhysicsCheckResult]:
        """Check final residual quality for physics-relevant fields."""
        checks: List[PhysicsCheckResult] = []
        if residuals is None:
            return checks

        t = self.config.thresholds

        # Continuity residual check
        cont = residuals.p_final  # p is a proxy for continuity in SIMPLE
        if cont is not None:
            if cont <= t.max_continuity_residual:
                checks.append(
                    PhysicsCheckResult(
                        check_id="PHYSICS-CONTINUITY-RESIDUAL",
                        title="Continuity residual quality",
                        status=PhysicsValidationStatus.PASSED,
                        message=f"Continuity residual {cont:.3e} is low.",
                        details={"continuity_residual": cont},
                    )
                )
            else:
                checks.append(
                    PhysicsCheckResult(
                        check_id="PHYSICS-CONTINUITY-RESIDUAL",
                        title="Continuity residual quality",
                        status=PhysicsValidationStatus.WARNING,
                        message=f"Continuity residual {cont:.3e} is elevated.",
                        details={"continuity_residual": cont},
                    )
                )

        return checks
