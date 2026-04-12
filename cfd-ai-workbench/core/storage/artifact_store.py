"""Artifact Store - Persistent storage for runner and reviewer artifacts"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, TypeVar, Type
from pydantic import BaseModel

T = TypeVar('T', bound=BaseModel)


class ArtifactStore:
    """
    Persistent storage for runner and reviewer artifacts.

    Stores JSON artifacts to disk for run sessions, runtime status,
    residual summaries, review reports, retry decisions, and patch records.
    """

    def __init__(self, base_path: Path):
        """
        Initialize the artifact store.

        Args:
            base_path: Base directory for storing artifacts
        """
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _get_run_dir(self, case_id: int, session_id: str) -> Path:
        """Get the directory for a run session's artifacts"""
        run_dir = self.base_path / f"case_{case_id}" / "runs" / session_id
        run_dir.mkdir(parents=True, exist_ok=True)
        return run_dir

    def _get_review_dir(self, case_id: int, session_id: str) -> Path:
        """Get the directory for review artifacts"""
        review_dir = self.base_path / f"case_{case_id}" / "reviews" / session_id
        review_dir.mkdir(parents=True, exist_ok=True)
        return review_dir

    def _get_case_root_dir(self, case_id: int) -> Path:
        """Get the root artifact directory for a case."""
        case_root = self.base_path / f"case_{case_id}"
        case_root.mkdir(parents=True, exist_ok=True)
        return case_root

    def get_preflight_report_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for a preflight report."""
        preflight_dir = self._get_case_root_dir(case_id) / "preflight"
        preflight_dir.mkdir(parents=True, exist_ok=True)
        return preflight_dir / "preflight_report.json"

    def get_mesh_validation_report_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for a mesh validation report."""
        mesh_validation_dir = self._get_case_root_dir(case_id) / "mesh_validation"
        mesh_validation_dir.mkdir(parents=True, exist_ok=True)
        return mesh_validation_dir / "mesh_validation_report.json"

    def get_numerics_validation_report_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for a numerics validation report."""
        numerics_validation_dir = self._get_case_root_dir(case_id) / "numerics_validation"
        numerics_validation_dir.mkdir(parents=True, exist_ok=True)
        return numerics_validation_dir / "numerics_validation_report.json"

    def get_physics_validation_report_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for a physics validation report."""
        physics_validation_dir = self._get_case_root_dir(case_id) / "physics_validation"
        physics_validation_dir.mkdir(parents=True, exist_ok=True)
        return physics_validation_dir / "physics_validation_report.json"

    def get_objective_validation_report_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for an objective validation report."""
        objective_validation_dir = self._get_case_root_dir(case_id) / "objective_validation"
        objective_validation_dir.mkdir(parents=True, exist_ok=True)
        return objective_validation_dir / "objective_validation_report.json"

    def get_physics_plan_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for a physics plan."""
        plan_dir = self._get_case_root_dir(case_id) / "artifacts" / "physics_plan"
        plan_dir.mkdir(parents=True, exist_ok=True)
        return plan_dir / "physics_plan.json"

    def get_case_manifest_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for a case manifest."""
        manifest_dir = self._get_case_root_dir(case_id) / "artifacts" / "case_manifest"
        manifest_dir.mkdir(parents=True, exist_ok=True)
        return manifest_dir / "case_manifest.json"

    def get_geometry_intake_report_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for a geometry intake report."""
        intake_dir = self._get_case_root_dir(case_id) / "geometry_intake"
        intake_dir.mkdir(parents=True, exist_ok=True)
        return intake_dir / "geometry_intake_report.json"

    def _get_intervention_dir(self, case_id: int) -> Path:
        """Get the canonical artifact-store directory for intervention artifacts."""
        intervention_dir = self._get_case_root_dir(case_id) / "intervention"
        intervention_dir.mkdir(parents=True, exist_ok=True)
        return intervention_dir

    def get_intervention_brief_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for an intervention brief."""
        return self._get_intervention_dir(case_id) / "intervention_brief.json"

    def get_failure_attribution_report_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for a failure attribution report."""
        return self._get_intervention_dir(case_id) / "failure_attribution_report.json"

    def get_recovery_recommendation_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for a recovery recommendation."""
        return self._get_intervention_dir(case_id) / "recovery_recommendation.json"

    def get_escalation_report_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for an escalation report."""
        return self._get_intervention_dir(case_id) / "escalation_report.json"

    def get_intervention_policy_decision_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for an intervention policy decision."""
        return self._get_intervention_dir(case_id) / "intervention_policy_decision.json"

    def get_recovery_playbook_selection_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for a recovery playbook selection."""
        return self._get_intervention_dir(case_id) / "recovery_playbook_selection.json"

    def get_operator_approval_decision_path(self, case_id: int) -> Path:
        """Get the canonical artifact-store path for an operator approval decision."""
        return self._get_intervention_dir(case_id) / "operator_approval_decision.json"

    # --- Run Session ---

    def save_run_session(self, case_id: int, session_id: str, data: BaseModel) -> Path:
        """Save run session data to JSON file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / "run_session.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_run_session(self, case_id: int, session_id: str, model_class: Type[T]) -> Optional[T]:
        """Load run session data from JSON file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / "run_session.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Runtime Status ---

    def save_runtime_status(self, case_id: int, session_id: str, data: BaseModel) -> Path:
        """Save runtime status to JSON file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / "runtime_status.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_runtime_status(self, case_id: int, session_id: str, model_class: Type[T]) -> Optional[T]:
        """Load runtime status from JSON file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / "runtime_status.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Residual Summary ---

    def save_residual_summary(self, case_id: int, session_id: str, data: BaseModel) -> Path:
        """Save residual summary to JSON file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / "residual_summary.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_residual_summary(self, case_id: int, session_id: str, model_class: Type[T]) -> Optional[T]:
        """Load residual summary from JSON file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / "residual_summary.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Review Report ---

    def save_review_report(self, case_id: int, session_id: str, data: BaseModel) -> Path:
        """Save review report to JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "review_report.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_review_report(self, case_id: int, session_id: str, model_class: Type[T]) -> Optional[T]:
        """Load review report from JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "review_report.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Retry Decision ---

    def save_retry_decision(self, case_id: int, session_id: str, data: BaseModel) -> Path:
        """Save retry decision to JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "retry_decision.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_retry_decision(self, case_id: int, session_id: str, model_class: Type[T]) -> Optional[T]:
        """Load retry decision from JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "retry_decision.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Patch Records ---

    def save_patch_records(self, case_id: int, session_id: str, records: list[BaseModel]) -> Path:
        """Save patch records to JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "patch_records.json"
        data = [r.model_dump() for r in records]
        file_path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        return file_path

    def load_patch_records(self, case_id: int, session_id: str, model_class: Type[T]) -> list[T]:
        """Load patch records from JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "patch_records.json"
        if not file_path.exists():
            return []
        data = json.loads(file_path.read_text(encoding="utf-8"))
        return [model_class.model_validate(item) for item in data]

    # --- Final Outcome ---

    def save_final_outcome(self, case_id: int, session_id: str, data: BaseModel) -> Path:
        """Save final outcome to JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "final_outcome.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_final_outcome(self, case_id: int, session_id: str, model_class: Type[T]) -> Optional[T]:
        """Load final outcome from JSON file"""
        review_dir = self._get_review_dir(case_id, session_id)
        file_path = review_dir / "final_outcome.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Log Files ---

    def save_log_file(self, case_id: int, session_id: str, log_type: str, content: str) -> Path:
        """Save log content to file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / f"{log_type}.log"
        file_path.write_text(content, encoding="utf-8")
        return file_path

    def load_log_file(self, case_id: int, session_id: str, log_type: str) -> Optional[str]:
        """Load log content from file"""
        run_dir = self._get_run_dir(case_id, session_id)
        file_path = run_dir / f"{log_type}.log"
        if not file_path.exists():
            return None
        return file_path.read_text(encoding="utf-8")

    # --- Preflight Report ---

    def save_preflight_report(self, case_id: int, data: BaseModel) -> Path:
        """Save a preflight report to JSON file"""
        file_path = self.get_preflight_report_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_preflight_report(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load a preflight report from JSON file"""
        file_path = self.base_path / f"case_{case_id}" / "preflight" / "preflight_report.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Mesh Validation Report Artifact ---

    def save_mesh_validation_report(self, case_id: int, data: BaseModel) -> Path:
        """Save a mesh validation report to JSON file"""
        file_path = self.get_mesh_validation_report_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_mesh_validation_report(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load a mesh validation report from JSON file"""
        file_path = self.base_path / f"case_{case_id}" / "mesh_validation" / "mesh_validation_report.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Numerics Validation Report Artifact ---

    def save_numerics_validation_report(self, case_id: int, data: BaseModel) -> Path:
        """Save a numerics validation report to JSON file"""
        file_path = self.get_numerics_validation_report_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_numerics_validation_report(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load a numerics validation report from JSON file"""
        file_path = self.get_numerics_validation_report_path(case_id)
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Physics Validation Report Artifact ---

    def save_physics_validation_report(self, case_id: int, data: BaseModel) -> Path:
        """Save a physics validation report to JSON file"""
        file_path = self.get_physics_validation_report_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_physics_validation_report(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load a physics validation report from JSON file"""
        file_path = self.get_physics_validation_report_path(case_id)
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Objective Validation Report Artifact ---

    def save_objective_validation_report(self, case_id: int, data: BaseModel) -> Path:
        """Save an objective validation report to JSON file"""
        file_path = self.get_objective_validation_report_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_objective_validation_report(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load an objective validation report from JSON file"""
        file_path = self.get_objective_validation_report_path(case_id)
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Physics Plan Artifact ---

    def save_physics_plan(self, case_id: int, data: BaseModel) -> Path:
        """Save a physics plan artifact to JSON file"""
        file_path = self.get_physics_plan_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_physics_plan(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load a physics plan artifact from JSON file"""
        file_path = self.base_path / f"case_{case_id}" / "artifacts" / "physics_plan" / "physics_plan.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Case Manifest Artifact ---

    def save_case_manifest(self, case_id: int, data: BaseModel) -> Path:
        """Save a case manifest artifact to JSON file"""
        file_path = self.get_case_manifest_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_case_manifest(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load a case manifest artifact from JSON file"""
        file_path = self.base_path / f"case_{case_id}" / "artifacts" / "case_manifest" / "case_manifest.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Geometry Intake Artifacts ---

    def save_geometry_semantics(self, case_id: int, data: BaseModel) -> Path:
        """Save geometry semantics artifact to JSON file."""
        intake_dir = self.base_path / f"case_{case_id}" / "geometry_intake"
        intake_dir.mkdir(parents=True, exist_ok=True)
        file_path = intake_dir / "geometry_semantics.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_geometry_semantics(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load geometry semantics artifact from JSON file."""
        file_path = self.base_path / f"case_{case_id}" / "geometry_intake" / "geometry_semantics.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    def save_repair_plan(self, case_id: int, data: BaseModel) -> Path:
        """Save repair plan artifact to JSON file."""
        intake_dir = self.base_path / f"case_{case_id}" / "geometry_intake"
        intake_dir.mkdir(parents=True, exist_ok=True)
        file_path = intake_dir / "repair_plan.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_repair_plan(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load repair plan artifact from JSON file."""
        file_path = self.base_path / f"case_{case_id}" / "geometry_intake" / "repair_plan.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    def save_mesh_strategy(self, case_id: int, data: BaseModel) -> Path:
        """Save mesh strategy artifact to JSON file."""
        intake_dir = self.base_path / f"case_{case_id}" / "geometry_intake"
        intake_dir.mkdir(parents=True, exist_ok=True)
        file_path = intake_dir / "mesh_strategy.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_mesh_strategy(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load mesh strategy artifact from JSON file."""
        file_path = self.base_path / f"case_{case_id}" / "geometry_intake" / "mesh_strategy.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    def save_bc_strategy(self, case_id: int, data: BaseModel) -> Path:
        """Save BC strategy artifact to JSON file."""
        intake_dir = self.base_path / f"case_{case_id}" / "geometry_intake"
        intake_dir.mkdir(parents=True, exist_ok=True)
        file_path = intake_dir / "bc_strategy.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_bc_strategy(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load BC strategy artifact from JSON file."""
        file_path = self.base_path / f"case_{case_id}" / "geometry_intake" / "bc_strategy.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    def save_initial_field_priors(self, case_id: int, data: BaseModel) -> Path:
        """Save initial field priors artifact to JSON file."""
        intake_dir = self.base_path / f"case_{case_id}" / "geometry_intake"
        intake_dir.mkdir(parents=True, exist_ok=True)
        file_path = intake_dir / "initial_field_priors.json"
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_initial_field_priors(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load initial field priors artifact from JSON file."""
        file_path = self.base_path / f"case_{case_id}" / "geometry_intake" / "initial_field_priors.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    def save_geometry_intake_report(self, case_id: int, data: BaseModel) -> Path:
        """Save geometry intake report to JSON file."""
        file_path = self.get_geometry_intake_report_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_geometry_intake_report(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load geometry intake report from JSON file."""
        file_path = self.base_path / f"case_{case_id}" / "geometry_intake" / "geometry_intake_report.json"
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Intervention Artifacts ---

    def save_intervention_brief(self, case_id: int, data: BaseModel) -> Path:
        """Save intervention brief artifact to JSON file."""
        file_path = self.get_intervention_brief_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_intervention_brief(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load intervention brief artifact from JSON file."""
        file_path = self.get_intervention_brief_path(case_id)
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    def save_failure_attribution_report(self, case_id: int, data: BaseModel) -> Path:
        """Save failure attribution artifact to JSON file."""
        file_path = self.get_failure_attribution_report_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_failure_attribution_report(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load failure attribution artifact from JSON file."""
        file_path = self.get_failure_attribution_report_path(case_id)
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    def save_recovery_recommendation(self, case_id: int, data: BaseModel) -> Path:
        """Save recovery recommendation artifact to JSON file."""
        file_path = self.get_recovery_recommendation_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_recovery_recommendation(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load recovery recommendation artifact from JSON file."""
        file_path = self.get_recovery_recommendation_path(case_id)
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    def save_escalation_report(self, case_id: int, data: BaseModel) -> Path:
        """Save escalation report artifact to JSON file."""
        file_path = self.get_escalation_report_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_escalation_report(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load escalation report artifact from JSON file."""
        file_path = self.get_escalation_report_path(case_id)
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    def save_intervention_policy_decision(self, case_id: int, data: BaseModel) -> Path:
        """Save intervention policy decision artifact to JSON file."""
        file_path = self.get_intervention_policy_decision_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_intervention_policy_decision(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load intervention policy decision artifact from JSON file."""
        file_path = self.get_intervention_policy_decision_path(case_id)
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    def save_recovery_playbook_selection(self, case_id: int, data: BaseModel) -> Path:
        """Save recovery playbook selection artifact to JSON file."""
        file_path = self.get_recovery_playbook_selection_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_recovery_playbook_selection(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load recovery playbook selection artifact from JSON file."""
        file_path = self.get_recovery_playbook_selection_path(case_id)
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    def save_operator_approval_decision(self, case_id: int, data: BaseModel) -> Path:
        """Save operator approval decision artifact to JSON file."""
        file_path = self.get_operator_approval_decision_path(case_id)
        file_path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    def load_operator_approval_decision(self, case_id: int, model_class: Type[T]) -> Optional[T]:
        """Load operator approval decision artifact from JSON file."""
        file_path = self.get_operator_approval_decision_path(case_id)
        if not file_path.exists():
            return None
        return model_class.model_validate_json(file_path.read_text(encoding="utf-8"))

    # --- Session Listing ---

    def list_run_sessions(self, case_id: int) -> list[str]:
        """List all run session IDs for a case"""
        runs_dir = self.base_path / f"case_{case_id}" / "runs"
        if not runs_dir.exists():
            return []
        return sorted([d.name for d in runs_dir.iterdir() if d.is_dir()])

    def list_review_sessions(self, case_id: int) -> list[str]:
        """List all review session IDs for a case"""
        reviews_dir = self.base_path / f"case_{case_id}" / "reviews"
        if not reviews_dir.exists():
            return []
        return sorted([d.name for d in reviews_dir.iterdir() if d.is_dir()])


# Global artifact store instance
_artifact_store: Optional[ArtifactStore] = None


def get_artifact_store(base_path: Optional[Path] = None) -> ArtifactStore:
    """
    Get the global artifact store instance.

    Args:
        base_path: Base path for artifacts (only used on first call)

    Returns:
        ArtifactStore instance
    """
    global _artifact_store
    if _artifact_store is None:
        if base_path is None:
            from core.storage.paths import get_path_manager
            path_manager = get_path_manager()
            base_path = path_manager.workspace / "artifacts"
        _artifact_store = ArtifactStore(base_path)
    return _artifact_store
