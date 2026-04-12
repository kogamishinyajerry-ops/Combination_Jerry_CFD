"""
Performance Benchmark Integration Tests

Tests performance characteristics of core operations.
Provides baseline metrics for regression detection.
"""

import pytest
import pytest_asyncio
import asyncio
import time
import statistics
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Callable
from dataclasses import dataclass, field
from contextlib import contextmanager

from core.domain.models import Case, Artifact
from core.domain.enums import CaseStatus, ArtifactType
from core.orchestrator.state_machine import CaseStateMachine
from core.async_processing.task_queue import TaskQueue, TaskStatus
from core.async_processing.progress_tracker import ProgressRegistry


@dataclass
class BenchmarkResult:
    """Result of a benchmark test."""
    name: str
    iterations: int
    total_time: float
    avg_time: float
    min_time: float
    max_time: float
    median_time: float
    percentile_95: float
    percentile_99: float
    ops_per_second: float

    def __str__(self) -> str:
        return (
            f"{self.name}:\n"
            f"  Iterations: {self.iterations}\n"
            f"  Avg: {self.avg_time*1000:.2f}ms\n"
            f"  Min: {self.min_time*1000:.2f}ms\n"
            f"  Max: {self.max_time*1000:.2f}ms\n"
            f"  Median: {self.median_time*1000:.2f}ms\n"
            f"  95th: {self.percentile_95*1000:.2f}ms\n"
            f"  99th: {self.percentile_99*1000:.2f}ms\n"
            f"  Ops/s: {self.ops_per_second:.2f}"
        )


@dataclass
class PerformanceBaseline:
    """Performance baseline values."""
    name: str
    max_avg_ms: float
    max_p95_ms: float
    min_ops_per_sec: float

    def check(self, result: BenchmarkResult) -> tuple[bool, List[str]]:
        """Check if result meets baseline."""
        issues = []

        if result.avg_time * 1000 > self.max_avg_ms:
            issues.append(f"Average time {result.avg_time*1000:.2f}ms exceeds baseline {self.max_avg_ms}ms")

        if result.percentile_95 * 1000 > self.max_p95_ms:
            issues.append(f"95th percentile {result.percentile_95*1000:.2f}ms exceeds baseline {self.max_p95_ms}ms")

        if result.ops_per_second < self.min_ops_per_sec:
            issues.append(f"Ops/s {result.ops_per_second:.2f} below baseline {self.min_ops_per_sec:.2f}")

        return len(issues) == 0, issues


class BenchmarkRunner:
    """Run performance benchmarks."""

    def __init__(self, warmup_iterations: int = 3):
        self.warmup_iterations = warmup_iterations

    @staticmethod
    def _percentile(data: List[float], p: float) -> float:
        """Calculate percentile of data."""
        if not data:
            return 0.0
        sorted_data = sorted(data)
        index = int(len(sorted_data) * p / 100)
        return sorted_data[min(index, len(sorted_data) - 1)]

    async def run(
        self,
        name: str,
        func: Callable,
        iterations: int = 100,
        *args,
        **kwargs,
    ) -> BenchmarkResult:
        """Run a benchmark."""
        # Warmup
        for _ in range(self.warmup_iterations):
            if asyncio.iscoroutinefunction(func):
                await func(*args, **kwargs)
            else:
                func(*args, **kwargs)

        # Actual benchmark
        times = []
        start_total = time.perf_counter()

        for _ in range(iterations):
            start = time.perf_counter()

            if asyncio.iscoroutinefunction(func):
                await func(*args, **kwargs)
            else:
                func(*args, **kwargs)

            end = time.perf_counter()
            times.append(end - start)

        total_time = time.perf_counter() - start_total

        return BenchmarkResult(
            name=name,
            iterations=iterations,
            total_time=total_time,
            avg_time=statistics.mean(times),
            min_time=min(times),
            max_time=max(times),
            median_time=statistics.median(times),
            percentile_95=self._percentile(times, 95),
            percentile_99=self._percentile(times, 99),
            ops_per_second=iterations / total_time if total_time > 0 else 0,
        )


@pytest.mark.benchmark
@pytest.mark.integration
class TestDatabasePerformance:
    """Database operation performance benchmarks."""

    @pytest.mark.asyncio
    async def benchmark_case_creation(
        self,
        integration_db_session,
        integration_project,
        benchmark_runner: BenchmarkRunner,
    ):
        """Benchmark case creation."""
        async def create_case():
            case = Case(
                project_id=integration_project.id,
                name=f"Benchmark Case {time.time()}",
                status=CaseStatus.UPLOADED.value,
            )
            integration_db_session.add(case)
            integration_db_session.commit()
            integration_db_session.refresh(case)
            return case

        result = await benchmark_runner.run("case_creation", create_case, iterations=50)
        print(f"\n{result}")

        # Check baseline
        baseline = PerformanceBaseline(
            name="case_creation",
            max_avg_ms=50.0,
            max_p95_ms=100.0,
            min_ops_per_sec=10.0,
        )

        passed, issues = baseline.check(result)
        if not passed:
            pytest.fail(f"Performance baseline not met: {issues}")

    @pytest.mark.asyncio
    async def benchmark_case_query(
        self,
        integration_db_session,
        integration_project,
        benchmark_runner: BenchmarkRunner,
    ):
        """Benchmark case queries."""
        # Create some test cases
        for i in range(10):
            case = Case(
                project_id=integration_project.id,
                name=f"Query Test Case {i}",
                status=CaseStatus.UPLOADED.value,
            )
            integration_db_session.add(case)
        integration_db_session.commit()

        async def query_case():
            cases = (
                integration_db_session.query(Case)
                .filter(Case.project_id == integration_project.id)
                .limit(5)
                .all()
            )
            return len(cases)

        result = await benchmark_runner.run("case_query", query_case, iterations=100)
        print(f"\n{result}")

        baseline = PerformanceBaseline(
            name="case_query",
            max_avg_ms=10.0,
            max_p95_ms=20.0,
            min_ops_per_sec=50.0,
        )

        passed, issues = baseline.check(result)
        if not passed:
            pytest.fail(f"Performance baseline not met: {issues}")

    @pytest.mark.asyncio
    async def benchmark_state_transition(
        self,
        integration_db_session,
        integration_project,
        benchmark_runner: BenchmarkRunner,
    ):
        """Benchmark state transitions."""
        case = Case(
            project_id=integration_project.id,
            name="Transition Benchmark Case",
            status=CaseStatus.UPLOADED.value,
        )
        integration_db_session.add(case)
        integration_db_session.commit()
        integration_db_session.refresh(case)

        sm = CaseStateMachine(integration_db_session)

        # Reset status for each iteration
        async def do_transition():
            integration_db_session.refresh(case)
            case.status = CaseStatus.UPLOADED.value

            sm.transition(
                case=case,
                new_status=CaseStatus.CAD_CHECKED,
                message="Benchmark transition",
            )

        result = await benchmark_runner.run("state_transition", do_transition, iterations=50)
        print(f"\n{result}")

        baseline = PerformanceBaseline(
            name="state_transition",
            max_avg_ms=30.0,
            max_p95_ms=60.0,
            min_ops_per_sec=20.0,
        )

        passed, issues = baseline.check(result)
        if not passed:
            pytest.fail(f"Performance baseline not met: {issues}")


@pytest.mark.benchmark
@pytest.mark.integration
class TestAsyncTaskPerformance:
    """Async task performance benchmarks."""

    @pytest.mark.asyncio
    async def benchmark_task_submission(
        self,
        async_task_queue: TaskQueue,
        benchmark_runner: BenchmarkRunner,
    ):
        """Benchmark task submission."""
        async def dummy_task():
            await asyncio.sleep(0.001)
            return "done"

        async def submit_task():
            task = await async_task_queue.submit(dummy_task, name="bench_task")
            return task.task_id

        result = await benchmark_runner.run("task_submission", submit_task, iterations=50)
        print(f"\n{result}")

        baseline = PerformanceBaseline(
            name="task_submission",
            max_avg_ms=20.0,
            max_p95_ms=50.0,
            min_ops_per_sec=30.0,
        )

        passed, issues = baseline.check(result)
        if not passed:
            pytest.fail(f"Performance baseline not met: {issues}")

    @pytest.mark.asyncio
    async def benchmark_task_execution(
        self,
        async_task_queue: TaskQueue,
        benchmark_runner: BenchmarkRunner,
    ):
        """Benchmark task execution throughput."""
        executed = []

        async def quick_task(index: int):
            executed.append(index)
            await asyncio.sleep(0.01)
            return index

        # Submit multiple tasks and measure throughput
        async def run_batch():
            nonlocal executed
            executed = []

            tasks = [
                async_task_queue.submit(quick_task, args=(i,), name=f"batch_task_{i}")
                for i in range(10)
            ]

            for task in tasks:
                await async_task_queue.wait_for_task(task.task_id, timeout=30.0)

            return len(executed)

        result = await benchmark_runner.run("task_execution_batch", run_batch, iterations=10)
        print(f"\n{result}")

        # Should process ~10 tasks per batch
        baseline = PerformanceBaseline(
            name="task_execution_batch",
            max_avg_ms=500.0,  # 10 tasks x 0.01s + overhead
            max_p95_ms=1000.0,
            min_ops_per_sec=1.0,  # 1 batch per second minimum
        )

        passed, issues = baseline.check(result)
        if not passed:
            pytest.fail(f"Performance baseline not met: {issues}")

    @pytest.mark.asyncio
    async def benchmark_progress_tracking(
        self,
        progress_registry,
        benchmark_runner: BenchmarkRunner,
    ):
        """Benchmark progress tracking overhead."""
        async def track_progress():
            tracker = progress_registry.create_tracker(
                f"bench-{time.time()}", "Benchmark Tracker"
            )

            for i in range(10):
                tracker.update(i * 10, f"Step {i}")

            return tracker.progress

        result = await benchmark_runner.run("progress_tracking", track_progress, iterations=100)
        print(f"\n{result}")

        baseline = PerformanceBaseline(
            name="progress_tracking",
            max_avg_ms=5.0,
            max_p95_ms=15.0,
            min_ops_per_sec=100.0,
        )

        passed, issues = baseline.check(result)
        if not passed:
            pytest.fail(f"Performance baseline not met: {issues}")


@pytest.mark.benchmark
@pytest.mark.integration
class TestArtifactPerformance:
    """Artifact operation performance benchmarks."""

    @pytest.mark.asyncio
    async def benchmark_artifact_creation(
        self,
        integration_db_session,
        integration_project,
        benchmark_runner: BenchmarkRunner,
    ):
        """Benchmark artifact creation."""
        case = Case(
            project_id=integration_project.id,
            name="Artifact Benchmark Case",
            status=CaseStatus.UPLOADED.value,
        )
        integration_db_session.add(case)
        integration_db_session.commit()
        integration_db_session.refresh(case)

        async def create_artifact():
            artifact = Artifact(
                case_id=case.id,
                artifact_type=ArtifactType.QUALITY_REPORT.value,
                status="completed",
                relative_path=f"cases/{case.id}/report.json",
                metadata_json={"benchmark": True, "timestamp": time.time()},
                created_at=datetime.utcnow(),
            )
            integration_db_session.add(artifact)
            integration_db_session.commit()
            return artifact

        result = await benchmark_runner.run("artifact_creation", create_artifact, iterations=50)
        print(f"\n{result}")

        baseline = PerformanceBaseline(
            name="artifact_creation",
            max_avg_ms=20.0,
            max_p95_ms=50.0,
            min_ops_per_sec=30.0,
        )

        passed, issues = baseline.check(result)
        if not passed:
            pytest.fail(f"Performance baseline not met: {issues}")


@pytest.mark.benchmark
@pytest.mark.integration
class TestConcurrencyPerformance:
    """Concurrency performance benchmarks."""

    @pytest.mark.asyncio
    async def benchmark_concurrent_case_creation(
        self,
        integration_db_session,
        integration_project,
        benchmark_runner: BenchmarkRunner,
    ):
        """Benchmark concurrent case creation."""
        num_concurrent = 10

        async def create_concurrent_batch():
            async def create_case(index: int):
                case = Case(
                    project_id=integration_project.id,
                    name=f"Concurrent Case {time.time()}_{index}",
                    status=CaseStatus.UPLOADED.value,
                )
                integration_db_session.add(case)
                integration_db_session.commit()
                return case.id

            tasks = [create_case(i) for i in range(num_concurrent)]
            results = await asyncio.gather(*tasks)
            return len(results)

        result = await benchmark_runner.run(
            "concurrent_case_creation",
            create_concurrent_batch,
            iterations=20,
        )
        print(f"\n{result}")

        baseline = PerformanceBaseline(
            name="concurrent_case_creation",
            max_avg_ms=100.0,
            max_p95_ms=200.0,
            min_ops_per_sec=5.0,
        )

        passed, issues = baseline.check(result)
        if not passed:
            pytest.fail(f"Performance baseline not met: {issues}")

    @pytest.mark.asyncio
    async def benchmark_task_queue_throughput(
        self,
        async_task_queue: TaskQueue,
        benchmark_runner: BenchmarkRunner,
    ):
        """Benchmark task queue throughput."""
        completed = []

        async def throughput_task(index: int):
            await asyncio.sleep(0.001)
            completed.append(index)
            return index

        async def run_throughput_test():
            nonlocal completed
            completed = []

            # Submit 100 tasks
            tasks = [
                async_task_queue.submit(
                    throughput_task,
                    args=(i,),
                    name=f"throughput_{i}",
                )
                for i in range(100)
            ]

            # Wait for all to complete
            for task in tasks:
                try:
                    await async_task_queue.wait_for_task(task.task_id, timeout=60.0)
                except Exception:
                    pass

            return len(completed)

        result = await benchmark_runner.run("task_queue_throughput", run_throughput_test, iterations=5)
        print(f"\n{result}")

        baseline = PerformanceBaseline(
            name="task_queue_throughput",
            max_avg_ms=5000.0,  # 100 tasks can take time
            max_p95_ms=10000.0,
            min_ops_per_sec=0.1,
        )

        passed, issues = baseline.check(result)
        if not passed:
            pytest.fail(f"Performance baseline not met: {issues}")


@pytest.mark.benchmark
@pytest.mark.integration
class TestMemoryPerformance:
    """Memory usage benchmarks."""

    @pytest.mark.asyncio
    async def benchmark_memory_leak_detection(
        self,
        integration_db_session,
        integration_project,
    ):
        """Test for memory leaks in repeated operations."""
        try:
            import psutil
            import os
        except ImportError:
            pytest.skip("psutil required for memory benchmarks")

        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Perform many operations
        for i in range(100):
            case = Case(
                project_id=integration_project.id,
                name=f"Memory Test Case {i}",
                status=CaseStatus.UPLOADED.value,
            )
            integration_db_session.add(case)
            integration_db_session.commit()

            # Create artifacts
            for j in range(5):
                artifact = Artifact(
                    case_id=case.id,
                    artifact_type=ArtifactType.QUALITY_REPORT.value,
                    status="completed",
                    relative_path=f"cases/{case.id}/report_{j}.json",
                )
                integration_db_session.add(artifact)
            integration_db_session.commit()

        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_growth = final_memory - initial_memory

        print(f"\nMemory: Initial={initial_memory:.2f}MB, Final={final_memory:.2f}MB, Growth={memory_growth:.2f}MB")

        # Memory growth should be reasonable (< 100MB for 100 cases)
        assert memory_growth < 100, f"Excessive memory growth: {memory_growth:.2f}MB"

    @pytest.mark.asyncio
    async def benchmark_progress_tracker_memory(
        self,
        progress_registry,
    ):
        """Benchmark progress tracker memory usage."""
        try:
            import psutil
            import os
        except ImportError:
            pytest.skip("psutil required for memory benchmarks")

        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Create many trackers with history
        trackers = []
        for i in range(100):
            tracker = progress_registry.create_tracker(
                f"memory_test_{i}", f"Memory Test {i}"
            )

            # Add lots of progress updates
            for j in range(50):
                tracker.update(j * 2, f"Update {j}")

            trackers.append(tracker)

        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_growth = final_memory - initial_memory

        print(f"\nTracker Memory: Initial={initial_memory:.2f}MB, Final={final_memory:.2f}MB, Growth={memory_growth:.2f}MB")

        # Memory growth should be modest (trackers have limited history)
        assert memory_growth < 50, f"Excessive memory growth: {memory_growth:.2f}MB"


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def benchmark_runner() -> BenchmarkRunner:
    """Create a benchmark runner."""
    return BenchmarkRunner(warmup_iterations=3)


@pytest.fixture
def performance_baselines() -> Dict[str, PerformanceBaseline]:
    """Define performance baselines."""
    return {
        "case_creation": PerformanceBaseline(
            name="case_creation",
            max_avg_ms=50.0,
            max_p95_ms=100.0,
            min_ops_per_sec=10.0,
        ),
        "case_query": PerformanceBaseline(
            name="case_query",
            max_avg_ms=10.0,
            max_p95_ms=20.0,
            min_ops_per_sec=50.0,
        ),
        "state_transition": PerformanceBaseline(
            name="state_transition",
            max_avg_ms=30.0,
            max_p95_ms=60.0,
            min_ops_per_sec=20.0,
        ),
        "task_submission": PerformanceBaseline(
            name="task_submission",
            max_avg_ms=20.0,
            max_p95_ms=50.0,
            min_ops_per_sec=30.0,
        ),
        "progress_tracking": PerformanceBaseline(
            name="progress_tracking",
            max_avg_ms=5.0,
            max_p95_ms=15.0,
            min_ops_per_sec=100.0,
        ),
    }
