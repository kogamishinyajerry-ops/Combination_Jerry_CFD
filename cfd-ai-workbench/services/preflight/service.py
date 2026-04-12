"""Runtime preflight validation before solver execution."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Optional, Type, Union

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactStatus, ArtifactType, CaseStatus, EventType
from core.domain.models import Artifact, Case
from core.orchestrator.state_machine import CaseStateMachine
from core.persistence import get_governance
from core.persistence.helpers import EventRecorder
from core.storage.artifact_store import ArtifactStore, get_artifact_store
from services.geometry_intake.schemas import GeometryIntakeReport

from .config import PreflightConfig
from .schemas import (
    ArtifactPresence,
    CaseManifestArtifact,
    CheckStatus,
    PhysicsPlanArtifact,
    PreflightCheck,
    PreflightReport,
    PreflightSummary,
)


class PreflightService:
    """Validate a generated case before expensive solver execution begins."""

    ALLOWED_CASE_STATUSES = {
        CaseStatus.CASE_GENERATED.value,
        CaseStatus.GENERATED_WITH_WARNINGS.value,
        CaseStatus.READY_TO_RUN.value,
        CaseStatus.PREFLIGHT_PASSED.value,
    }

    def __init__(
        self,
        config: Optional[PreflightConfig] = None,
        artifact_store: Optional[ArtifactStore] = None,
    ) -> None:
        self.config = config or PreflightConfig()
        self._artifact_store = artifact_store

    @property
    def artifact_store(self) -> ArtifactStore:
        """Get or create the canonical artifact store for runner-side reports."""
        if self._artifact_store is None:
            self._artifact_store = get_artifact_store()
        return self._artifact_store

    def run_governed(
        self,
        *,
        case_id: int,
        case_status: Union[str, CaseStatus],
        case_directory: Union[str, Path],
        db: Optional[Session] = None,
        governance: Any | None = None,
        physics_plan_path: Optional[Union[str, Path]] = None,
        case_manifest_path: Optional[Union[str, Path]] = None,
        extra_required_files: Optional[Iterable[str]] = None,
    ) -> PreflightReport:
        """Run preflight with canonical persistence, audit events, and state progression."""

        gov = governance or (get_governance(db, "preflight") if db else None)
        if gov is not None:
            gov.emit_started(
                case_id=case_id,
                message=f"Starting preflight validation for case {case_id}",
                metadata={
                    "case_directory": str(case_directory),
                    "physics_plan_path": str(physics_plan_path) if physics_plan_path else None,
                    "case_manifest_path": str(case_manifest_path) if case_manifest_path else None,
                },
            )

        try:
            report = self.run(
                case_id=case_id,
                case_status=case_status,
                case_directory=case_directory,
                physics_plan_path=physics_plan_path,
                case_manifest_path=case_manifest_path,
                extra_required_files=extra_required_files,
            )
            report_path = self.artifact_store.get_preflight_report_path(case_id)
            report = report.model_copy(
                update={
                    "metadata": {
                        **report.metadata,
                        "artifact_paths": {
                            **report.metadata.get("artifact_paths", {}),
                            "preflight_report": str(report_path),
                        },
                    }
                }
            )
            self.artifact_store.save_preflight_report(case_id, report)

            if db is not None:
                self._upsert_artifact_record(
                    case_id=case_id,
                    file_path=report_path,
                    db=db,
                    metadata={
                        "can_proceed": report.can_proceed,
                        "blocking_failures": report.blocking_failures,
                        "total_checks": report.summary.total_checks,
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
                    message=f"Preflight execution failed: {exc}",
                    error=exc,
                    metadata={"case_directory": str(case_directory)},
                )
            raise

    def run(
        self,
        *,
        case_id: int,
        case_status: Union[str, CaseStatus],
        case_directory: Union[str, Path],
        physics_plan_path: Optional[Union[str, Path]] = None,
        case_manifest_path: Optional[Union[str, Path]] = None,
        extra_required_files: Optional[Iterable[str]] = None,
    ) -> PreflightReport:
        """Run the preflight checks and return a structured report."""

        normalized_status = self._normalize_status(case_status)
        case_dir = Path(case_directory)
        checks: list[PreflightCheck] = []
        artifacts: list[ArtifactPresence] = []
        warnings: list[str] = []
        recommendations: list[str] = []

        checks.append(self._check_case_status(normalized_status))
        checks.append(self._check_case_directory(case_dir))

        discovered_artifact_sources: dict[str, str] = {}

        physics_plan, physics_plan_path_resolved, physics_plan_source = self._load_physics_plan(
            case_id=case_id,
            case_directory=case_dir,
            physics_plan_path=physics_plan_path,
            artifacts=artifacts,
        )
        if physics_plan_path_resolved is not None:
            discovered_artifact_sources["physics_plan"] = physics_plan_source

        case_manifest, case_manifest_path_resolved, case_manifest_source = self._load_case_manifest(
            case_id=case_id,
            case_directory=case_dir,
            case_manifest_path=case_manifest_path,
            artifacts=artifacts,
        )
        if case_manifest_path_resolved is not None:
            discovered_artifact_sources["case_manifest"] = case_manifest_source

        geometry_intake_report, geometry_intake_path_resolved, geometry_intake_source = self._load_geometry_intake_report(
            case_id=case_id,
            case_directory=case_dir,
            artifacts=artifacts,
        )
        if geometry_intake_path_resolved is not None:
            discovered_artifact_sources["geometry_intake_report"] = geometry_intake_source

        checks.extend(
            self._build_required_artifact_checks(
                artifacts=artifacts,
                required_artifact_types={"physics_plan", "case_manifest"},
            )
        )

        if physics_plan and case_manifest and physics_plan.solver != case_manifest.solver:
            checks.append(
                PreflightCheck(
                    check_id="PREFLIGHT-SOLVER-MATCH",
                    title="Physics plan matches case manifest",
                    status=CheckStatus.FAILED,
                    message="Physics plan solver does not match the case manifest solver.",
                    details={
                        "physics_plan_solver": physics_plan.solver,
                        "case_manifest_solver": case_manifest.solver,
                    },
                )
            )
        elif physics_plan and case_manifest:
            checks.append(
                PreflightCheck(
                    check_id="PREFLIGHT-SOLVER-MATCH",
                    title="Physics plan matches case manifest",
                    status=CheckStatus.PASSED,
                    message="Physics plan and case manifest reference the same solver.",
                    details={"solver": physics_plan.solver},
                )
            )

        manifest_case_dir = Path(case_manifest.case_directory) if case_manifest else case_dir
        required_files = list(dict.fromkeys(
            list(self.config.required_case_files)
            + (case_manifest.required_files if case_manifest else [])
            + list(extra_required_files or [])
        ))
        checks.extend(self._check_required_files(manifest_case_dir, required_files))

        blocking_failures = sum(1 for check in checks if check.status == CheckStatus.FAILED)
        summary = PreflightSummary(
            total_checks=len(checks),
            passed=sum(1 for check in checks if check.status == CheckStatus.PASSED),
            warnings=sum(1 for check in checks if check.status == CheckStatus.WARNING),
            failed=blocking_failures,
        )

        if not physics_plan:
            warnings.append("Physics plan artifact was not available for validation.")
            recommendations.append("Generate and persist a physics_plan artifact before runtime execution.")
        if not case_manifest:
            warnings.append("Case manifest artifact was not available for validation.")
            recommendations.append("Generate and persist a case_manifest artifact before runtime execution.")

        can_proceed = blocking_failures == 0
        metadata = {
            "summary": summary.model_dump(mode="json"),
            "required_file_count": len(required_files),
            "case_directory": str(case_dir),
            "artifact_sources": discovered_artifact_sources,
            "resolved_artifact_paths": {
                "physics_plan": str(physics_plan_path_resolved) if physics_plan_path_resolved else None,
                "case_manifest": str(case_manifest_path_resolved) if case_manifest_path_resolved else None,
                "geometry_intake_report": str(geometry_intake_path_resolved) if geometry_intake_path_resolved else None,
            },
        }
        if geometry_intake_report is not None:
            metadata["geometry_intake_can_proceed"] = geometry_intake_report.can_proceed

        return PreflightReport(
            case_id=case_id,
            case_status=normalized_status,
            can_proceed=can_proceed,
            blocking_failures=blocking_failures,
            checks=checks,
            artifacts=artifacts,
            warnings=warnings,
            recommendations=recommendations,
            metadata=metadata,
        )

    def save_report(
        self,
        case_id: int,
        report: PreflightReport,
        output_path: Optional[Union[str, Path]] = None,
    ) -> Path:
        """Persist a preflight report to disk."""

        if output_path is None:
            output_path = Path("workspace") / "artifacts" / f"case_{case_id}" / "preflight" / "preflight_report.json"

        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        return path

    @staticmethod
    def _upsert_artifact_record(
        *,
        case_id: int,
        file_path: Path,
        db: Session,
        metadata: dict[str, Any],
    ) -> Artifact:
        relative_path = f"case_{case_id}/preflight/preflight_report.json"
        artifact = (
            db.query(Artifact)
            .filter(
                Artifact.case_id == case_id,
                Artifact.artifact_type == ArtifactType.PREFLIGHT_REPORT.value,
                Artifact.relative_path == relative_path,
            )
            .first()
        )
        if artifact is None:
            artifact = Artifact(
                case_id=case_id,
                artifact_type=ArtifactType.PREFLIGHT_REPORT.value,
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
        report: PreflightReport,
        report_path: Path,
    ) -> None:
        case = db.query(Case).filter(Case.id == case_id).first()
        event_type = EventType.PREFLIGHT_COMPLETED if report.can_proceed else EventType.PREFLIGHT_FAILED
        target_status = CaseStatus.PREFLIGHT_PASSED if report.can_proceed else CaseStatus.NEEDS_REVIEW
        message = (
            "Preflight passed, case ready for solver execution"
            if report.can_proceed
            else f"Preflight failed with {report.blocking_failures} blocking failures — needs review"
        )
        metadata = {
            "can_proceed": report.can_proceed,
            "blocking_failures": report.blocking_failures,
            "report_path": str(report_path),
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

        recorder = EventRecorder(db)
        recorder.record_event(
            case_id=case_id,
            event_type=event_type,
            message=message,
            metadata={**metadata, "transition_mode": "direct_assignment_fallback"},
        )
        db.commit()

    def _normalize_status(self, case_status: Union[str, CaseStatus]) -> str:
        if isinstance(case_status, CaseStatus):
            return case_status.value
        return str(case_status)

    def _check_case_status(self, case_status: str) -> PreflightCheck:
        if case_status in self.ALLOWED_CASE_STATUSES:
            return PreflightCheck(
                check_id="PREFLIGHT-STATE",
                title="Case is in a runnable state",
                status=CheckStatus.PASSED,
                message=f"Case status '{case_status}' is eligible for preflight.",
                details={"allowed_statuses": sorted(self.ALLOWED_CASE_STATUSES)},
            )

        return PreflightCheck(
            check_id="PREFLIGHT-STATE",
            title="Case is in a runnable state",
            status=CheckStatus.FAILED,
            message=f"Case status '{case_status}' is not eligible for preflight.",
            details={"allowed_statuses": sorted(self.ALLOWED_CASE_STATUSES)},
        )

    def _check_case_directory(self, case_dir: Path) -> PreflightCheck:
        if case_dir.exists() and case_dir.is_dir():
            return PreflightCheck(
                check_id="PREFLIGHT-CASE-DIR",
                title="Case directory exists",
                status=CheckStatus.PASSED,
                message="Case directory exists and is readable.",
                details={"case_directory": str(case_dir)},
            )

        return PreflightCheck(
            check_id="PREFLIGHT-CASE-DIR",
            title="Case directory exists",
            status=CheckStatus.FAILED,
            message="Case directory is missing or unreadable.",
            details={"case_directory": str(case_dir)},
        )

    def _check_required_files(self, case_dir: Path, required_files: list[str]) -> list[PreflightCheck]:
        checks: list[PreflightCheck] = []
        for relative_path in required_files:
            target = case_dir / relative_path
            status = CheckStatus.PASSED if target.exists() else CheckStatus.FAILED
            message = "Required case file is present." if target.exists() else "Required case file is missing."
            checks.append(
                PreflightCheck(
                    check_id=f"PREFLIGHT-FILE-{relative_path}",
                    title=f"Required file present: {relative_path}",
                    status=status,
                    message=message,
                    details={"path": str(target)},
                )
            )
        return checks

    def _load_physics_plan(
        self,
        *,
        case_id: int,
        case_directory: Path,
        physics_plan_path: Optional[Union[str, Path]],
        artifacts: list[ArtifactPresence],
    ) -> tuple[Optional[PhysicsPlanArtifact], Optional[Path], str]:
        return self._load_required_artifact_with_discovery(
            artifact_type="physics_plan",
            explicit_artifact_path=physics_plan_path,
            model_class=PhysicsPlanArtifact,
            artifacts=artifacts,
            allow_missing=self.config.allow_missing_physics_plan,
            canonical_candidates=self._physics_plan_candidates(case_id, case_directory),
        )

    def _load_case_manifest(
        self,
        *,
        case_id: int,
        case_directory: Path,
        case_manifest_path: Optional[Union[str, Path]],
        artifacts: list[ArtifactPresence],
    ) -> tuple[Optional[CaseManifestArtifact], Optional[Path], str]:
        return self._load_required_artifact_with_discovery(
            artifact_type="case_manifest",
            explicit_artifact_path=case_manifest_path,
            model_class=CaseManifestArtifact,
            artifacts=artifacts,
            allow_missing=self.config.allow_missing_case_manifest,
            canonical_candidates=self._case_manifest_candidates(case_id, case_directory),
        )

    def _load_geometry_intake_report(
        self,
        *,
        case_id: int,
        case_directory: Path,
        artifacts: list[ArtifactPresence],
    ) -> tuple[Optional[GeometryIntakeReport], Optional[Path], str]:
        return self._load_optional_artifact_with_discovery(
            artifact_type="geometry_intake_report",
            model_class=GeometryIntakeReport,
            artifacts=artifacts,
            canonical_candidates=self._geometry_intake_report_candidates(case_id, case_directory),
        )

    def _load_required_artifact_with_discovery(
        self,
        *,
        artifact_type: str,
        explicit_artifact_path: Optional[Union[str, Path]],
        model_class: Type,
        artifacts: list[ArtifactPresence],
        allow_missing: bool,
        canonical_candidates: list[Path],
    ):
        resolved_path, source = self._resolve_artifact_path(
            explicit_artifact_path=explicit_artifact_path,
            canonical_candidates=canonical_candidates,
        )
        if resolved_path is None:
            primary_candidate = canonical_candidates[0] if canonical_candidates else None
            artifacts.append(
                ArtifactPresence(
                    artifact_type=artifact_type,
                    path=str(primary_candidate) if primary_candidate else None,
                    exists=False,
                    schema_valid=None,
                    status=CheckStatus.WARNING if allow_missing else CheckStatus.FAILED,
                    message=(
                        f"No explicit path provided and no canonical {artifact_type} artifact was found."
                    ),
                )
            )
            return None, primary_candidate, "missing"

        return (
            self._load_artifact(
                artifact_type=artifact_type,
                artifact_path=resolved_path,
                model_class=model_class,
                artifacts=artifacts,
                allow_missing=allow_missing,
            ),
            resolved_path,
            source,
        )

    def _load_optional_artifact_with_discovery(
        self,
        *,
        artifact_type: str,
        model_class: Type,
        artifacts: list[ArtifactPresence],
        canonical_candidates: list[Path],
    ):
        resolved_path, source = self._resolve_artifact_path(
            explicit_artifact_path=None,
            canonical_candidates=canonical_candidates,
        )
        if resolved_path is None:
            return None, None, "missing"
        return (
            self._load_artifact(
                artifact_type=artifact_type,
                artifact_path=resolved_path,
                model_class=model_class,
                artifacts=artifacts,
                allow_missing=True,
            ),
            resolved_path,
            source,
        )

    @staticmethod
    def _resolve_artifact_path(
        *,
        explicit_artifact_path: Optional[Union[str, Path]],
        canonical_candidates: list[Path],
    ) -> tuple[Optional[Path], str]:
        if explicit_artifact_path is not None:
            return Path(explicit_artifact_path), "explicit"
        for candidate in canonical_candidates:
            if candidate.exists():
                return candidate, "canonical"
        return None, "missing"

    def _physics_plan_candidates(self, case_id: int, case_directory: Path) -> list[Path]:
        store = get_artifact_store()
        return [
            case_directory.parent / "physics_plan.json",
            store.get_physics_plan_path(case_id),
        ]

    def _case_manifest_candidates(self, case_id: int, case_directory: Path) -> list[Path]:
        store = get_artifact_store()
        return [
            case_directory.parent / "case_manifest.json",
            store.get_case_manifest_path(case_id),
        ]

    def _geometry_intake_report_candidates(self, case_id: int, case_directory: Path) -> list[Path]:
        store = get_artifact_store()
        return [
            case_directory.parent.parent / "geometry_intake" / "geometry_intake_report.json",
            store.get_geometry_intake_report_path(case_id),
        ]

    def _load_artifact(
        self,
        *,
        artifact_type: str,
        artifact_path: Optional[Union[str, Path]],
        model_class: Type,
        artifacts: list[ArtifactPresence],
        allow_missing: bool,
    ):
        if artifact_path is None:
            artifacts.append(
                ArtifactPresence(
                    artifact_type=artifact_type,
                    exists=False,
                    schema_valid=None,
                    status=CheckStatus.WARNING if allow_missing else CheckStatus.FAILED,
                    message="Artifact path was not provided.",
                )
            )
            return None

        path = Path(artifact_path)
        if not path.exists():
            artifacts.append(
                ArtifactPresence(
                    artifact_type=artifact_type,
                    path=str(path),
                    exists=False,
                    schema_valid=None,
                    status=CheckStatus.WARNING if allow_missing else CheckStatus.FAILED,
                    message="Artifact file does not exist.",
                )
            )
            return None

        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            model = model_class.model_validate(payload)
        except Exception as exc:  # pragma: no cover - defensive skeleton
            artifacts.append(
                ArtifactPresence(
                    artifact_type=artifact_type,
                    path=str(path),
                    exists=True,
                    schema_valid=False,
                    status=CheckStatus.FAILED,
                    message=f"Artifact schema validation failed: {exc}",
                )
            )
            return None

        artifacts.append(
            ArtifactPresence(
                artifact_type=artifact_type,
                path=str(path),
                exists=True,
                schema_valid=True,
                status=CheckStatus.PASSED,
                message="Artifact exists and passed schema validation.",
            )
        )
        return model

    @staticmethod
    def _build_required_artifact_checks(
        *,
        artifacts: list[ArtifactPresence],
        required_artifact_types: set[str],
    ) -> list[PreflightCheck]:
        checks: list[PreflightCheck] = []
        for artifact in artifacts:
            if artifact.artifact_type not in required_artifact_types:
                continue
            checks.append(
                PreflightCheck(
                    check_id=f"PREFLIGHT-ARTIFACT-{artifact.artifact_type.upper()}",
                    title=f"Required artifact present: {artifact.artifact_type}",
                    status=artifact.status,
                    message=artifact.message,
                    details={"path": artifact.path},
                )
            )
        return checks
