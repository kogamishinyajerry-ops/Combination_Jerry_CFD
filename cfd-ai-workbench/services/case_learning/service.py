"""Case Learning Loop MVP builder and retrieval service."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from .schemas import (
    BenchmarkStatusSummary,
    BoundaryConditionPattern,
    CaseIdentity,
    CaseKnowledgeEligibility,
    CaseLearningConfidence,
    CaseKnowledgeEntry,
    EvidenceArtifactRef,
    MeshStrategySummary,
    NumericsSummary,
    PhysicsValidationResult,
)


class CaseLearningLoopService:
    """Build and retrieve structured case-learning entries from existing artifacts."""

    EXTERNAL_FLOW_FIXTURES = frozenset({"simple_bluff_body", "simple_airfoil_extrusion"})

    def __init__(
        self,
        *,
        repo_root: Path | None = None,
        knowledge_base_root: Path | None = None,
    ) -> None:
        self.repo_root = Path(repo_root or Path(__file__).resolve().parents[2]).resolve()
        self.knowledge_base_root = Path(
            knowledge_base_root or self.repo_root / "docs" / "examples" / "case_learning"
        ).resolve()

    def build_entry_from_artifacts(
        self,
        *,
        case_summary_path: str | Path,
        comparison_artifact_path: str | Path | None = None,
    ) -> CaseKnowledgeEntry:
        """Build one structured knowledge entry from current benchmark or non-benchmark case artifacts."""

        summary_path = Path(case_summary_path).resolve()
        primary_artifact = self._load_json(summary_path)
        primary_artifact_kind = self._classify_primary_artifact(primary_artifact)

        if primary_artifact_kind == "runtime_report":
            report = primary_artifact
            report_path = summary_path
            case_plan_path = self._coerce_path((report.get("planning_artifacts") or {}).get("case_plan"))
            case_plan = self._load_json_if_exists(case_plan_path)
            summary = self._synthesize_summary_from_runtime_report(report, case_plan)
        else:
            summary = primary_artifact
            report_path = self._coerce_path(summary.get("report_path"))
            report = self._load_json_if_exists(report_path)
            case_plan_path = self._coerce_path((report.get("planning_artifacts") or {}).get("case_plan"))
            case_plan = self._load_json_if_exists(case_plan_path)

        fixture_name = str(summary["fixture_name"])
        geometry_family = self._infer_geometry_family(fixture_name)
        flow_domain = self._infer_flow_domain(fixture_name)

        bundle_path = self._coerce_path(summary.get("bundle_path")) or self._coerce_path(report.get("bundle_path"))
        bc_strategy = self._load_bundle_artifact(bundle_path, "bc_strategy.json")
        mesh_strategy = self._load_bundle_artifact(bundle_path, "mesh_strategy.json")

        if comparison_artifact_path is None:
            comparison_artifact_path = (
                summary.get("numeric_comparison_artifacts", {}) or {}
            ).get("comparison_artifact_path")
        comparison_path = self._coerce_path(comparison_artifact_path)
        comparison = self._load_json_if_exists(comparison_path)

        case_identity = self._build_case_identity(summary, report_path, report, bundle_path)
        flow_regime = self._infer_flow_regime(summary, comparison, report, case_plan)
        bc_pattern = self._build_bc_pattern(bc_strategy, report, case_plan)
        mesh_summary = self._build_mesh_summary(mesh_strategy)
        numerics_summary = self._build_numerics_summary(summary, report, case_plan)
        validation_result = self._build_validation_result(summary, comparison, report)
        success_lessons = self._build_success_lessons(summary, comparison, report, mesh_strategy)
        failure_lessons = self._build_failure_lessons(summary, comparison, report)
        applicability_boundary = self._build_applicability_boundary(summary, comparison, report)
        benchmark_status = self._build_benchmark_status(summary, comparison)
        eligibility = self._determine_eligibility(validation_result, applicability_boundary)
        confidence = self._determine_confidence(validation_result, eligibility)
        entry_id = f"{fixture_name}_learning_entry"
        evidence_links = self._build_evidence_links(
            summary_path,
            report_path,
            bundle_path,
            comparison_path,
            case_plan_path=case_plan_path,
        )
        source_artifacts = self._build_source_artifacts(evidence_links)
        retrieval_tags = self._build_retrieval_tags(
            fixture_name=fixture_name,
            geometry_family=geometry_family,
            flow_domain=flow_domain,
            flow_regime=flow_regime,
            benchmark_status=benchmark_status,
            bc_pattern=bc_pattern,
        )
        recommended_consumers = self._build_recommended_consumers(validation_result, benchmark_status)
        open_questions = self._build_open_questions(summary, comparison)

        return CaseKnowledgeEntry(
            entry_id=entry_id,
            eligibility=eligibility,
            confidence_level=confidence,
            case_identity=case_identity,
            geometry_family=geometry_family,
            flow_domain=flow_domain,
            flow_regime=flow_regime,
            bc_pattern=bc_pattern,
            mesh_strategy_summary=mesh_summary,
            numerics_summary=numerics_summary,
            physics_validation_result=validation_result,
            benchmark_status=benchmark_status,
            success_lessons=success_lessons,
            failure_or_limit_lessons=failure_lessons,
            applicability_boundary=applicability_boundary,
            retrieval_tags=retrieval_tags,
            recommended_consumers=recommended_consumers,
            evidence_links=evidence_links,
            source_artifacts=source_artifacts,
            promotion_recommendation=benchmark_status.promotion_recommendation,
            open_questions=open_questions,
            metadata={
                "knowledge_base_root": str(self.knowledge_base_root),
                "mvp_scope": "structured_case_learning_loop",
                "primary_artifact_kind": primary_artifact_kind,
            },
        )

    def save_entry(
        self,
        entry: CaseKnowledgeEntry,
        *,
        output_path: str | Path | None = None,
    ) -> Path:
        """Persist a built knowledge entry."""

        target = Path(output_path or (self.knowledge_base_root / f"{entry.entry_id}.json")).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(entry.model_dump_json(indent=2), encoding="utf-8")
        return target

    def list_entries(self) -> list[CaseKnowledgeEntry]:
        """Load all stored knowledge entries from the MVP knowledge base root."""

        if not self.knowledge_base_root.exists():
            return []
        entries: list[CaseKnowledgeEntry] = []
        for path in sorted(self.knowledge_base_root.glob("*.json")):
            entries.append(CaseKnowledgeEntry.model_validate_json(path.read_text(encoding="utf-8")))
        return entries

    def retrieve_entries(
        self,
        *,
        geometry_family: str | None = None,
        flow_domain: str | None = None,
        flow_regime: str | None = None,
        recommended_consumer: str | None = None,
    ) -> list[CaseKnowledgeEntry]:
        """Return entries matching simple structured filters."""

        results = self.list_entries()
        if geometry_family is not None:
            results = [entry for entry in results if entry.geometry_family == geometry_family]
        if flow_domain is not None:
            results = [entry for entry in results if entry.flow_domain == flow_domain]
        if flow_regime is not None:
            results = [entry for entry in results if entry.flow_regime == flow_regime]
        if recommended_consumer is not None:
            results = [
                entry
                for entry in results
                if recommended_consumer in entry.recommended_consumers
            ]
        return results

    @staticmethod
    def _load_json(path: Path) -> Dict[str, Any]:
        return json.loads(path.read_text(encoding="utf-8"))

    def _load_json_if_exists(self, path: Path | None) -> Dict[str, Any]:
        if path is None or not path.exists():
            return {}
        return self._load_json(path)

    def _load_bundle_artifact(self, bundle_path: Path | None, filename: str) -> Dict[str, Any]:
        if bundle_path is None:
            return {}
        return self._load_json_if_exists(bundle_path / filename)

    @staticmethod
    def _coerce_path(value: Any) -> Path | None:
        if not isinstance(value, str) or not value.strip():
            return None
        return Path(value).expanduser().resolve()

    @staticmethod
    def _classify_primary_artifact(primary_artifact: Dict[str, Any]) -> str:
        if (
            isinstance(primary_artifact.get("planning_artifacts"), dict)
            and isinstance(primary_artifact.get("runtime_artifacts"), dict)
            and isinstance(primary_artifact.get("qa_summary"), dict)
        ):
            return "runtime_report"
        if "current_metrics" in primary_artifact:
            return "validation_metrics"
        return "case_summary"

    @staticmethod
    def _infer_geometry_family(fixture_name: str) -> str:
        if fixture_name.endswith("_benchmark"):
            return fixture_name[: -len("_benchmark")]
        return fixture_name

    def _infer_flow_domain(self, fixture_name: str) -> str:
        if fixture_name in self.EXTERNAL_FLOW_FIXTURES:
            return "external_flow"
        if fixture_name.endswith("_benchmark"):
            base = self._infer_geometry_family(fixture_name)
            if base in self.EXTERNAL_FLOW_FIXTURES:
                return "external_flow"
        return "internal_flow"

    @staticmethod
    def _extract_case_definition(summary: Dict[str, Any]) -> Dict[str, Any]:
        return (
            summary.get("current_case_definition", {})
            or summary.get("case_definition", {})
            or {}
        )

    @classmethod
    def _resolve_case_role(cls, summary: Dict[str, Any], report: Dict[str, Any]) -> str:
        if isinstance(summary.get("case_role"), str) and summary["case_role"].strip():
            return str(summary["case_role"])
        if str(summary.get("validation_mode", "")).strip() == "benchmark_based_validation":
            return "success_case"
        fixture_name = str(summary.get("fixture_name") or report.get("fixture_name") or "")
        if fixture_name.endswith("_benchmark"):
            return "benchmark_case"
        if fixture_name:
            return "success_case"
        return "case_record"

    @staticmethod
    def _synthesize_summary_from_runtime_report(
        report: Dict[str, Any],
        case_plan: Dict[str, Any],
    ) -> Dict[str, Any]:
        case_type = str(case_plan.get("case_type") or "")
        flow_domain = "external_flow" if case_type == "external_flow_steady" else "internal_flow"
        case_definition: Dict[str, Any] = {
            "solver": case_plan.get("solver") or (report.get("solver", {}) or {}).get("solver_name"),
            "turbulence_model": case_plan.get("turbulence_model"),
            "flow_regime": flow_domain,
        }
        return {
            "fixture_name": report.get("fixture_name"),
            "report_path": report.get("report_path"),
            "bundle_path": report.get("bundle_path"),
            "generated_case_path": report.get("generated_case_path"),
            "case_definition": {key: value for key, value in case_definition.items() if value is not None},
        }

    @staticmethod
    def _infer_flow_regime(
        summary: Dict[str, Any],
        comparison: Dict[str, Any],
        report: Dict[str, Any],
        case_plan: Dict[str, Any],
    ) -> str:
        benchmark_meta = (summary.get("benchmark_reference", {}) or {}).get("metadata", {}) or {}
        if benchmark_meta.get("regime"):
            return str(benchmark_meta["regime"])
        case_definition = CaseLearningLoopService._extract_case_definition(summary)
        if case_definition.get("turbulence_model"):
            return str(case_definition["turbulence_model"])
        if case_plan.get("turbulence_model"):
            return str(case_plan["turbulence_model"])
        if case_definition.get("flow_regime") == "internal_flow" and case_definition.get("re_h") is not None:
            return "laminar"
        if report.get("solver", {}).get("solver_name") == "simpleFoam":
            return "runnable_unknown_regime"
        if comparison.get("current_case_summary", {}).get("re_h") is not None:
            return "reynolds_defined_regime"
        return "unknown"

    @classmethod
    def _build_case_identity(
        cls,
        summary: Dict[str, Any],
        report_path: Path | None,
        report: Dict[str, Any],
        bundle_path: Path | None,
    ) -> CaseIdentity:
        return CaseIdentity(
            fixture_name=str(summary.get("fixture_name", report.get("fixture_name", "unknown_case"))),
            case_role=cls._resolve_case_role(summary, report),
            case_id=report.get("case_id"),
            project_id=report.get("project_id"),
            geometry_id=report.get("geometry_id"),
            report_path=str(report_path) if report_path is not None else None,
            bundle_path=str(bundle_path) if bundle_path is not None else None,
            generated_case_path=summary.get("generated_case_path") or report.get("generated_case_path"),
        )

    @staticmethod
    def _build_bc_pattern(
        bc_strategy: Dict[str, Any],
        report: Dict[str, Any],
        case_plan: Dict[str, Any],
    ) -> BoundaryConditionPattern:
        boundary_conditions = [
            *(bc_strategy.get("boundary_conditions", []) or []),
            *(case_plan.get("boundary_conditions", []) or []),
        ]
        roles = sorted(
            {
                str(item.get("boundary_role") or item.get("role"))
                for item in boundary_conditions
                if item.get("boundary_role") or item.get("role")
            }
        )
        condition_types = sorted(
            {
                str(item.get("condition_type") or item.get("source_candidate_type") or item.get("bc_type"))
                for item in boundary_conditions
                if item.get("condition_type") or item.get("source_candidate_type") or item.get("bc_type")
            }
        )
        special_runtime_patches: list[str] = []
        assumptions = list(bc_strategy.get("assumptions", []) or [])
        report_notes = list(report.get("notes", []) or []) + list(report.get("warnings", []) or [])
        boundary_notes = [
            str(item.get("notes"))
            for item in case_plan.get("boundary_conditions", []) or []
            if isinstance(item.get("notes"), str)
        ]
        combined_notes = assumptions + report_notes + boundary_notes
        if "empty" in roles or any("empty" in note.lower() for note in combined_notes):
            special_runtime_patches.append("empty_planar_proxy")
        summary = " | ".join(
            [
                f"roles={', '.join(roles) if roles else 'unknown'}",
                f"conditions={', '.join(condition_types) if condition_types else 'unknown'}",
                (
                    f"special={', '.join(special_runtime_patches)}"
                    if special_runtime_patches
                    else "special=none"
                ),
            ]
        )
        return BoundaryConditionPattern(
            boundary_roles=roles,
            condition_types=condition_types,
            special_runtime_patches=special_runtime_patches,
            summary=summary,
        )

    @staticmethod
    def _build_mesh_summary(mesh_strategy: Dict[str, Any]) -> MeshStrategySummary:
        simple_geometry = (mesh_strategy.get("metadata", {}) or {}).get("simple_geometry", {}) or {}
        block_mesh = simple_geometry.get("block_mesh", {}) or {}
        cell_counts = {
            key: int(value)
            for key, value in block_mesh.items()
            if "cells" in key and isinstance(value, int)
        }
        notes = list((mesh_strategy.get("metadata", {}) or {}).get("fixture_notes", []) or [])
        return MeshStrategySummary(
            global_strategy=mesh_strategy.get("global_strategy"),
            generator=block_mesh.get("generator"),
            structured_proxy=block_mesh.get("generator") == "blockMesh" if block_mesh else True,
            planar_2d_proxy=bool(block_mesh.get("planar_2d_proxy")),
            cell_counts=cell_counts,
            assumptions=list(mesh_strategy.get("assumptions", []) or []),
            notes=notes,
        )

    @staticmethod
    def _build_numerics_summary(
        summary: Dict[str, Any],
        report: Dict[str, Any],
        case_plan: Dict[str, Any],
    ) -> NumericsSummary:
        solver = report.get("solver", {}) or {}
        residual_summary = solver.get("residual_summary", {}) or {}
        current_case_definition = CaseLearningLoopService._extract_case_definition(summary)
        turbulence_model = current_case_definition.get("turbulence_model") or case_plan.get("turbulence_model")
        notes = []
        if turbulence_model:
            notes.append(
                f"Case definition targets {turbulence_model} behavior."
            )
        if residual_summary.get("convergence_hint"):
            notes.append(f"Residuals report convergence_hint={residual_summary['convergence_hint']}.")
        return NumericsSummary(
            solver_name=solver.get("solver_name"),
            turbulence_model=turbulence_model,
            convergence_hint=residual_summary.get("convergence_hint"),
            all_fields_converged=residual_summary.get("all_fields_converged"),
            total_iterations=residual_summary.get("total_iterations"),
            runtime_seconds=solver.get("duration_seconds"),
            notes=notes,
        )

    @staticmethod
    def _build_validation_result(
        summary: Dict[str, Any],
        comparison: Dict[str, Any],
        report: Dict[str, Any],
    ) -> PhysicsValidationResult:
        qa_summary = report.get("qa_summary") or (summary.get("mesh_solver_qa", {}) or {}).get("qa_summary", {}) or {}
        benchmark_reference = summary.get("benchmark_reference", {}) or {}
        comparison_status = (
            comparison.get("comparison_status")
            or summary.get("numeric_comparison_layer_status")
            or summary.get("benchmark_reference_status")
        )
        headline_metrics: Dict[str, Any] = {}
        if summary.get("mesh_solver_qa", {}).get("mass_imbalance_ratio") is not None:
            headline_metrics["mass_imbalance_ratio"] = summary["mesh_solver_qa"]["mass_imbalance_ratio"]
        current_metrics = summary.get("current_metrics", {}) or {}
        mass_balance = current_metrics.get("mass_balance", {}) or {}
        if mass_balance.get("mass_imbalance_ratio") is not None:
            headline_metrics["mass_imbalance_ratio"] = mass_balance.get("mass_imbalance_ratio")
        if current_metrics.get("mesh_cells") is not None:
            headline_metrics["mesh_cells"] = current_metrics.get("mesh_cells")
        if current_metrics.get("residual_total_iterations") is not None:
            headline_metrics["residual_total_iterations"] = current_metrics.get("residual_total_iterations")
        x_r = comparison.get("x_r_over_h_comparison", {}) or {}
        if not x_r and current_metrics.get("reattachment_proxy"):
            x_r = {
                "current": current_metrics.get("reattachment_proxy"),
                "comparison": {},
                "reference": {},
            }
        if x_r:
            headline_metrics["x_r_over_h_current"] = (x_r.get("current", {}) or {}).get("value")
            headline_metrics["x_r_over_h_reference"] = (x_r.get("reference", {}) or {}).get("value")
            headline_metrics["x_r_over_h_relative_delta_percent"] = (
                (x_r.get("comparison", {}) or {}).get("relative_delta_percent")
            )
            if headline_metrics["x_r_over_h_current"] is None:
                headline_metrics["x_r_over_h_current"] = (x_r.get("current", {}) or {}).get("x_r_over_h")
        caveats = []
        current_proxy_note = (x_r.get("current", {}) or {}).get("honesty_note")
        if current_proxy_note:
            caveats.append(str(current_proxy_note))
        comparison_note = (x_r.get("comparison", {}) or {}).get("note")
        if comparison_note:
            caveats.append(str(comparison_note))
        caveats.extend(list((summary.get("alignment", {}) or {}).get("unresolved_parameters", []) or []))
        validation_status = "qa_only"
        if qa_summary.get("physics_can_proceed") and comparison_status:
            validation_status = str(comparison_status)
        elif qa_summary.get("physics_can_proceed"):
            validation_status = "qa_pass_without_external_comparison"
        elif qa_summary:
            validation_status = "runtime_success_but_validation_incomplete"
        return PhysicsValidationResult(
            qa_summary=qa_summary,
            validation_status=validation_status,
            comparison_target=comparison.get("comparison_target") or (summary.get("alignment", {}) or {}).get("reference_id"),
            comparison_status=comparison_status,
            benchmark_reference_id=benchmark_reference.get("benchmark_id"),
            headline_metrics=headline_metrics,
            caveats=caveats,
        )

    @classmethod
    def _build_benchmark_status(
        cls,
        summary: Dict[str, Any],
        comparison: Dict[str, Any],
    ) -> BenchmarkStatusSummary:
        case_role = cls._resolve_case_role(summary, {})
        benchmark_reference = summary.get("benchmark_reference", {}) or {}
        comparison_status = (
            comparison.get("comparison_status")
            or summary.get("numeric_comparison_layer_status")
            or summary.get("benchmark_reference_status")
        )
        validation_mode = summary.get("validation_mode")
        benchmark_reference_status = summary.get("benchmark_reference_status")
        promotion_recommendation = "research_record_only"
        if case_role == "benchmark_case" and comparison_status == "partial_numeric_closure":
            promotion_recommendation = "keep_as_benchmark_case_with_partial_numeric_closure"
        elif case_role == "benchmark_case":
            promotion_recommendation = "benchmark_case"
        elif validation_mode == "benchmark_based_validation":
            promotion_recommendation = "keep_as_success_case_with_benchmark_support"
        elif case_role == "success_case":
            promotion_recommendation = "success_case_reference"
        return BenchmarkStatusSummary(
            case_role=case_role,
            is_benchmark_case=(case_role == "benchmark_case"),
            validation_mode=validation_mode,
            benchmark_reference_id=benchmark_reference.get("benchmark_id"),
            benchmark_reference_status=benchmark_reference_status,
            alignment_status=(summary.get("alignment", {}) or {}).get("alignment_status"),
            comparison_status=comparison_status,
            promotion_recommendation=promotion_recommendation,
        )

    @staticmethod
    def _build_success_lessons(
        summary: Dict[str, Any],
        comparison: Dict[str, Any],
        report: Dict[str, Any],
        mesh_strategy: Dict[str, Any],
    ) -> list[str]:
        lessons: list[str] = []
        qa = report.get("qa_summary", {}) or {}
        if qa.get("preflight_passed") and qa.get("mesh_validation_passed") and qa.get("physics_can_proceed"):
            lessons.append(
                "Canonical bundle intake, case generation, solver execution, and QA completed without blocking failures."
            )
        block_mesh = ((mesh_strategy.get("metadata", {}) or {}).get("simple_geometry", {}) or {}).get("block_mesh", {}) or {}
        if block_mesh.get("planar_2d_proxy"):
            lessons.append(
                "A structured planar 2D proxy can preserve benchmark-oriented validation intent without contaminating the live demo case."
            )
        elif block_mesh:
            lessons.append(
                "A structured blockMesh proxy can be learned as a reusable success pattern even when the case is not a formal benchmark anchor."
            )
        if comparison.get("comparison_status") == "partial_numeric_closure":
            lessons.append(
                "The case is already strong enough to support paper-linked numeric comparison before full literature digitization closure."
            )
        elif summary.get("validation_mode") == "benchmark_based_validation":
            lessons.append(
                "A non-benchmark success case can still provide benchmark-framed credibility support without being promoted to benchmark truth."
            )
        if report.get("solver", {}).get("residual_summary", {}).get("all_fields_converged"):
            lessons.append(
                "Conservative simpleFoam numerics achieved converged residuals on this geometry family."
            )
        return lessons

    @staticmethod
    def _build_failure_lessons(
        summary: Dict[str, Any],
        comparison: Dict[str, Any],
        report: Dict[str, Any],
    ) -> list[str]:
        lessons: list[str] = []
        lessons.extend(list(report.get("warnings", []) or []))
        lessons.extend(list((summary.get("alignment", {}) or {}).get("unresolved_parameters", []) or []))
        if summary.get("benchmark_reference_status"):
            lessons.append(
                f"Reference support remains limited to {summary['benchmark_reference_status']} rather than a full paper-aligned comparison layer."
            )
        x_r = comparison.get("x_r_over_h_comparison", {}) or {}
        comparison_note = (x_r.get("comparison", {}) or {}).get("note")
        if comparison_note:
            lessons.append(str(comparison_note))
        return list(dict.fromkeys(lessons))

    @staticmethod
    def _build_applicability_boundary(
        summary: Dict[str, Any],
        comparison: Dict[str, Any],
        report: Dict[str, Any],
    ) -> list[str]:
        boundaries = []
        alignment = summary.get("alignment", {}) or {}
        boundaries.extend(list(alignment.get("partially_aligned_parameters", []) or []))
        boundaries.extend(list(alignment.get("unresolved_parameters", []) or []))
        boundaries.extend(
            note for note in list(report.get("notes", []) or []) if "proxy" in note.lower()
        )
        if comparison.get("comparison_status") == "partial_numeric_closure":
            boundaries.append(
                "Use this entry as a benchmark-oriented guidance record, not as high-fidelity quantitative sign-off."
            )
        elif summary.get("validation_mode") == "benchmark_based_validation":
            boundaries.append(
                "Use this entry as a successful-case reference with benchmark-framed credibility support, not as a paper-aligned benchmark anchor."
            )
        return list(dict.fromkeys(boundaries))

    @staticmethod
    def _determine_eligibility(
        validation_result: PhysicsValidationResult,
        applicability_boundary: Iterable[str],
    ) -> CaseKnowledgeEligibility:
        qa = validation_result.qa_summary
        if not qa:
            return CaseKnowledgeEligibility.NOT_ELIGIBLE
        if not qa.get("physics_can_proceed"):
            return CaseKnowledgeEligibility.NOT_ELIGIBLE
        if not list(applicability_boundary):
            return CaseKnowledgeEligibility.NEEDS_MORE_VALIDATION
        return CaseKnowledgeEligibility.ELIGIBLE

    @staticmethod
    def _determine_confidence(
        validation_result: PhysicsValidationResult,
        eligibility: CaseKnowledgeEligibility,
    ) -> CaseLearningConfidence:
        if eligibility != CaseKnowledgeEligibility.ELIGIBLE:
            return CaseLearningConfidence.LOW
        if validation_result.comparison_status == "partial_numeric_closure":
            return CaseLearningConfidence.MEDIUM
        if validation_result.comparison_status:
            return CaseLearningConfidence.HIGH
        return CaseLearningConfidence.MEDIUM

    @staticmethod
    def _build_evidence_links(
        summary_path: Path,
        report_path: Path | None,
        bundle_path: Path | None,
        comparison_path: Path | None,
        *,
        case_plan_path: Path | None,
    ) -> Dict[str, str]:
        links = {"case_summary": str(summary_path)}
        if report_path is not None and report_path != summary_path:
            links["runtime_report"] = str(report_path)
        if case_plan_path is not None:
            links["case_plan"] = str(case_plan_path)
        if bundle_path is not None:
            links["bundle_path"] = str(bundle_path)
            for filename, role in (
                ("bc_strategy.json", "bc_strategy"),
                ("mesh_strategy.json", "mesh_strategy"),
                ("geometry_semantics.json", "geometry_semantics"),
            ):
                candidate = bundle_path / filename
                if candidate.exists():
                    links[role] = str(candidate)
        if comparison_path is not None:
            links["comparison_artifact"] = str(comparison_path)
        return links

    @staticmethod
    def _build_source_artifacts(evidence_links: Dict[str, str]) -> list[EvidenceArtifactRef]:
        refs: list[EvidenceArtifactRef] = []
        role_notes = {
            "case_summary": "Primary case artifact for ingestion. May be a case summary, a validation metrics artifact, or a runtime report.",
            "runtime_report": "Execution and QA evidence source.",
            "case_plan": "Planning-side boundary-role and numerics context source.",
            "comparison_artifact": "Validation comparison source.",
            "bc_strategy": "Boundary-condition pattern source.",
            "mesh_strategy": "Mesh strategy source.",
            "geometry_semantics": "Geometry-family semantics source.",
            "bundle_path": "Canonical bundle root for the learned case.",
        }
        for artifact_role, path in evidence_links.items():
            refs.append(
                EvidenceArtifactRef(
                    artifact_role=artifact_role,
                    path=path,
                    required_for_reuse=artifact_role
                    in {"case_summary", "runtime_report", "comparison_artifact", "bc_strategy", "mesh_strategy"},
                    note=role_notes.get(artifact_role),
                )
            )
        return refs

    @staticmethod
    def _build_retrieval_tags(
        *,
        fixture_name: str,
        geometry_family: str,
        flow_domain: str,
        flow_regime: str,
        benchmark_status: BenchmarkStatusSummary,
        bc_pattern: BoundaryConditionPattern,
    ) -> list[str]:
        tags = {
            fixture_name,
            geometry_family,
            flow_domain,
            flow_regime,
            benchmark_status.case_role,
        }
        if benchmark_status.validation_mode:
            tags.add(benchmark_status.validation_mode)
        tags.update(bc_pattern.boundary_roles)
        tags.update(bc_pattern.condition_types)
        return sorted(tag for tag in tags if isinstance(tag, str) and tag)

    @staticmethod
    def _build_recommended_consumers(
        validation_result: PhysicsValidationResult,
        benchmark_status: BenchmarkStatusSummary,
    ) -> list[str]:
        consumers = ["planning"]
        if validation_result.qa_summary:
            consumers.append("qa")
        if benchmark_status.is_benchmark_case or benchmark_status.validation_mode == "benchmark_based_validation":
            consumers.append("intervention")
        return consumers

    @staticmethod
    def _build_open_questions(summary: Dict[str, Any], comparison: Dict[str, Any]) -> list[str]:
        questions = list((summary.get("alignment", {}) or {}).get("unresolved_parameters", []) or [])
        if comparison.get("comparison_status") == "partial_numeric_closure":
            questions.append("Should profile-curve digitization be completed before stronger benchmark promotion?")
        if summary.get("benchmark_reference_status") == "partial_reference_table":
            questions.append("Should this success case gain a stronger non-benchmark validation layer beyond the current partial reference table?")
        return list(dict.fromkeys(questions))
