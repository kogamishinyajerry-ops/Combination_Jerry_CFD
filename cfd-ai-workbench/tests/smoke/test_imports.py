"""
Smoke tests - Module import validation.

These tests verify that all modules can be imported without errors.
Run with: pytest tests/smoke/test_imports.py -v
"""

import pytest
from pathlib import Path


class TestCoreImports:
    """Test that core modules can be imported."""

    def test_import_enums(self):
        """Test importing core enums."""
        from core.domain.enums import CaseStatus, ArtifactType, EventType
        assert CaseStatus.UPLOADED is not None
        assert ArtifactType.INPUT_FILE is not None
        assert EventType.STATE_TRANSITION is not None

    def test_import_models(self):
        """Test importing core models."""
        from core.domain.models import Base, Project, Case, Artifact, CaseEvent
        assert Base is not None
        assert Project is not None
        assert Case is not None

    def test_import_state_machine(self):
        """Test importing state machine."""
        from core.orchestrator.state_machine import CaseStateMachine, StateTransitionError
        assert CaseStateMachine is not None
        assert StateTransitionError is not None

    def test_import_paths(self):
        """Test importing path manager."""
        from core.storage.paths import get_path_manager
        assert get_path_manager is not None

    def test_import_artifact_store(self):
        """Test importing artifact store."""
        from core.storage.artifact_store import ArtifactStore, get_artifact_store
        assert ArtifactStore is not None
        assert get_artifact_store is not None


class TestServiceImports:
    """Test that service modules can be imported."""

    def test_import_cad_quality_gate(self):
        """Test importing CAD quality gate service."""
        from services.cad_quality_gate import CadQualityGateService
        assert CadQualityGateService is not None

    def test_import_geometry_healer(self):
        """Test importing geometry healer service."""
        from services.geometry_healer import GeometryHealerService
        assert GeometryHealerService is not None

    def test_import_domain_builder(self):
        """Test importing domain builder service."""
        from services.domain_builder import DomainBuilderService
        assert DomainBuilderService is not None

    def test_import_mesh_builder(self):
        """Test importing mesh builder service."""
        from services.mesh_builder import MeshBuilderService
        assert MeshBuilderService is not None

    def test_import_case_planner(self):
        """Test importing case planner service."""
        from services.case_planner import CasePlannerService
        assert CasePlannerService is not None

    def test_import_foam_case_generator(self):
        """Test importing foam case generator service."""
        from services.foam_case_generator import FoamCaseGeneratorService
        assert FoamCaseGeneratorService is not None

    def test_import_runner(self):
        """Test importing runner service."""
        from services.runner import RunnerService
        assert RunnerService is not None

    def test_import_reviewer_corrector(self):
        """Test importing reviewer corrector service."""
        from services.reviewer_corrector import ReviewerCorrectorService
        assert ReviewerCorrectorService is not None

    def test_import_postprocessor(self):
        """Test importing postprocessor service."""
        from services.postprocessor import PostprocessorService
        assert PostprocessorService is not None

    def test_import_sanity_checker(self):
        """Test importing sanity checker service."""
        from services.physical_sanity_checker import PhysicalSanityCheckerService
        assert PhysicalSanityCheckerService is not None

    def test_import_reporter(self):
        """Test importing reporter service."""
        from services.reporter import ReporterService
        assert ReporterService is not None


class TestAdapterImports:
    """Test that adapter modules can be imported."""

    def test_import_occ_adapter(self):
        """Test importing OCC adapter."""
        from adapters.occ import loader, healing, export
        assert loader is not None
        assert healing is not None
        assert export is not None

    def test_import_gmsh_adapter(self):
        """Test importing Gmsh adapter."""
        from adapters.gmsh import mesh_ops, quality_ops, export_ops
        assert mesh_ops is not None
        assert quality_ops is not None
        assert export_ops is not None

    def test_import_openfoam_adapter(self):
        """Test importing OpenFOAM adapter."""
        from adapters.openfoam import dictionary_io, case_layout, log_parsers
        assert dictionary_io is not None
        assert case_layout is not None
        assert log_parsers is not None


class TestConfigImports:
    """Test that config modules can be imported."""

    def test_import_settings(self):
        """Test importing settings."""
        from configs.settings import Settings, get_settings
        assert Settings is not None
        settings = get_settings()
        assert settings.app_name == "CFD-AI Workbench"


class TestToolImports:
    """Test that tool modules can be imported."""

    def test_import_engineering_audit(self):
        """Test importing engineering audit tools."""
        from tools.engineering_audit import (
            EngineeringAuditor,
            run_audit,
            TechDebtPriority,
            EngineeringAuditReport,
        )
        assert EngineeringAuditor is not None
        assert run_audit is not None
        assert TechDebtPriority is not None
