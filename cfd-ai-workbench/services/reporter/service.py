"""Reporter Service - Report generation and assembly"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, TYPE_CHECKING

from sqlalchemy.orm import Session

from core.domain.enums import ArtifactType
from core.persistence import get_governance

from .config import ReporterConfig, DEFAULT_CONFIG
from .schemas import (
    ReportMode,
    ReportSectionStatus,
    ReportSection,
    CaseInfo,
    StepSummary,
    ReportManifest,
    ReportAssembly,
    ReportGenerationRequest,
    ReportGenerationResponse,
)

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


class ReporterService:
    """
    Service for generating CFD analysis reports.

    Responsibilities:
    - Assemble information from all workflow steps
    - Generate markdown reports
    - Generate HTML reports
    - Generate executive summaries
    - Create report manifest
    """

    def __init__(
        self,
        config: Optional[ReporterConfig] = None,
        db_session: Optional["Session"] = None,
    ):
        self.config = config or DEFAULT_CONFIG
        self._db_session = db_session
        self._artifact_store = None

    def _get_artifact_store(self):
        """Get or create the artifact store"""
        if self._artifact_store is None:
            from core.storage.artifact_store import get_artifact_store
            self._artifact_store = get_artifact_store()
        return self._artifact_store

    def _get_db_session(self) -> Optional["Session"]:
        """Get database session if available"""
        return self._db_session

    def generate_report(
        self,
        case_id: int,
        db: Session,
        request: Optional[ReportGenerationRequest] = None,
    ) -> ReportGenerationResponse:
        """
        Generate reports for a case.

        Args:
            case_id: Case identifier
            db: Database session for governance
            request: Report generation configuration

        Returns:
            ReportGenerationResponse with paths to generated reports
        """
        # Initialize governance
        gov = get_governance(db, "reporter")

        request = request or ReportGenerationRequest(case_id=case_id)
        logger.info(f"Starting report generation for case {case_id}")

        # Emit start event
        gov.emit_started(
            case_id=case_id,
            message=f"Starting report generation",
            metadata={"report_mode": request.report_mode.value if request.report_mode else "technical"},
        )

        response = ReportGenerationResponse(
            case_id=case_id,
            success=False,
        )

        try:
            # 1. Assemble information from all steps
            assembly = self._assemble_report_data(case_id, request)

            # 2. Generate markdown report
            if request.report_mode in [ReportMode.TECHNICAL, ReportMode.BOTH]:
                md_path = self._generate_markdown_report(case_id, assembly)
                if md_path:
                    response.markdown_path = str(md_path)

            # 3. Generate HTML report
            if request.report_mode in [ReportMode.TECHNICAL, ReportMode.BOTH]:
                html_path = self._generate_html_report(case_id, assembly)
                if html_path:
                    response.html_path = str(html_path)

            # 4. Generate executive summary
            if request.include_executive_summary:
                exec_path = self._generate_executive_summary(case_id, assembly)
                if exec_path:
                    response.executive_summary_path = str(exec_path)

            # 5. Create manifest
            manifest = self._create_manifest(case_id, assembly, response)
            response.manifest = manifest

            # 6. Save manifest
            self._save_manifest(case_id, manifest)

            # 7. Create artifact records
            self._create_artifact_records(case_id, response)

            # 8. Emit completion event via governance
            artifacts = []
            if response.markdown_path:
                artifacts.append({
                    "artifact_type": ArtifactType.CASE_REPORT_MD,
                    "content": {"path": response.markdown_path},
                    "relative_path": f"artifacts/reports/case_{case_id}_report.md",
                })
            if response.html_path:
                artifacts.append({
                    "artifact_type": ArtifactType.CASE_REPORT_HTML,
                    "content": {"path": response.html_path},
                    "relative_path": f"artifacts/reports/case_{case_id}_report.html",
                })
            if response.executive_summary_path:
                artifacts.append({
                    "artifact_type": ArtifactType.EXECUTIVE_SUMMARY,
                    "content": {"path": response.executive_summary_path},
                    "relative_path": f"artifacts/reports/case_{case_id}_exec_summary.md",
                })

            gov.emit_completed(
                case_id=case_id,
                message=f"Report generation completed: {len(artifacts)} artifacts generated",
                artifacts=artifacts,
                metadata={
                    "report_mode": request.report_mode.value if request.report_mode else "technical",
                    "included_sections": [k for k, v in assembly.step_summaries.items() if v and v.status == "completed"],
                    "sanity_pass": assembly.sanity_pass,
                    "risk_level": assembly.risk_level,
                },
            )

            response.success = True
            logger.info(f"Report generation completed for case {case_id}")

        except Exception as e:
            logger.error(f"Report generation failed: {e}")
            response.errors.append(str(e))

            # Emit failure event
            gov.emit_failed(
                case_id=case_id,
                message=f"Report generation failed: {str(e)}",
                error=e,
            )

        return response

    def _assemble_report_data(
        self,
        case_id: int,
        request: ReportGenerationRequest,
    ) -> ReportAssembly:
        """Assemble data from all workflow steps"""
        assembly = ReportAssembly(
            case_id=case_id,
            session_id=request.session_id or "latest",
        )

        # 1. Load case info from database
        assembly.case_info = self._load_case_info(case_id)

        # 2. Load step summaries
        assembly.step_summaries[2] = self._load_step2_summary(case_id)  # CAD quality
        assembly.step_summaries[3] = self._load_step3_summary(case_id)  # Healing/Domain
        assembly.step_summaries[4] = self._load_step4_summary(case_id)  # Mesh
        assembly.step_summaries[5] = self._load_step5_summary(case_id)  # Case generation
        assembly.step_summaries[6] = self._load_step6_summary(case_id, request.session_id)  # Run/Review
        assembly.step_summaries[7] = self._load_step7_summary(case_id, request.session_id)  # Results/Sanity

        # 3. Extract key metrics
        assembly.key_metrics = self._extract_key_metrics(assembly)

        # 4. Extract sanity results
        assembly.sanity_pass = self._get_sanity_pass(case_id, request.session_id)
        assembly.risk_level = self._get_risk_level(case_id, request.session_id)

        return assembly

    def _load_case_info(self, case_id: int) -> Optional[CaseInfo]:
        """Load case information from database"""
        db = self._get_db_session()
        if db is None:
            logger.warning("No database session, cannot load case info")
            return None

        try:
            from core.domain.models import Case

            case = db.query(Case).filter(Case.id == case_id).first()
            if not case:
                return None

            return CaseInfo(
                case_id=case.id,
                case_name=case.name,
                created_at=case.created_at,
                updated_at=case.updated_at,
                status=case.status,
                simulation_type=case.simulation_type,
                solver=case.solver,
            )
        except Exception as e:
            logger.error(f"Failed to load case info: {e}")
            return None

    def _load_step2_summary(self, case_id: int) -> Optional[StepSummary]:
        """Load Step 2 (CAD Quality) summary"""
        store = self._get_artifact_store()
        artifacts_dir = store.base_path / f"case_{case_id}"

        # Try to find quality report
        report_path = artifacts_dir / "cad_quality" / "quality_report.json"
        if not report_path.exists():
            report_path = artifacts_dir / "quality_report.json"

        if not report_path.exists():
            return StepSummary(
                step_name="CAD Quality Check",
                step_number=2,
                status="skipped",
                success=False,
                summary="No CAD quality report found",
            )

        try:
            data = json.loads(report_path.read_text(encoding="utf-8"))

            findings = []
            issues = data.get("issues", [])
            critical_count = sum(1 for i in issues if i.get("severity") == "critical")
            warning_count = sum(1 for i in issues if i.get("severity") == "warning")

            if critical_count > 0:
                findings.append(f"{critical_count} critical issues")
            if warning_count > 0:
                findings.append(f"{warning_count} warnings")

            return StepSummary(
                step_name="CAD Quality Check",
                step_number=2,
                status="completed",
                success=critical_count == 0,
                key_findings=findings,
                warnings=[i.get("message") for i in issues if i.get("severity") == "warning"],
                summary=f"CAD quality check: {', '.join(findings) or 'passed'}",
            )
        except Exception as e:
            logger.error(f"Failed to load Step 2 summary: {e}")
            return StepSummary(
                step_name="CAD Quality Check",
                step_number=2,
                status="error",
                success=False,
                warnings=[str(e)],
            )

    def _load_step3_summary(self, case_id: int) -> Optional[StepSummary]:
        """Load Step 3 (Healing/Domain) summary"""
        store = self._get_artifact_store()
        artifacts_dir = store.base_path / f"case_{case_id}"

        # Try to find healing report
        healing_path = artifacts_dir / "healing" / "healing_report.json"
        domain_path = artifacts_dir / "domain" / "domain_report.json"

        findings = []
        success = True

        # Check healing
        if healing_path.exists():
            try:
                data = json.loads(healing_path.read_text(encoding="utf-8"))
                actions = data.get("actions_applied", [])
                findings.append(f"Healing: {len(actions)} actions applied")
                if not data.get("success", True):
                    success = False
            except Exception as e:
                logger.warning(f"Failed to load healing report: {e}")

        # Check domain
        if domain_path.exists():
            try:
                data = json.loads(domain_path.read_text(encoding="utf-8"))
                boundaries = data.get("boundaries_identified", 0)
                findings.append(f"Domain: {boundaries} boundaries identified")
            except Exception as e:
                logger.warning(f"Failed to load domain report: {e}")

        if not findings:
            return StepSummary(
                step_name="Geometry Healing & Domain Building",
                step_number=3,
                status="skipped",
                success=False,
                summary="No healing/domain reports found",
            )

        return StepSummary(
            step_name="Geometry Healing & Domain Building",
            step_number=3,
            status="completed",
            success=success,
            key_findings=findings,
            summary="Geometry processed successfully" if success else "Geometry processing had issues",
        )

    def _load_step4_summary(self, case_id: int) -> Optional[StepSummary]:
        """Load Step 4 (Mesh Generation) summary"""
        store = self._get_artifact_store()
        artifacts_dir = store.base_path / f"case_{case_id}"

        # Try to find mesh report
        mesh_path = artifacts_dir / "mesh" / "mesh_report.json"
        if not mesh_path.exists():
            mesh_path = artifacts_dir / "mesh_report.json"

        if not mesh_path.exists():
            return StepSummary(
                step_name="Mesh Generation",
                step_number=4,
                status="skipped",
                success=False,
                summary="No mesh report found",
            )

        try:
            data = json.loads(mesh_path.read_text(encoding="utf-8"))

            findings = []
            if data.get("cell_count"):
                findings.append(f"Cells: {data['cell_count']:,}")
            if data.get("mesh_quality_score"):
                findings.append(f"Quality: {data['mesh_quality_score']:.2f}")

            warnings = []
            if data.get("quality_issues"):
                warnings.extend(data["quality_issues"])

            return StepSummary(
                step_name="Mesh Generation",
                step_number=4,
                status="completed",
                success=data.get("success", True),
                key_findings=findings,
                warnings=warnings,
                summary=f"Mesh generated with {findings[0] if findings else 'unknown cell count'}",
            )
        except Exception as e:
            logger.error(f"Failed to load Step 4 summary: {e}")
            return StepSummary(
                step_name="Mesh Generation",
                step_number=4,
                status="error",
                success=False,
                warnings=[str(e)],
            )

    def _load_step5_summary(self, case_id: int) -> Optional[StepSummary]:
        """Load Step 5 (Case Generation) summary"""
        store = self._get_artifact_store()
        artifacts_dir = store.base_path / f"case_{case_id}"

        # Try to find case generation report
        report_path = artifacts_dir / "case_generation" / "case_generation_report.json"
        if not report_path.exists():
            report_path = artifacts_dir / "case_generation_report.json"

        if not report_path.exists():
            return StepSummary(
                step_name="Case Generation",
                step_number=5,
                status="skipped",
                success=False,
                summary="No case generation report found",
            )

        try:
            data = json.loads(report_path.read_text(encoding="utf-8"))

            findings = []
            if data.get("solver_type"):
                findings.append(f"Solver: {data['solver_type']}")
            if data.get("boundary_conditions_count"):
                findings.append(f"BCs: {data['boundary_conditions_count']}")

            warnings = []
            if not data.get("solver_readiness", {}).get("solver_ready", True):
                warnings.append("Solver readiness check failed")

            return StepSummary(
                step_name="Case Generation",
                step_number=5,
                status="completed",
                success=data.get("success", True),
                key_findings=findings,
                warnings=warnings,
                summary=f"OpenFOAM case generated for {findings[0] if findings else 'solver'}",
            )
        except Exception as e:
            logger.error(f"Failed to load Step 5 summary: {e}")
            return StepSummary(
                step_name="Case Generation",
                step_number=5,
                status="error",
                success=False,
                warnings=[str(e)],
            )

    def _load_step6_summary(self, case_id: int, session_id: Optional[str]) -> Optional[StepSummary]:
        """Load Step 6 (Run/Review) summary"""
        store = self._get_artifact_store()

        # Find latest session if not specified
        if not session_id:
            sessions = store.list_run_sessions(case_id)
            if sessions:
                session_id = sessions[-1]

        if not session_id:
            return StepSummary(
                step_name="Run & Review",
                step_number=6,
                status="skipped",
                success=False,
                summary="No run sessions found",
            )

        findings = []
        warnings = []
        success = True

        # Load run session
        try:
            run_dir = store.base_path / f"case_{case_id}" / "runs" / session_id
            session_path = run_dir / "run_session.json"

            if session_path.exists():
                data = json.loads(session_path.read_text(encoding="utf-8"))
                run_sess = data.get("run_session", {})

                status = run_sess.get("status", "unknown")
                success = status == "success"

                if run_sess.get("phase"):
                    findings.append(f"Phase: {run_sess['phase']}")
                if run_sess.get("duration_seconds"):
                    findings.append(f"Duration: {run_sess['duration_seconds']:.1f}s")
                if run_sess.get("exit_code") is not None:
                    findings.append(f"Exit code: {run_sess['exit_code']}")
        except Exception as e:
            logger.warning(f"Failed to load run session: {e}")

        # Load review report if available
        try:
            review_dir = store.base_path / f"case_{case_id}" / "reviews" / session_id
            review_path = review_dir / "review_report.json"

            if review_path.exists():
                data = json.loads(review_path.read_text(encoding="utf-8"))

                if not data.get("retryable"):
                    warnings.append("Run had non-retryable errors")

                if data.get("patches_applied"):
                    findings.append(f"Patches: {len(data['patches_applied'])} applied")
        except Exception as e:
            logger.warning(f"Failed to load review report: {e}")

        return StepSummary(
            step_name="Run & Review",
            step_number=6,
            status="completed",
            success=success,
            key_findings=findings,
            warnings=warnings,
            summary=f"Run {session_id}: {'successful' if success else 'failed'}",
        )

    def _load_step7_summary(self, case_id: int, session_id: Optional[str]) -> Optional[StepSummary]:
        """Load Step 7 (Results/Sanity) summary"""
        store = self._get_artifact_store()

        if not session_id:
            sessions = store.list_run_sessions(case_id)
            if sessions:
                session_id = sessions[-1]

        if not session_id:
            return StepSummary(
                step_name="Results & Sanity",
                step_number=7,
                status="skipped",
                success=False,
                summary="No sessions for results extraction",
            )

        findings = []
        warnings = []
        success = True

        # Load results summary
        try:
            results_dir = store.base_path / f"case_{case_id}" / "results"
            results_path = results_dir / f"{session_id}_results_summary.json"

            if results_path.exists():
                data = json.loads(results_path.read_text(encoding="utf-8"))
                metrics = data.get("key_metrics", {}).get("all_metrics", [])

                available = sum(1 for m in metrics if m.get("availability") == "available")
                findings.append(f"Metrics: {available} extracted")
        except Exception as e:
            logger.warning(f"Failed to load results summary: {e}")

        # Load sanity report
        try:
            sanity_dir = store.base_path / f"case_{case_id}" / "sanity"
            sanity_path = sanity_dir / f"{session_id}_sanity_report.json"

            if sanity_path.exists():
                data = json.loads(sanity_path.read_text(encoding="utf-8"))

                success = data.get("sanity_pass", True)
                risk = data.get("risk_level", "unknown")
                findings.append(f"Sanity: {'pass' if success else 'fail'} (risk: {risk})")

                if not success:
                    warnings.extend(data.get("blocking_reasons", []))
        except Exception as e:
            logger.warning(f"Failed to load sanity report: {e}")

        return StepSummary(
            step_name="Results & Sanity",
            step_number=7,
            status="completed",
            success=success,
            key_findings=findings,
            warnings=warnings,
            summary=f"Results {'validated' if success else 'validation failed'}",
        )

    def _extract_key_metrics(self, assembly: ReportAssembly) -> Dict[str, Any]:
        """Extract key metrics from assembly"""
        metrics = {}

        # From mesh
        if 4 in assembly.step_summaries:
            mesh = assembly.step_summaries[4]
            for finding in mesh.key_findings:
                metrics[f"mesh_{finding.split(':')[0].lower().strip()}"] = finding

        # From run
        if 6 in assembly.step_summaries:
            run = assembly.step_summaries[6]
            for finding in run.key_findings:
                metrics[f"run_{finding.split(':')[0].lower().strip()}"] = finding

        return metrics

    def _get_sanity_pass(self, case_id: int, session_id: Optional[str]) -> Optional[bool]:
        """Get sanity pass status"""
        store = self._get_artifact_store()

        if not session_id:
            sessions = store.list_run_sessions(case_id)
            if sessions:
                session_id = sessions[-1]

        if not session_id:
            return None

        sanity_path = store.base_path / f"case_{case_id}" / "sanity" / f"{session_id}_sanity_report.json"

        if not sanity_path.exists():
            return None

        try:
            data = json.loads(sanity_path.read_text(encoding="utf-8"))
            return data.get("sanity_pass")
        except Exception:
            return None

    def _get_risk_level(self, case_id: int, session_id: Optional[str]) -> Optional[str]:
        """Get risk level"""
        store = self._get_artifact_store()

        if not session_id:
            sessions = store.list_run_sessions(case_id)
            if sessions:
                session_id = sessions[-1]

        if not session_id:
            return None

        sanity_path = store.base_path / f"case_{case_id}" / "sanity" / f"{session_id}_sanity_report.json"

        if not sanity_path.exists():
            return None

        try:
            data = json.loads(sanity_path.read_text(encoding="utf-8"))
            return data.get("risk_level")
        except Exception:
            return None

    def _generate_markdown_report(self, case_id: int, assembly: ReportAssembly) -> Optional[Path]:
        """Generate markdown report"""
        try:
            from .exporters import MarkdownExporter
            exporter = MarkdownExporter(self.config)
            return exporter.export(case_id, assembly)
        except Exception as e:
            logger.error(f"Failed to generate markdown report: {e}")
            return None

    def _generate_html_report(self, case_id: int, assembly: ReportAssembly) -> Optional[Path]:
        """Generate HTML report"""
        try:
            from .exporters import HTMLExporter
            exporter = HTMLExporter(self.config)
            return exporter.export(case_id, assembly)
        except Exception as e:
            logger.error(f"Failed to generate HTML report: {e}")
            return None

    def _generate_executive_summary(self, case_id: int, assembly: ReportAssembly) -> Optional[Path]:
        """Generate executive summary"""
        try:
            from .exporters import ExecutiveSummaryExporter
            exporter = ExecutiveSummaryExporter(self.config)
            return exporter.export(case_id, assembly)
        except Exception as e:
            logger.error(f"Failed to generate executive summary: {e}")
            return None

    def _create_manifest(
        self,
        case_id: int,
        assembly: ReportAssembly,
        response: ReportGenerationResponse,
    ) -> ReportManifest:
        """Create report manifest"""
        manifest = ReportManifest(case_id=case_id)

        manifest.markdown_path = response.markdown_path
        manifest.html_path = response.html_path
        manifest.executive_summary_path = response.executive_summary_path

        # Add included sections
        for step_num, summary in assembly.step_summaries.items():
            if summary and summary.status == "completed":
                manifest.included_sections.append(f"step_{step_num}")
            elif summary:
                manifest.missing_sections.append(f"step_{step_num}")

        # Add artifact paths
        for step_num, summary in assembly.step_summaries.items():
            if summary and summary.artifact_paths:
                manifest.artifact_paths.update(summary.artifact_paths)

        return manifest

    def _save_manifest(self, case_id: int, manifest: ReportManifest) -> Path:
        """Save manifest to disk"""
        store = self._get_artifact_store()
        reports_dir = store.base_path / f"case_{case_id}" / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)

        file_path = reports_dir / "report_manifest.json"
        file_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

        return file_path

    def _create_artifact_records(self, case_id: int, response: ReportGenerationResponse) -> None:
        """Create artifact database records"""
        db = self._get_db_session()
        if db is None:
            logger.debug("No db session, skipping artifact records")
            return

        try:
            from core.domain.models import Artifact
            from core.domain.enums import ArtifactStatus

            if response.markdown_path:
                path = Path(response.markdown_path)
                artifact = Artifact(
                    case_id=case_id,
                    artifact_type="case_report_md",
                    status=ArtifactStatus.COMPLETED.value,
                    relative_path=f"artifacts/case_{case_id}/reports/case_report.md",
                    file_path=str(path),
                    size_bytes=path.stat().st_size if path.exists() else None,
                )
                db.add(artifact)

            if response.html_path:
                path = Path(response.html_path)
                artifact = Artifact(
                    case_id=case_id,
                    artifact_type="case_report_html",
                    status=ArtifactStatus.COMPLETED.value,
                    relative_path=f"artifacts/case_{case_id}/reports/case_report.html",
                    file_path=str(path),
                    size_bytes=path.stat().st_size if path.exists() else None,
                )
                db.add(artifact)

            if response.executive_summary_path:
                path = Path(response.executive_summary_path)
                artifact = Artifact(
                    case_id=case_id,
                    artifact_type="executive_summary",
                    status=ArtifactStatus.COMPLETED.value,
                    relative_path=f"artifacts/case_{case_id}/reports/executive_summary.md",
                    file_path=str(path),
                    size_bytes=path.stat().st_size if path.exists() else None,
                )
                db.add(artifact)

            db.commit()
            logger.debug(f"Created report artifact records for case {case_id}")

        except Exception as e:
            logger.warning(f"Failed to create artifact records: {e}")
            if db:
                db.rollback()
