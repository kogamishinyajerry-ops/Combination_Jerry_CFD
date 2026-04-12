"""Whitelisted advisory recovery playbooks for operator-facing guidance."""

from __future__ import annotations

from .schemas import InterventionDecisionType, InterventionStage


PLAYBOOK_LIBRARY: dict[tuple[InterventionStage, InterventionDecisionType], dict[str, object]] = {
    (
        InterventionStage.NUMERICS_VALIDATION,
        InterventionDecisionType.ESCALATE,
    ): {
        "playbooks": [
            {
                "playbook_id": "numerics_residual_review",
                "title": "Review residual divergence signals",
                "summary": "Inspect final residual growth, divergence markers, and stopping point before any manual retry plan is chosen.",
            },
            {
                "playbook_id": "solver_settings_review",
                "title": "Review solver stability settings",
                "summary": "Compare relaxation, schemes, and initialization priors against the approved runtime baseline.",
            },
        ],
        "manual_next_steps": [
            "Open the numerics validation report and identify the first blocking failed check.",
            "Compare solver settings and initial fields against the last known green baseline for this fixture or case family.",
            "Escalate to a CFD engineer before any manual dictionary edits or rerun approval.",
        ],
    },
    (
        InterventionStage.PHYSICS_VALIDATION,
        InterventionDecisionType.ESCALATE,
    ): {
        "playbooks": [
            {
                "playbook_id": "mass_balance_diagnosis",
                "title": "Diagnose physical plausibility failure",
                "summary": "Inspect mass balance, force coefficients, and non-physical markers to determine whether the run is physically credible.",
            },
            {
                "playbook_id": "boundary_condition_review",
                "title": "Review boundary-condition plausibility",
                "summary": "Check whether inlet, outlet, and wall assumptions remain physically consistent with the intended scenario.",
            },
        ],
        "manual_next_steps": [
            "Review the physics validation report and failure attribution report together.",
            "Confirm that boundary assumptions and reference values match the intended case setup.",
            "Escalate to domain review before approving any manual runtime changes.",
        ],
    },
    (
        InterventionStage.OBJECTIVE_VALIDATION,
        InterventionDecisionType.OPERATOR_GUIDANCE,
    ): {
        "playbooks": [
            {
                "playbook_id": "objective_target_review",
                "title": "Review objective mismatch against acceptance targets",
                "summary": "Compare extracted result metrics with the declared engineering objective and acceptance criteria.",
            },
            {
                "playbook_id": "acceptance_contract_check",
                "title": "Check objective and acceptance contract inputs",
                "summary": "Verify that objective thresholds and acceptance expectations were specified correctly before considering any rerun.",
            },
        ],
        "manual_next_steps": [
            "Confirm the objective specification and acceptance target used for the run.",
            "Review whether the case is physically valid but simply outside the requested objective threshold.",
            "If a rerun is considered, require human approval and preserve the current QA block.",
        ],
    },
    (
        InterventionStage.UNKNOWN,
        InterventionDecisionType.MONITOR_ONLY,
    ): {
        "playbooks": [],
        "manual_next_steps": [
            "Record the advisory outcome and continue monitoring without changing case state or runtime assets.",
        ],
    },
}


DEFAULT_DISALLOWED_ACTIONS = [
    "Do not modify physics-critical OpenFOAM files directly from selector output.",
    "Do not automatically rerun the solver from playbook output.",
    "Do not bypass QA gates or mark the case as passed.",
    "Do not execute recovery actions without explicit human approval.",
]
