"""
Unit tests for core/governance — Gate Engine, Evidence Logger, 
Correction Recorder, Version Tracker, and Automation Levels.
"""

import tempfile
from pathlib import Path

import pytest

from core.governance import (
    GateEngine, GateResult, GatePhase,
    EvidenceLogger,
    CorrectionRecorder,
    VersionTracker,
    AutomationLevel, AutomationPermissionEngine,
    PermissionRequest, PermissionDecision,
)
from core.specs import (
    SpecBase,
    EvidenceBundle, EvidenceType, EvidenceSource,
    CorrectionSpec, CorrectionType, CorrectionScope, CorrectionImpact,
)
from core.specs.correction_spec import RemediationAction


# =========================================================================
# Gate Engine
# =========================================================================

class TestGateEngine:
    def test_default_gates_registered(self):
        engine = GateEngine()
        # Phase 1 gates
        result = engine.evaluate("G1-P1")
        assert result.gate_id == "G1-P1"
        assert result.gate_name == "Action Executability Gate"
        # Should fail because no evaluators are registered
        assert result.passed is False

    def test_custom_evaluator(self):
        engine = GateEngine()
        # Register a simple evaluator that always passes
        engine.register_evaluator(
            "check_nl_action_parseable",
            lambda context, **kw: True,
        )
        engine.register_evaluator(
            "check_action_plan_has_targets",
            lambda context, **kw: True,
        )
        result = engine.evaluate("G1-P1", context={"task": "test"})
        assert result.passed is True
        assert len(result.checks_passed) == 2

    def test_gate_blocks_on_failure(self):
        engine = GateEngine()
        engine.register_evaluator(
            "check_nl_action_parseable",
            lambda context, **kw: True,
        )
        engine.register_evaluator(
            "check_action_plan_has_targets",
            lambda context, **kw: False,  # This one fails
        )
        result = engine.evaluate("G1-P1")
        assert result.passed is False
        assert "ActionPlan has targets" in result.checks_failed

    def test_unknown_gate(self):
        engine = GateEngine()
        result = engine.evaluate("NONEXISTENT")
        assert result.passed is False
        assert "not registered" in result.blocking_reasons[0]

    def test_history(self):
        engine = GateEngine()
        engine.evaluate("G1-P1")
        engine.evaluate("G2-P1")
        assert len(engine.get_history()) == 2
        assert len(engine.get_history("G1-P1")) == 1


# =========================================================================
# Evidence Logger
# =========================================================================

class TestEvidenceLogger:
    def test_create_bundle(self):
        el = EvidenceLogger()
        bundle = el.create_bundle("test_bundle", "Test evidence")
        assert bundle.bundle_name == "test_bundle"

    def test_add_metric(self):
        el = EvidenceLogger()
        bundle = el.create_bundle("metrics")
        item = el.add_metric(bundle, "pressure_drop", 150.3, "Pa", case_id="c1")
        assert item.evidence_type == EvidenceType.METRIC
        assert item.value == 150.3
        assert len(bundle.items) == 1

    def test_add_chart(self):
        el = EvidenceLogger()
        bundle = el.create_bundle("charts")
        item = el.add_chart(bundle, "/path/to/chart.png", "Pressure contour")
        assert item.evidence_type == EvidenceType.CHART
        assert item.artifact_path == "/path/to/chart.png"

    def test_add_engineer_statement(self):
        el = EvidenceLogger()
        bundle = el.create_bundle("statements")
        item = el.add_engineer_statement(
            bundle, "This BC is correct because...", "Dr. Smith"
        )
        assert item.source == EvidenceSource.ENGINEER_PROVIDED
        assert item.verified is True

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            el = EvidenceLogger(storage_path=Path(tmpdir))
            bundle = el.create_bundle("persist_test")
            el.add_metric(bundle, "test_val", 42.0, "units")
            el.save(bundle)

            loaded = el.load(bundle.spec_id)
            assert loaded is not None
            assert loaded.bundle_name == "persist_test"
            assert len(loaded.items) == 1


# =========================================================================
# Correction Recorder
# =========================================================================

class TestCorrectionRecorder:
    def test_record_correction(self):
        recorder = CorrectionRecorder()
        corr = recorder.record_correction(
            correction_type=CorrectionType.BOUNDARY_CONDITION,
            error_description="Wrong BC",
            human_rationale="Should be fixedValue",
            scope=CorrectionScope.FAMILY,
        )
        assert corr.correction_type == CorrectionType.BOUNDARY_CONDITION
        assert corr.scope == CorrectionScope.FAMILY

    def test_remediation_flow(self):
        recorder = CorrectionRecorder()
        corr = recorder.record_correction(
            correction_type=CorrectionType.PARAMETER_VALUE,
            error_description="Wrong value",
            human_rationale="Too aggressive",
        )
        action = RemediationAction(
            action_type="update_spec",
            description="Fix the value",
            requires_replay=True,
        )
        recorder.add_remediation(corr, action)
        assert len(recorder.get_pending_replays()) == 1

        recorder.mark_remediation_applied(corr, 0)
        assert corr.is_resolved

        recorder.mark_replay_result(corr, True)
        assert len(recorder.get_pending_replays()) == 0

    def test_promotion(self):
        recorder = CorrectionRecorder()
        corr = recorder.record_correction(
            correction_type=CorrectionType.MESH_STRATEGY,
            error_description="Wrong refinement",
            human_rationale="Need finer mesh",
            scope=CorrectionScope.GLOBAL,
        )
        action = RemediationAction(
            action_type="update_spec",
            description="Fix mesh", applied=True,
        )
        recorder.add_remediation(corr, action)
        assert recorder.promote_to_standard(corr, ["spec_001"])
        assert corr.promoted_to_standard

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = CorrectionRecorder(storage_path=Path(tmpdir))
            corr = recorder.record_correction(
                correction_type=CorrectionType.EXPLANATION,
                error_description="Misleading",
                human_rationale="Needs clarification",
            )
            recorder.save(corr)

            loaded = recorder.load(corr.spec_id)
            assert loaded is not None
            assert loaded.error_description == "Misleading"


# =========================================================================
# Version Tracker
# =========================================================================

class TestVersionTracker:
    def test_record_and_retrieve(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tracker = VersionTracker(storage_path=Path(tmpdir))
            spec = SpecBase(tags=["v1"])
            entry = tracker.record_version(spec, "Initial version")
            assert entry.version == 1

            spec.bump_version()
            spec.tags.append("v2")
            entry2 = tracker.record_version(spec, "Updated tags")
            assert entry2.version == 2

            history = tracker.get_history(spec.spec_id)
            assert len(history) == 2

    def test_load_version(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tracker = VersionTracker(storage_path=Path(tmpdir))
            spec = SpecBase(notes="version 1 notes")
            tracker.record_version(spec, "v1")

            loaded = tracker.load_version(spec.spec_id, 1)
            assert loaded is not None
            assert loaded["notes"] == "version 1 notes"

    def test_diff_versions(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tracker = VersionTracker(storage_path=Path(tmpdir))
            spec = SpecBase(notes="original")
            tracker.record_version(spec, "v1")

            spec.bump_version()
            spec.notes = "modified"
            tracker.record_version(spec, "v2")

            diff = tracker.diff_versions(spec.spec_id, 1, 2)
            assert "notes" in diff
            assert diff["notes"]["old"] == "original"
            assert diff["notes"]["new"] == "modified"


# =========================================================================
# Automation Permission Engine
# =========================================================================

class TestAutomationPermissionEngine:
    def test_default_level(self):
        engine = AutomationPermissionEngine()
        assert engine.current_level == AutomationLevel.L0_SUGGEST

    def test_check_permission_at_current_level(self):
        engine = AutomationPermissionEngine()
        decision = engine.check_permission(PermissionRequest(
            requested_action="suggest",
            requested_level=AutomationLevel.L0_SUGGEST,
        ))
        assert decision.granted is True

    def test_check_permission_above_level(self):
        engine = AutomationPermissionEngine()
        decision = engine.check_permission(PermissionRequest(
            requested_action="auto_run",
            requested_level=AutomationLevel.L2_SUPERVISED,
        ))
        assert decision.granted is False
        assert decision.requires_engineer_approval is True

    def test_upgrade_success(self):
        engine = AutomationPermissionEngine()
        decision = engine.request_upgrade(
            AutomationLevel.L1_DRAFT,
            engineer_authorized=True,
        )
        assert decision.granted is True
        assert engine.current_level == AutomationLevel.L1_DRAFT

    def test_upgrade_blocked_no_auth(self):
        engine = AutomationPermissionEngine(
            initial_level=AutomationLevel.L1_DRAFT,
        )
        decision = engine.request_upgrade(
            AutomationLevel.L2_SUPERVISED,
            benchmark_pass_rate=0.9,
            unresolved_corrections=0,
            engineer_authorized=False,  # Missing auth
        )
        assert decision.granted is False

    def test_upgrade_blocked_low_benchmark(self):
        engine = AutomationPermissionEngine(
            initial_level=AutomationLevel.L1_DRAFT,
        )
        decision = engine.request_upgrade(
            AutomationLevel.L2_SUPERVISED,
            benchmark_pass_rate=0.5,  # Too low
            unresolved_corrections=0,
            engineer_authorized=True,
        )
        assert decision.granted is False

    def test_auto_downgrade(self):
        engine = AutomationPermissionEngine(
            initial_level=AutomationLevel.L2_SUPERVISED,
        )
        engine.force_downgrade(
            AutomationLevel.L0_SUGGEST,
            reason="Solver divergence detected",
        )
        assert engine.current_level == AutomationLevel.L0_SUGGEST

    def test_allowed_actions(self):
        assert "suggest" in AutomationLevel.L0_SUGGEST.allowed_actions
        assert "auto_run" not in AutomationLevel.L0_SUGGEST.allowed_actions
        assert "auto_run" in AutomationLevel.L2_SUPERVISED.allowed_actions
        assert "trial_run" in AutomationLevel.L3_EXPLORATION.allowed_actions

    def test_decision_log(self):
        engine = AutomationPermissionEngine()
        engine.check_permission(PermissionRequest(
            requested_action="test", requested_level=AutomationLevel.L0_SUGGEST,
        ))
        assert len(engine.get_decision_log()) == 1
