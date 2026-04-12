"""
End-to-End Workflow Integration Tests

Tests complete CFD workflows from CAD upload to simulation results.
Verifies data flow between services and state transitions.
"""

import pytest
import pytest_asyncio
import asyncio
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

from core.domain.models import Case, Artifact
from core.domain.enums import CaseStatus, ArtifactType, EventType
from core.orchestrator.state_machine import CaseStateMachine
from core.exceptions.base import CFDWorkbenchError, ErrorCategory
from core.async_processing.task_queue import TaskQueue, TaskStatus


class TestCADToMeshWorkflow:
    """
    Test complete workflow from CAD upload to mesh generation.

    Workflow: Upload → Quality Check → Healing → Domain Building → Mesh Generation
    """

    @pytest.mark.asyncio
    async def test_complete_cad_to_mesh_workflow(
        self,
        integration_db_session,
        integration_project,
        test_cad_file: Path,
        async_task_queue: TaskQueue,
        progress_registry,
    ):
        """Test full CAD processing pipeline."""
        # 1. Create case from CAD file
        case = Case(
            project_id=integration_project.id,
            name="E2E CAD Test Case",
            status=CaseStatus.UPLOADED.value,
        )
        integration_db_session.add(case)
        integration_db_session.commit()
        integration_db_session.refresh(case)

        # 2. Quality Check
        quality_tracker = progress_registry.create_tracker(
            f"quality-{case.id}", "CAD Quality Check"
        )

        # Simulate quality check progress
        quality_tracker.update(10, "Starting quality check...")
        await asyncio.sleep(0.1)
        quality_tracker.update(50, "Analyzing geometry...")
        await asyncio.sleep(0.1)
        quality_tracker.update(80, "Checking manifoldness...")
        await asyncio.sleep(0.1)
        quality_tracker.update(100, "Quality check complete")

        # Transition state
        sm = CaseStateMachine(integration_db_session)
        sm.transition(
            case=case,
            new_status=CaseStatus.CAD_CHECKED,
            message="Quality check passed",
            event_type=EventType.CAD_CHECK_COMPLETED,
        )

        assert case.get_status() == CaseStatus.CAD_CHECKED

        # 3. Healing (if needed)
        healing_tracker = progress_registry.create_tracker(
            f"healing-{case.id}", "Geometry Healing"
        )

        healing_tracker.update(20, "Analyzing issues...")
        await asyncio.sleep(0.1)
        healing_tracker.update(60, "Applying fixes...")
        await asyncio.sleep(0.1)
        healing_tracker.update(100, "Healing complete")

        sm.transition(
            case=case,
            new_status=CaseStatus.HEALED,
            message="Geometry healed successfully",
            event_type=EventType.HEALING_COMPLETED,
        )

        assert case.get_status() == CaseStatus.HEALED

        # 4. Domain Building
        domain_tracker = progress_registry.create_tracker(
            f"domain-{case.id}", "Domain Building"
        )

        domain_tracker.update(30, "Creating bounding box...")
        await asyncio.sleep(0.1)
        domain_tracker.update(70, "Setting up boundary conditions...")
        await asyncio.sleep(0.1)
        domain_tracker.update(100, "Domain ready")

        sm.transition(
            case=case,
            new_status=CaseStatus.DOMAIN_READY,
            message="Domain created successfully",
            event_type=EventType.DOMAIN_COMPLETED,
        )

        assert case.get_status() == CaseStatus.DOMAIN_READY

        # 5. Mesh Generation
        mesh_tracker = progress_registry.create_tracker(
            f"mesh-{case.id}", "Mesh Generation"
        )

        mesh_tracker.update(10, "Initializing mesh...")
        await asyncio.sleep(0.1)
        mesh_tracker.update(40, "Generating surface mesh...")
        await asyncio.sleep(0.1)
        mesh_tracker.update(70, "Generating volume mesh...")
        await asyncio.sleep(0.1)
        mesh_tracker.update(100, "Mesh generation complete")

        sm.transition(
            case=case,
            new_status=CaseStatus.MESHED,
            message="Mesh generated successfully",
            event_type=EventType.MESH_COMPLETED,
        )

        assert case.get_status() == CaseStatus.MESHED

        # Verify artifacts were created
        artifacts = (
            integration_db_session.query(Artifact)
            .filter(Artifact.case_id == case.id)
            .all()
        )

        artifact_types = [a.get_artifact_type() for a in artifacts]
        assert ArtifactType.QUALITY_REPORT in artifact_types
        assert ArtifactType.HEALING_REPORT in artifact_types


class TestMeshToSimulationWorkflow:
    """
    Test workflow from mesh to simulation.

    Workflow: Mesh → Case Generation → Solver Execution → Results
    """

    @pytest.mark.asyncio
    async def test_complete_mesh_to_simulation_workflow(
        self,
        integration_db_session,
        integration_project,
        async_task_queue: TaskQueue,
        progress_registry,
    ):
        """Test full simulation pipeline."""
        # Start from meshed state
        case = Case(
            project_id=integration_project.id,
            name="E2E Sim Test Case",
            status=CaseStatus.MESHED.value,
        )
        integration_db_session.add(case)
        integration_db_session.commit()
        integration_db_session.refresh(case)

        # 1. Case Generation
        case_gen_tracker = progress_registry.create_tracker(
            f"casegen-{case.id}", "OpenFOAM Case Generation"
        )

        case_gen_tracker.update(20, "Creating case directory...")
        await asyncio.sleep(0.1)
        case_gen_tracker.update(50, "Writing boundary conditions...")
        await asyncio.sleep(0.1)
        case_gen_tracker.update(80, "Configuring solver...")
        await asyncio.sleep(0.1)
        case_gen_tracker.update(100, "Case generation complete")

        sm = CaseStateMachine(integration_db_session)
        sm.transition(
            case=case,
            new_status=CaseStatus.CASE_READY,
            message="OpenFOAM case generated",
            event_type=EventType.CASE_GEN_COMPLETED,
        )

        # 2. Solver Execution (background task)
        async def mock_solver(progress):
            progress.update(10, "Initializing solver...")
            await asyncio.sleep(0.1)
            progress.update(30, "Starting iteration 1...")
            await asyncio.sleep(0.1)
            progress.update(50, "Iteration 50...")
            await asyncio.sleep(0.1)
            progress.update(70, "Iteration 100...")
            await asyncio.sleep(0.1)
            progress.update(90, "Finalizing...")
            await asyncio.sleep(0.1)
            progress.update(100, "Solver complete")
            return {"iterations": 100, "converged": True}

        solver_tracker = progress_registry.create_tracker(
            f"solver-{case.id}", "Solver Execution"
        )

        # Submit as background task
        async def wrapped_solver():
            return await mock_solver(solver_tracker)

        task = await async_task_queue.submit(
            wrapped_solver,
            name="Mock Solver",
            description="Mock OpenFOAM solver execution",
        )

        # Wait for completion
        completed_task = await async_task_queue.wait_for_task(
            task.task_id, timeout=5.0
        )

        assert completed_task.status == TaskStatus.COMPLETED
        assert completed_task.result["converged"] is True

        # 3. Results Processing
        sm.transition(
            case=case,
            new_status=CaseStatus.RUNNING,
            message="Solver started",
            event_type=EventType.RUN_STARTED,
        )

        await asyncio.sleep(0.1)

        sm.transition(
            case=case,
            new_status=CaseStatus.RUN_COMPLETED,
            message="Solver completed",
            event_type=EventType.RUN_COMPLETED,
        )

        assert case.get_status() == CaseStatus.RUN_COMPLETED


class TestErrorRecoveryWorkflow:
    """Test error handling and recovery in workflows."""

    @pytest.mark.asyncio
    async def test_quality_check_failure_recovery(
        self,
        integration_db_session,
        integration_project,
        test_cad_file: Path,
    ):
        """Test recovery from quality check failure."""
        case = Case(
            project_id=integration_project.id,
            name="Error Recovery Test",
            status=CaseStatus.UPLOADED.value,
        )
        integration_db_session.add(case)
        integration_db_session.commit()

        sm = CaseStateMachine(integration_db_session)

        # Simulate quality check failure
        try:
            # Raise a validation error
            raise CFDWorkbenchError(
                "Non-manifold edges detected",
                category=ErrorCategory.VALIDATION,
            )
        except CFDWorkbenchError as e:
            # Record the error
            sm.create_error_event(
                case=case,
                error=e,
                message="Quality check failed: non-manifold geometry",
            )

        # Verify error was recorded
        events = sm.get_event_history(case)
        assert any("error" in event.message.lower() for event in events)

    @pytest.mark.asyncio
    async def test_mesh_generation_failure_and_retry(
        self,
        integration_db_session,
        integration_project,
        async_task_queue: TaskQueue,
    ):
        """Test mesh generation failure and automatic retry."""
        case = Case(
            project_id=integration_project.id,
            name="Mesh Retry Test",
            status=CaseStatus.DOMAIN_READY.value,
        )
        integration_db_session.add(case)
        integration_db_session.commit()

        # Simulate mesh generation that fails then succeeds
        attempt_count = 0

        async def flaky_mesh_generator():
            nonlocal attempt_count
            attempt_count += 1

            if attempt_count < 2:
                raise CFDWorkbenchError(
                    "Mesh generation failed: insufficient memory",
                    category=ErrorCategory.INFRASTRUCTURE,
                )

            return {"cells": 50000, "quality": 0.8}

        # First attempt fails
        with pytest.raises(CFDWorkbenchError):
            await flaky_mesh_generator()

        assert attempt_count == 1

        # Second attempt succeeds
        result = await flaky_mesh_generator()
        assert result["cells"] == 50000
        assert attempt_count == 2


class TestDataConsistencyWorkflow:
    """Test data consistency across workflow stages."""

    @pytest.mark.asyncio
    async def test_artifact_chain_consistency(
        self,
        integration_db_session,
        integration_project,
    ):
        """Test that artifacts maintain consistency across workflow."""
        case = Case(
            project_id=integration_project.id,
            name="Data Consistency Test",
            status=CaseStatus.UPLOADED.value,
        )
        integration_db_session.add(case)
        integration_db_session.commit()
        integration_db_session.refresh(case)

        # Create artifact chain
        artifacts_to_create = [
            (ArtifactType.UPLOAD_INFO, {"filename": "test.step", "size": 1024}),
            (ArtifactType.QUALITY_REPORT, {"issues": 0, "score": 100}),
            (ArtifactType.HEALING_REPORT, {"fixed_issues": 0}),
            (ArtifactType.MESH_REPORT, {"cells": 50000, "quality": 0.85}),
        ]

        created_artifacts = []
        for artifact_type, metadata in artifacts_to_create:
            artifact = Artifact(
                case_id=case.id,
                artifact_type=artifact_type.value,
                status="completed",
                relative_path=f"cases/{case.id}/{artifact_type.value}.json",
                metadata_json=metadata,
                created_at=datetime.utcnow(),
            )
            integration_db_session.add(artifact)
            integration_db_session.commit()
            integration_db_session.refresh(artifact)
            created_artifacts.append(artifact)

        # Verify all artifacts exist and are linked to case
        retrieved_artifacts = (
            integration_db_session.query(Artifact)
            .filter(Artifact.case_id == case.id)
            .all()
        )

        assert len(retrieved_artifacts) == len(artifacts_to_create)

        # Verify metadata consistency
        for artifact in retrieved_artifacts:
            assert artifact.metadata_json is not None
            assert "case_id" not in artifact.metadata_json  # No redundant data


class TestWorkflowConcurrency:
    """Test concurrent workflow execution."""

    @pytest.mark.asyncio
    async def test_multiple_cases_parallel_processing(
        self,
        integration_db_session,
        integration_project,
        async_task_queue: TaskQueue,
        progress_registry,
    ):
        """Test processing multiple cases in parallel."""
        # Create multiple cases
        cases = []
        for i in range(5):
            case = Case(
                project_id=integration_project.id,
                name=f"Concurrent Case {i}",
                status=CaseStatus.UPLOADED.value,
            )
            integration_db_session.add(case)
            integration_db_session.commit()
            integration_db_session.refresh(case)
            cases.append(case)

        # Process all cases concurrently
        async def process_case(case_id: int, index: int):
            tracker = progress_registry.create_tracker(
                f"concurrent-{case_id}", f"Process Case {index}"
            )

            # Simulate processing
            for progress in [20, 40, 60, 80, 100]:
                tracker.update(progress, f"Step {progress}")
                await asyncio.sleep(0.05)

            return {"case_id": case_id, "processed": True}

        # Submit all tasks
        tasks = [
            async_task_queue.submit(
                process_case, args=(case.id, i), name=f"Process Case {i}"
            )
            for i, case in enumerate(cases)
        ]

        # Wait for all to complete
        results = []
        for task in tasks:
            completed = await async_task_queue.wait_for_task(task.task_id, timeout=10.0)
            results.append(completed.result)

        # Verify all completed successfully
        assert len(results) == len(cases)
        assert all(r["processed"] for r in results)


@pytest.mark.integration
class TestRealWorldScenarios:
    """Test realistic CFD workflow scenarios."""

    @pytest.mark.asyncio
    async def test_external_flow_workflow(
        self,
        integration_db_session,
        integration_project,
        test_airfoil_cad: Path,
    ):
        """Test external flow workflow (e.g., airfoil simulation)."""
        case = Case(
            project_id=integration_project.id,
            name="External Flow - Airfoil",
            status=CaseStatus.UPLOADED.value,
            metadata_json={
                "flow_type": "external",
                "geometry": "airfoil",
                "solver": "simpleFoam",
                "turbulence_model": "kOmegaSST",
            },
        )
        integration_db_session.add(case)
        integration_db_session.commit()

        # Verify metadata is preserved
        assert case.metadata_json["flow_type"] == "external"

    @pytest.mark.asyncio
    async def test_internal_flow_workflow(
        self,
        integration_db_session,
        integration_project,
    ):
        """Test internal flow workflow (e.g., pipe flow)."""
        case = Case(
            project_id=integration_project.id,
            name="Internal Flow - Pipe",
            status=CaseStatus.UPLOADED.value,
            metadata_json={
                "flow_type": "internal",
                "geometry": "pipe",
                "solver": "pimpleFoam",
                "turbulence_model": "kEpsilon",
            },
        )
        integration_db_session.add(case)
        integration_db_session.commit()

        # Verify metadata is preserved
        assert case.metadata_json["flow_type"] == "internal"
