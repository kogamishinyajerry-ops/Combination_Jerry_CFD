"""
Core enumerations for CFD-AI Workbench.

This module defines all enums used across the system:
- CaseStatus: The state machine states for a CFD case
- ArtifactType: Types of artifacts that can be stored
- EventType: Types of events that can be recorded
"""

from enum import Enum


class CaseStatus(Enum):
    """
    The complete state machine for a CFD case.

    Flow:
        uploaded → cad_checked → healed → domain_ready → meshed →
        case_generated → running → reviewed → completed

    Any state can transition to failed.
    """
    UPLOADED = "uploaded"
    CAD_CHECKED = "cad_checked"
    HEALED = "healed"
    HEALED_WITH_ISSUES = "healed_with_issues"
    DOMAIN_READY = "domain_ready"
    MESHED = "meshed"
    PLANNED = "planned"  # Case plan generated
    CASE_GENERATED = "case_generated"
    GENERATED = "case_generated"  # Backward-compatible alias used by older services/tests
    GENERATED_WITH_WARNINGS = "generated_with_warnings"  # Case generated but has warnings
    READY_TO_RUN = "ready_to_run"  # Case is ready for solver execution
    PREFLIGHT_PASSED = "preflight_passed"
    MESH_VERIFIED = "mesh_verified"
    RUNNING = "running"
    NUMERICALLY_VALID = "numerically_valid"
    PHYSICALLY_VALID = "physically_valid"
    REVIEWED = "reviewed"
    NEEDS_REVIEW = "needs_review"
    REPAIRING = "repairing"
    DIVERGED = "diverged"
    BUDGET_EXCEEDED = "budget_exceeded"
    COMPLETED = "completed"
    FAILED = "failed"

    @classmethod
    def valid_transitions(cls) -> dict[str, list[str]]:
        """
        Define legal state transitions.

        Returns a dictionary mapping each state to its allowed next states.
        """
        return {
            cls.UPLOADED.value: [cls.CAD_CHECKED.value, cls.FAILED.value],
            cls.CAD_CHECKED.value: [cls.HEALED.value, cls.HEALED_WITH_ISSUES.value, cls.FAILED.value],
            cls.HEALED.value: [cls.DOMAIN_READY.value, cls.CAD_CHECKED.value, cls.FAILED.value],
            cls.HEALED_WITH_ISSUES.value: [cls.HEALED.value, cls.DOMAIN_READY.value, cls.CAD_CHECKED.value, cls.FAILED.value],
            cls.DOMAIN_READY.value: [cls.MESHED.value, cls.HEALED.value, cls.FAILED.value],
            cls.MESHED.value: [cls.MESH_VERIFIED.value, cls.NEEDS_REVIEW.value, cls.PLANNED.value, cls.CASE_GENERATED.value, cls.DOMAIN_READY.value, cls.FAILED.value],
            cls.MESH_VERIFIED.value: [cls.PLANNED.value, cls.CASE_GENERATED.value, cls.MESHED.value, cls.NEEDS_REVIEW.value, cls.READY_TO_RUN.value, cls.RUNNING.value, cls.FAILED.value],
            cls.PLANNED.value: [cls.CASE_GENERATED.value, cls.GENERATED_WITH_WARNINGS.value, cls.MESHED.value, cls.FAILED.value],
            cls.CASE_GENERATED.value: [cls.GENERATED_WITH_WARNINGS.value, cls.MESH_VERIFIED.value, cls.READY_TO_RUN.value, cls.PREFLIGHT_PASSED.value, cls.NEEDS_REVIEW.value, cls.RUNNING.value, cls.MESHED.value, cls.FAILED.value],
            cls.GENERATED_WITH_WARNINGS.value: [cls.MESH_VERIFIED.value, cls.READY_TO_RUN.value, cls.PREFLIGHT_PASSED.value, cls.NEEDS_REVIEW.value, cls.CASE_GENERATED.value, cls.MESHED.value, cls.FAILED.value],
            cls.READY_TO_RUN.value: [cls.MESH_VERIFIED.value, cls.PREFLIGHT_PASSED.value, cls.NEEDS_REVIEW.value, cls.RUNNING.value, cls.CASE_GENERATED.value, cls.FAILED.value],
            cls.PREFLIGHT_PASSED.value: [cls.RUNNING.value, cls.READY_TO_RUN.value, cls.NEEDS_REVIEW.value, cls.FAILED.value],
            cls.RUNNING.value: [cls.NUMERICALLY_VALID.value, cls.NEEDS_REVIEW.value, cls.REVIEWED.value, cls.READY_TO_RUN.value, cls.DIVERGED.value, cls.FAILED.value],
            cls.DIVERGED.value: [cls.REPAIRING.value, cls.READY_TO_RUN.value, cls.FAILED.value],
            cls.REPAIRING.value: [cls.READY_TO_RUN.value, cls.PREFLIGHT_PASSED.value, cls.FAILED.value],
            cls.NUMERICALLY_VALID.value: [cls.PHYSICALLY_VALID.value, cls.NEEDS_REVIEW.value, cls.RUNNING.value, cls.FAILED.value],
            cls.PHYSICALLY_VALID.value: [cls.REVIEWED.value, cls.NEEDS_REVIEW.value, cls.RUNNING.value, cls.FAILED.value],
            cls.NEEDS_REVIEW.value: [cls.MESH_VERIFIED.value, cls.NUMERICALLY_VALID.value, cls.PHYSICALLY_VALID.value, cls.REPAIRING.value, cls.REVIEWED.value, cls.FAILED.value],
            cls.REVIEWED.value: [cls.COMPLETED.value, cls.RUNNING.value, cls.PHYSICALLY_VALID.value, cls.NEEDS_REVIEW.value, cls.FAILED.value],
            cls.BUDGET_EXCEEDED.value: [],  # Terminal budget gate
            cls.COMPLETED.value: [],  # Terminal state
            cls.FAILED.value: [],  # Terminal state (for now, retry creates new events)
        }

    def can_transition_to(self, next_state: "CaseStatus") -> bool:
        """Check if a transition to the given state is valid."""
        allowed = self.valid_transitions().get(self.value, [])
        return next_state.value in allowed

    def is_terminal(self) -> bool:
        """Check if this is a terminal state."""
        return self in [self.COMPLETED, self.FAILED, self.BUDGET_EXCEEDED]

    def is_active(self) -> bool:
        """Check if this is an active (non-terminal) state."""
        return not self.is_terminal()


class ArtifactType(Enum):
    """
    Types of artifacts that can be associated with a case.

    These correspond to different stages of the CFD workflow.
    """
    # Input artifacts
    INPUT_FILE = "input_file"  # Original uploaded CAD file
    UPLOAD_INFO = "input_file"  # Backward-compatible alias used by some tests/fixtures

    # Harness planning artifacts
    STUDY_SPEC = "study_spec"
    MISSION_BUDGET = "mission_budget"
    ACCEPTANCE_CONTRACT = "acceptance_contract"

    # CAD processing artifacts
    GEOMETRY_NORMALIZED = "geometry_normalized"  # Normalized internal representation
    CAD_CHECKED = "cad_checked"  # Checked CAD geometry
    QUALITY_REPORT = "quality_report"  # CAD quality check results
    GEOMETRY_HEALED = "geometry_healed"  # Healed geometry
    HEALING_REPORT = "healing_report"  # Geometry healing report
    HEAL_LOG = "heal_log"  # Healing process log

    # Domain artifacts (Step 3)
    FLUID_DOMAIN = "fluid_domain"  # Extracted fluid domain geometry
    FLUID_DOMAIN_GEOMETRY = "fluid_domain_geometry"  # Fluid domain geometry (alias)
    BOUNDARY_MAP = "boundary_map"  # Boundary identification results
    BOUNDARY_CANDIDATES = "boundary_candidates"  # Boundary candidates from Step 3
    REGION_MAP = "region_map"  # Region map from Step 3
    DOMAIN_REPORT = "domain_report"  # Domain building report
    GEOMETRY_SEMANTICS = "geometry_semantics"  # Semantic geometry interpretation output
    REPAIR_PLAN = "repair_plan"  # Structured geometry repair intent for runtime intake

    # Harness strategy artifacts
    PHYSICS_PLAN = "physics_plan"
    BC_STRATEGY = "bc_strategy"
    SOLVER_STRATEGY = "solver_strategy"
    MESH_STRATEGY = "mesh_strategy"
    INITIAL_FIELD_PRIORS = "initial_field_priors"
    GEOMETRY_INTAKE_REPORT = "geometry_intake_report"
    INTERVENTION_BRIEF = "intervention_brief"
    FAILURE_ATTRIBUTION_REPORT = "failure_attribution_report"
    RECOVERY_RECOMMENDATION = "recovery_recommendation"
    ESCALATION_REPORT = "escalation_report"
    INTERVENTION_POLICY_DECISION = "intervention_policy_decision"
    RECOVERY_PLAYBOOK_SELECTION = "recovery_playbook_selection"
    OPERATOR_APPROVAL_DECISION = "operator_approval_decision"

    # Mesh artifacts (Step 4)
    MESH_FILE = "mesh_file"  # Generated mesh file
    MESH_RAW = "mesh_raw"  # Raw mesh file (.msh)
    MESH_CONVERTED = "mesh_converted"  # Converted mesh (e.g., OpenFOAM polyMesh)
    MESH_REPORT = "mesh_report"  # Mesh building report
    MESH_QUALITY = "mesh_quality"  # Mesh quality metrics (JSON)
    MESH_QUALITY_REPORT = "mesh_quality_report"  # Mesh quality metrics (alias)
    MESH_LOG = "mesh_log"  # Mesh generation log
    MESH_BUILD_LOG = "mesh_build_log"  # Detailed mesh build log
    MESH_CONFIG = "mesh_config"  # Mesh configuration snapshot
    PATCH_MAP = "patch_map"  # Patch map for OpenFOAM boundary conditions

    # OpenFOAM case artifacts (Step 5)
    CASE_PLAN = "case_plan"  # Case plan JSON from case_planner
    OPENFOAM_CASE = "openfoam_case"  # Generated OpenFOAM case directory
    BOUNDARY_MAPPING_REPORT = "boundary_mapping_report"  # Boundary condition mapping report
    SOLVER_READINESS = "solver_readiness"  # Solver readiness assessment
    CASE_GENERATION_REPORT = "case_generation_report"  # Case generation report
    FOAM_CASE = "foam_case"  # Complete OpenFOAM case directory (alias)
    CASE_CONFIG = "case_config"  # Case configuration JSON (alias)
    CASE_MANIFEST = "case_manifest"  # Frozen runtime contract for a generated case
    DICTIONARY_DIFF_REPORT = "dictionary_diff_report"  # Delta between generated dictionaries and defaults
    PREFLIGHT_REPORT = "preflight_report"  # Runtime readiness report before execution

    # Run & Review artifacts (Step 6)
    SOLVER_LOG = "solver_log"  # OpenFOAM solver output
    RESIDUALS_DATA = "residuals_data"  # Residual history data
    RUN_LOG = "run_log"  # Run process log
    RUN_SESSION = "run_session"  # Complete run session record
    RUNTIME_STATUS = "runtime_status"  # Runtime status snapshot
    RESIDUAL_SUMMARY = "residual_summary"  # Parsed residual summary
    REVIEW_REPORT = "review_report"  # Error classification report
    RETRY_DECISION = "retry_decision"  # Retry recommendation
    PATCH_RECORD = "patch_record"  # Applied patch details
    FINAL_OUTCOME = "final_outcome"  # Final run outcome
    MESH_VALIDATION_REPORT = "mesh_validation_report"
    NUMERICS_VALIDATION_REPORT = "numerics_validation_report"
    PHYSICS_VALIDATION_REPORT = "physics_validation_report"
    OBJECTIVE_VALIDATION_REPORT = "objective_validation_report"
    RECOVERY_DECISION = "recovery_decision"

    # Postprocessor artifacts (Step 7)
    RESULTS_SUMMARY = "results_summary"  # Parsed results JSON
    KEY_METRICS = "key_metrics"  # Extracted key metrics
    RESIDUAL_PLOT = "residual_plot"  # Residual convergence plot
    EXTRACTED_TABLES = "extracted_tables"  # Optional extracted tables

    # Sanity artifacts (Step 7)
    SANITY_REPORT = "sanity_report"  # Physical sanity check report
    RISK_FLAGS = "risk_flags"  # Risk assessment flags

    # Report artifacts (Step 7)
    CASE_REPORT_MD = "case_report_md"  # Markdown report
    CASE_REPORT_HTML = "case_report_html"  # HTML report
    EXECUTIVE_SUMMARY = "executive_summary"  # Executive summary
    REPORT_MANIFEST = "report_manifest"  # Report manifest

    # Legacy aliases
    VISUALIZATION = "visualization"  # ParaView screenshots/plots
    SANITY_CHECK_REPORT = "sanity_check_report"  # Alias for SANITY_REPORT
    FINAL_REPORT = "final_report"  # Alias for CASE_REPORT_MD


class ArtifactStatus(Enum):
    """Status of artifact processing."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class EventType(Enum):
    """
    Types of events that can be recorded for a case.

    Events provide a complete audit trail of the workflow.
    """
    # State transitions
    STATE_TRANSITION = "state_transition"  # Generic state change
    STATUS_UPDATE = "status_update"  # Status field update

    # Processing events
    UPLOAD_STARTED = "upload_started"
    UPLOAD_COMPLETED = "upload_completed"
    UPLOAD_FAILED = "upload_failed"

    CAD_CHECK_STARTED = "cad_check_started"
    CAD_CHECK_COMPLETED = "cad_check_completed"
    CAD_CHECK_FAILED = "cad_check_failed"

    HEALING_STARTED = "healing_started"
    HEALING_COMPLETED = "healing_completed"
    HEALING_FAILED = "healing_failed"
    HEALING_PARTIAL = "healing_partial"  # Some issues remained

    DOMAIN_BUILD_STARTED = "domain_build_started"
    DOMAIN_BUILD_COMPLETED = "domain_build_completed"
    DOMAIN_BUILD_FAILED = "domain_build_failed"

    MESHING_STARTED = "meshing_started"
    MESHING_COMPLETED = "meshing_completed"
    MESHING_FAILED = "meshing_failed"
    MESHING_RETRY = "meshing_retry"
    MESH_BUILT = "mesh_built"  # Mesh successfully built

    # Case planning events (Step 5)
    PLANNING_STARTED = "planning_started"
    PLANNING_COMPLETED = "planning_completed"
    PLANNING_FAILED = "planning_failed"

    # Case generation events (Step 5)
    CASE_GEN_STARTED = "case_gen_started"
    CASE_GEN_COMPLETED = "case_gen_completed"
    CASE_GEN_FAILED = "case_gen_failed"
    PREFLIGHT_STARTED = "preflight_started"
    PREFLIGHT_COMPLETED = "preflight_completed"
    PREFLIGHT_FAILED = "preflight_failed"
    GEOMETRY_INTAKE_STARTED = "geometry_intake_started"
    GEOMETRY_INTAKE_COMPLETED = "geometry_intake_completed"
    GEOMETRY_INTAKE_FAILED = "geometry_intake_failed"
    MESH_VALIDATION_STARTED = "mesh_validation_started"
    MESH_VALIDATION_COMPLETED = "mesh_validation_completed"
    MESH_VALIDATION_FAILED = "mesh_validation_failed"
    NUMERICS_VALIDATION_STARTED = "numerics_validation_started"
    NUMERICS_VALIDATION_COMPLETED = "numerics_validation_completed"
    NUMERICS_VALIDATION_FAILED = "numerics_validation_failed"

    RUN_STARTED = "run_started"
    RUN_COMPLETED = "run_completed"
    RUN_FAILED = "run_failed"
    RUN_STOPPED = "run_stopped"
    PHYSICS_VALIDATION_STARTED = "physics_validation_started"
    PHYSICS_VALIDATION_COMPLETED = "physics_validation_completed"
    PHYSICS_VALIDATION_FAILED = "physics_validation_failed"
    OBJECTIVE_VALIDATION_STARTED = "objective_validation_started"
    OBJECTIVE_VALIDATION_COMPLETED = "objective_validation_completed"
    OBJECTIVE_VALIDATION_FAILED = "objective_validation_failed"
    INTERVENTION_STARTED = "intervention_started"
    INTERVENTION_COMPLETED = "intervention_completed"
    INTERVENTION_FAILED = "intervention_failed"
    INTERVENTION_POLICY_STARTED = "intervention_policy_started"
    INTERVENTION_POLICY_COMPLETED = "intervention_policy_completed"
    INTERVENTION_POLICY_FAILED = "intervention_policy_failed"
    RECOVERY_PLAYBOOK_SELECTION_STARTED = "recovery_playbook_selection_started"
    RECOVERY_PLAYBOOK_SELECTION_COMPLETED = "recovery_playbook_selection_completed"
    RECOVERY_PLAYBOOK_SELECTION_FAILED = "recovery_playbook_selection_failed"
    OPERATOR_APPROVAL_STARTED = "operator_approval_started"
    OPERATOR_APPROVAL_COMPLETED = "operator_approval_completed"
    OPERATOR_APPROVAL_FAILED = "operator_approval_failed"
    RECOVERY_PLANNING_STARTED = "recovery_planning_started"
    RECOVERY_PLANNING_COMPLETED = "recovery_planning_completed"
    RECOVERY_PLANNING_FAILED = "recovery_planning_failed"

    REVIEW_STARTED = "review_started"
    REVIEW_COMPLETED = "review_completed"
    REVIEW_FAILED = "review_failed"

    # Postprocessor events (Step 7)
    POSTPROCESS_STARTED = "postprocess_started"
    POSTPROCESS_COMPLETED = "postprocess_completed"
    POSTPROCESS_FAILED = "postprocess_failed"

    # Sanity checker events (Step 7)
    SANITY_CHECK_STARTED = "sanity_check_started"
    SANITY_CHECK_COMPLETED = "sanity_check_completed"
    SANITY_CHECK_FAILED = "sanity_check_failed"

    # Reporter events (Step 7)
    REPORT_GENERATION_STARTED = "report_generation_started"
    REPORT_GENERATION_COMPLETED = "report_generation_completed"
    REPORT_GENERATION_FAILED = "report_generation_failed"

    # User actions
    RETRY_REQUESTED = "retry_requested"
    MANUAL_INTERVENTION = "manual_intervention"
    CONFIG_UPDATED = "config_updated"

    # System events
    WARNING = "warning"  # Non-fatal issue
    ERROR = "error"  # Fatal error
    INFO = "info"  # General information
