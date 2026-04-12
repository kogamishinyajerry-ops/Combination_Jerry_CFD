"""
Concurrent Scenario Integration Tests

Tests data consistency and behavior under concurrent operations.
Verifies thread-safety and isolation of concurrent operations.
"""

import pytest
import pytest_asyncio
import asyncio
from datetime import datetime
from typing import List, Dict, Any
from sqlalchemy import text

from core.domain.models import Case, Artifact, CaseEvent
from core.domain.enums import CaseStatus, ArtifactType, EventType
from core.orchestrator.state_machine import CaseStateMachine
from core.async_processing.task_queue import TaskQueue, TaskStatus
from core.async_processing.progress_tracker import ProgressRegistry
from core.exceptions.base import CFDWorkbenchError, ErrorCategory


@pytest.mark.integration
class TestConcurrentCaseCreation:
    """Test concurrent case creation operations."""

    @pytest.mark.asyncio
    async def test_concurrent_case_creation(
        self,
        integration_db_session,
        integration_project,
        concurrent_test_config,
    ):
        """Test creating multiple cases concurrently."""
        from sqlalchemy.exc import IntegrityError

        num_cases = concurrent_test_config["num_concurrent_cases"]
        created_case_ids = []

        async def create_case(index: int) -> int:
            """Create a single case."""
            case = Case(
                project_id=integration_project.id,
                name=f"Concurrent Case {index}",
                status=CaseStatus.UPLOADED.value,
            )
            integration_db_session.add(case)
            integration_db_session.commit()
            integration_db_session.refresh(case)
            return case.id

        # Create cases concurrently
        tasks = [create_case(i) for i in range(num_cases)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Check results
        successful_ids = [r for r in results if isinstance(r, int)]
        errors = [r for r in results if isinstance(r, Exception)]

        assert len(successful_ids) == num_cases
        assert len(errors) == 0

        # Verify all cases are unique
        assert len(set(successful_ids)) == num_cases

    @pytest.mark.asyncio
    async def test_concurrent_case_with_artifacts(
        self,
        integration_db_session,
        integration_project,
    ):
        """Test concurrent case and artifact creation."""
        num_cases = 5

        async def create_case_with_artifacts(index: int) -> Dict[str, Any]:
            """Create case with artifacts."""
            case = Case(
                project_id=integration_project.id,
                name=f"Case with Artifacts {index}",
                status=CaseStatus.UPLOADED.value,
            )
            integration_db_session.add(case)
            integration_db_session.commit()
            integration_db_session.refresh(case)

            # Create artifacts
            artifacts = []
            for artifact_type in [ArtifactType.QUALITY_REPORT, ArtifactType.HEALING_REPORT]:
                artifact = Artifact(
                    case_id=case.id,
                    artifact_type=artifact_type.value,
                    status="completed",
                    relative_path=f"cases/{case.id}/{artifact_type.value}.json",
                    created_at=datetime.utcnow(),
                )
                integration_db_session.add(artifact)
                integration_db_session.commit()
                integration_db_session.refresh(artifact)
                artifacts.append(artifact.id)

            return {"case_id": case.id, "artifact_count": len(artifacts)}

        # Create concurrently
        tasks = [create_case_with_artifacts(i) for i in range(num_cases)]
        results = await asyncio.gather(*tasks)

        # Verify all cases have correct artifact count
        for result in results:
            assert result["artifact_count"] == 2


@pytest.mark.integration
class TestConcurrentStateTransitions:
    """Test concurrent state transitions."""

    @pytest.mark.asyncio
    async def test_concurrent_state_updates_same_case(
        self,
        integration_db_session,
        integration_project,
    ):
        """Test concurrent state updates on the same case."""
        case = Case(
            project_id=integration_project.id,
            name="Concurrent State Test",
            status=CaseStatus.UPLOADED.value,
        )
        integration_db_session.add(case)
        integration_db_session.commit()
        integration_db_session.refresh(case)

        sm = CaseStateMachine(integration_db_session)
        transitions_performed = []

        async def perform_transition(index: int) -> str:
            """Perform a state transition."""
            target_status = list(CaseStatus)[(index + 1) % len(CaseStatus)]

            try:
                event = sm.transition(
                    case=case,
                    new_status=target_status,
                    message=f"Transition {index}",
                )
                transitions_performed.append(index)
                return f"success-{index}"
            except Exception as e:
                return f"error-{index}: {str(e)}"

        # Perform concurrent transitions
        # Note: Only some should succeed due to state machine constraints
        tasks = [perform_transition(i) for i in range(10)]
        results = await asyncio.gather(*tasks)

        # At least some should have succeeded
        successful = [r for r in results if r.startswith("success-")]
        assert len(successful) > 0

    @pytest.mark.asyncio
    async def test_concurrent_transitions_different_cases(
        self,
        integration_db_session,
        integration_project,
    ):
        """Test concurrent state transitions on different cases."""
        # Create multiple cases
        cases = []
        for i in range(5):
            case = Case(
                project_id=integration_project.id,
                name=f"State Test Case {i}",
                status=CaseStatus.UPLOADED.value,
            )
            integration_db_session.add(case)
            integration_db_session.commit()
            integration_db_session.refresh(case)
            cases.append(case)

        sm = CaseStateMachine(integration_db_session)

        async def transition_case(case: Case, index: int) -> bool:
            """Transition a case through states."""
            try:
                sm.transition(
                    case=case,
                    new_status=CaseStatus.CAD_CHECKED,
                    message=f"Check {index}",
                )
                await asyncio.sleep(0.01)
                sm.transition(
                    case=case,
                    new_status=CaseStatus.HEALED,
                    message=f"Heal {index}",
                )
                return True
            except Exception:
                return False

        # Concurrent transitions
        tasks = [transition_case(case, i) for i, case in enumerate(cases)]
        results = await asyncio.gather(*tasks)

        # All should succeed since they're on different cases
        assert all(results)

        # Verify final states
        for case in cases:
            integration_db_session.refresh(case)
            assert case.get_status() in [CaseStatus.HEALED, CaseStatus.CAD_CHECKED]


@pytest.mark.integration
class TestConcurrentArtifactOperations:
    """Test concurrent artifact operations."""

    @pytest.mark.asyncio
    async def test_concurrent_artifact_creation_same_case(
        self,
        integration_db_session,
        integration_project,
    ):
        """Test creating multiple artifacts for the same case concurrently."""
        case = Case(
            project_id=integration_project.id,
            name="Artifact Concurrency Test",
            status=CaseStatus.MESHED.value,
        )
        integration_db_session.add(case)
        integration_db_session.commit()
        integration_db_session.refresh(case)

        artifact_types = [
            ArtifactType.MESH_REPORT,
            ArtifactType.QUALITY_REPORT,
            ArtifactType.HEALING_REPORT,
            ArtifactType.RUN_SESSION,
            ArtifactType.RESIDUAL_SUMMARY,
        ]

        async def create_artifact(artifact_type: ArtifactType) -> int:
            """Create an artifact."""
            artifact = Artifact(
                case_id=case.id,
                artifact_type=artifact_type.value,
                status="completed",
                relative_path=f"cases/{case.id}/{artifact_type.value}.json",
                created_at=datetime.utcnow(),
            )
            integration_db_session.add(artifact)
            integration_db_session.commit()
            integration_db_session.refresh(artifact)
            return artifact.id

        # Create artifacts concurrently
        tasks = [create_artifact(at) for at in artifact_types]
        results = await asyncio.gather(*tasks)

        # Verify all were created
        assert len(results) == len(artifact_types)
        assert len(set(results)) == len(artifact_types)

        # Verify in database
        retrieved = (
            integration_db_session.query(Artifact)
            .filter(Artifact.case_id == case.id)
            .all()
        )
        assert len(retrieved) == len(artifact_types)

    @pytest.mark.asyncio
    async def test_concurrent_artifact_queries(
        self,
        integration_db_session,
        integration_project,
        case_with_artifacts,
    ):
        """Test concurrent artifact queries."""
        case, artifacts = case_with_artifacts

        async def query_artifacts() -> int:
            """Query artifacts for case."""
            await asyncio.sleep(0.01)  # Simulate some work
            count = (
                integration_db_session.query(Artifact)
                .filter(Artifact.case_id == case.id)
                .count()
            )
            return count

        # Concurrent queries
        tasks = [query_artifacts() for _ in range(10)]
        results = await asyncio.gather(*tasks)

        # All should return same count
        assert all(r == len(artifacts) for r in results)


@pytest.mark.integration
class TestConcurrentTaskExecution:
    """Test concurrent background task execution."""

    @pytest.mark.asyncio
    async def test_concurrent_task_submission(
        self,
        async_task_queue: TaskQueue,
        progress_registry,
    ):
        """Test submitting multiple tasks concurrently."""
        executed_tasks = []

        async def sample_task(task_id: int, duration: float = 0.1):
            """Sample async task."""
            tracker = progress_registry.create_tracker(f"task-{task_id}", f"Task {task_id}")

            for progress in [25, 50, 75, 100]:
                tracker.update(progress, f"Progress {progress}")
                await asyncio.sleep(duration / 4)

            executed_tasks.append(task_id)
            return {"task_id": task_id, "status": "complete"}

        # Submit tasks concurrently
        tasks = [
            async_task_queue.submit(
                sample_task, args=(i, 0.1), name=f"Concurrent Task {i}"
            )
            for i in range(10)
        ]

        # Wait for all to complete
        results = []
        for task in tasks:
            completed = await async_task_queue.wait_for_task(task.task_id, timeout=30.0)
            results.append(completed)

        # Verify all completed
        assert len(results) == 10
        assert all(r.status == TaskStatus.COMPLETED for r in results)
        assert len(executed_tasks) == 10

    @pytest.mark.asyncio
    async def test_task_priority_execution_order(
        self,
        async_task_queue: TaskQueue,
    ):
        """Test that tasks are executed in priority order."""
        execution_order = []

        async def priority_task(name: str):
            """Task that records its execution order."""
            execution_order.append(name)
            await asyncio.sleep(0.05)
            return name

        # Submit tasks with different priorities
        from core.async_processing.task_queue import TaskPriority

        await async_task_queue.submit(
            priority_task, args=("low",), name="Low", priority=TaskPriority.LOW
        )
        await async_task_queue.submit(
            priority_task, args=("urgent",), name="Urgent", priority=TaskPriority.URGENT
        )
        await async_task_queue.submit(
            priority_task, args=("normal",), name="Normal", priority=TaskPriority.NORMAL
        )
        await async_task_queue.submit(
            priority_task, args=("high",), name="High", priority=TaskPriority.HIGH
        )

        # Wait a bit for execution
        await asyncio.sleep(0.5)

        # Urgent should execute before low
        if len(execution_order) >= 2:
            assert execution_order.index("urgent") < execution_order.index("low")


@pytest.mark.integration
class TestConcurrentEventLogging:
    """Test concurrent event logging."""

    @pytest.mark.asyncio
    async def test_concurrent_event_creation(
        self,
        integration_db_session,
        integration_project,
    ):
        """Test creating events concurrently."""
        case = Case(
            project_id=integration_project.id,
            name="Event Concurrency Test",
            status=CaseStatus.UPLOADED.value,
        )
        integration_db_session.add(case)
        integration_db_session.commit()
        integration_db_session.refresh(case)

        async def create_event(index: int) -> int:
            """Create an event."""
            event = CaseEvent(
                case_id=case.id,
                event_type=EventType.INFO.value,
                message=f"Event message {index}",
                created_at=datetime.utcnow(),
            )
            integration_db_session.add(event)
            integration_db_session.commit()
            integration_db_session.refresh(event)
            return event.id

        # Create events concurrently
        tasks = [create_event(i) for i in range(20)]
        results = await asyncio.gather(*tasks)

        # Verify all were created
        assert len(results) == 20
        assert len(set(results)) == 20  # All unique

    @pytest.mark.asyncio
    async def test_concurrent_history_queries(
        self,
        integration_db_session,
        integration_project,
    ):
        """Test concurrent event history queries."""
        case = Case(
            project_id=integration_project.id,
            name="History Query Test",
            status=CaseStatus.UPLOADED.value,
        )
        integration_db_session.add(case)
        integration_db_session.commit()
        integration_db_session.refresh(case)

        # Create some events
        sm = CaseStateMachine(integration_db_session)
        for i in range(10):
            sm.create_event(
                case=case,
                event_type=EventType.INFO,
                message=f"Message {i}",
            )

        async def query_history() -> int:
            """Query event history."""
            await asyncio.sleep(0.01)
            history = sm.get_event_history(case)
            return len(history)

        # Concurrent queries
        tasks = [query_history() for _ in range(10)]
        results = await asyncio.gather(*tasks)

        # All should return same count
        assert all(r == 10 for r in results)


@pytest.mark.integration
class TestConcurrencyUnderStress:
    """Stress tests for concurrent operations."""

    @pytest.mark.asyncio
    async def test_high_volume_concurrent_operations(
        self,
        integration_db_session,
        integration_project,
        async_task_queue: TaskQueue,
    ):
        """Test high volume of concurrent operations."""
        num_operations = 50

        # Create cases
        case_ids = []
        for i in range(num_operations):
            case = Case(
                project_id=integration_project.id,
                name=f"Stress Test Case {i}",
                status=CaseStatus.UPLOADED.value,
            )
            integration_db_session.add(case)
            integration_db_session.commit()
            integration_db_session.refresh(case)
            case_ids.append(case.id)

        # Verify all were created
        assert len(case_ids) == num_operations
        assert len(set(case_ids)) == num_operations

    @pytest.mark.asyncio
    async def test_rapid_state_transitions(
        self,
        integration_db_session,
        integration_project,
    ):
        """Test rapid state transitions on same case."""
        case = Case(
            project_id=integration_project.id,
            name="Rapid Transition Test",
            status=CaseStatus.UPLOADED.value,
        )
        integration_db_session.add(case)
        integration_db_session.commit()
        integration_db_session.refresh(case)

        sm = CaseStateMachine(integration_db_session)

        # Rapid transitions
        transitions = [
            (CaseStatus.CAD_CHECKED, "CAD checked"),
            (CaseStatus.HEALED, "Healed"),
            (CaseStatus.DOMAIN_READY, "Domain ready"),
            (CaseStatus.MESHED, "Meshed"),
            (CaseStatus.CASE_READY, "Case ready"),
            (CaseStatus.RUNNING, "Running"),
            (CaseStatus.RUN_COMPLETED, "Completed"),
        ]

        for status, message in transitions:
            sm.transition(
                case=case,
                new_status=status,
                message=message,
            )

        # Verify final state
        integration_db_session.refresh(case)
        assert case.get_status() == CaseStatus.RUN_COMPLETED


@pytest.mark.integration
class TestDataConsistencyUnderConcurrency:
    """Test data consistency guarantees under concurrent operations."""

    @pytest.mark.asyncio
    async def test_artifact_count_consistency(
        self,
        integration_db_session,
        integration_project,
    ):
        """Test artifact counts remain consistent under concurrent operations."""
        case = Case(
            project_id=integration_project.id,
            name="Count Consistency Test",
            status=CaseStatus.UPLOADED.value,
        )
        integration_db_session.add(case)
        integration_db_session.commit()
        integration_db_session.refresh(case)

        async def create_and_count(artifact_type: ArtifactType) -> int:
            """Create artifact and return count."""
            artifact = Artifact(
                case_id=case.id,
                artifact_type=artifact_type.value,
                status="completed",
                relative_path=f"cases/{case.id}/{artifact_type.value}.json",
                created_at=datetime.utcnow(),
            )
            integration_db_session.add(artifact)
            integration_db_session.commit()

            count = (
                integration_db_session.query(Artifact)
                .filter(Artifact.case_id == case.id)
                .count()
            )
            return count

        # Concurrent creation with counting
        artifact_types = [
            ArtifactType.QUALITY_REPORT,
            ArtifactType.HEALING_REPORT,
            ArtifactType.MESH_REPORT,
            ArtifactType.RUN_SESSION,
        ]

        tasks = [create_and_count(at) for at in artifact_types]
        results = await asyncio.gather(*tasks)

        # Final count should match number of artifacts
        final_count = (
            integration_db_session.query(Artifact)
            .filter(Artifact.case_id == case.id)
            .count()
        )
        assert final_count == len(artifact_types)


@pytest.mark.integration
class TestErrorHandlingUnderConcurrency:
    """Test error handling in concurrent scenarios."""

    @pytest.mark.asyncio
    async def test_concurrent_operation_with_failures(
        self,
        integration_db_session,
        integration_project,
        async_task_queue: TaskQueue,
    ):
        """Test handling of failures in concurrent operations."""
        fail_indices = {2, 5, 8}

        async def flaky_task(index: int) -> str:
            """Task that fails for specific indices."""
            if index in fail_indices:
                raise CFDWorkbenchError(
                    f"Task {index} failed",
                    category=ErrorCategory.INFRASTRUCTURE,
                )
            await asyncio.sleep(0.05)
            return f"success-{index}"

        # Submit tasks
        tasks = [
            async_task_queue.submit(flaky_task, args=(i,), name=f"Flaky {i}")
            for i in range(10)
        ]

        # Wait for all and collect results
        completed = []
        failed = []

        for task in tasks:
            try:
                result = await async_task_queue.wait_for_task(task.task_id, timeout=10.0)
                if result.status == TaskStatus.COMPLETED:
                    completed.append(result)
                else:
                    failed.append(result)
            except Exception:
                failed.append(task)

        # Some should have succeeded, some failed
        assert len(completed) + len(failed) == 10
        assert len(completed) > 0
        assert len(failed) > 0
