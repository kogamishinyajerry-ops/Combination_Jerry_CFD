"""
基准测试与对比 - 数据库存储版本

使用 SQLAlchemy 替代内存存储。
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

from sqlalchemy.orm import Session
from sqlalchemy import or_

from core.domain.models import BenchmarkResult
from core.benchmark.comparison import (
    ResultComparator,
    ComparisonMetric,
    ComparisonResult,
    BenchmarkData,
    BenchmarkSuite,
)

logger = logging.getLogger(__name__)


def _db_to_benchmark_result(db_result: BenchmarkResult):
    """将数据库模型转换为 CaseResult"""
    from core.benchmark.comparison import CaseResult
    return CaseResult(
        case_id=db_result.case_id,
        case_name=db_result.case_name,
        parameters=db_result.parameters or {},
        outputs=db_result.outputs or {},
        execution_time=db_result.execution_time or 0.0,
        mesh_info=db_result.mesh_info or {},
        solver_info=db_result.solver_info or {},
        status=db_result.status,
    )


def _benchmark_result_to_db(case_result, status: str = "completed"):
    """将 CaseResult 转换为数据库模型"""
    return BenchmarkResult(
        case_id=case_result.case_id,
        case_name=case_result.case_name,
        parameters=case_result.parameters,
        outputs=case_result.outputs,
        execution_time=case_result.execution_time,
        mesh_info=case_result.mesh_info,
        solver_info=case_result.solver_info,
        status=status,
    )


class DatabaseResultComparator(ResultComparator):
    """
    数据库版本的结果对比器

    使用数据库存储结果而非内存。
    """

    def __init__(self, session: Session):
        super().__init__()
        self.session = session

    def add_result(self, result) -> None:
        """添加结果到数据库"""
        db_result = self.session.query(BenchmarkResult).filter(
            BenchmarkResult.case_id == result.case_id
        ).first()

        if db_result:
            # 更新
            db_result.case_name = result.case_name
            db_result.parameters = result.parameters
            db_result.outputs = result.outputs
            db_result.execution_time = result.execution_time
            db_result.mesh_info = result.mesh_info
            db_result.solver_info = result.solver_info
            db_result.status = result.status
        else:
            # 创建新记录
            db_result = _benchmark_result_to_db(result)
            self.session.add(db_result)

        self.session.flush()

        # 同时添加到内存 (用于比较)
        if result.case_id not in self.results:
            super().add_result(result)

    def get_result(self, case_id: str):
        """从数据库获取结果"""
        db_result = self.session.query(BenchmarkResult).filter(
            BenchmarkResult.case_id == case_id
        ).first()

        if not db_result:
            return None

        return _db_to_benchmark_result(db_result)

    def list_results(self, limit: int = 100) -> List:
        """列出所有结果"""
        db_results = self.session.query(BenchmarkResult).order_by(
            BenchmarkResult.created_at.desc()
        ).limit(limit).all()

        return [_db_to_benchmark_result(r) for r in db_results]

    def delete_result(self, case_id: str) -> bool:
        """删除结果"""
        db_result = self.session.query(BenchmarkResult).filter(
            BenchmarkResult.case_id == case_id
        ).first()

        if not db_result:
            return False

        self.session.delete(db_result)

        # 从内存中移除
        if case_id in self.results:
            del self.results[case_id]

        return True

    def search(
        self,
        query: str,
        limit: int = 20,
    ) -> List:
        """搜索结果"""
        query_lower = f"%{query.lower()}%"

        db_results = self.session.query(BenchmarkResult).filter(
            or_(
                BenchmarkResult.case_name.ilike(query_lower),
                BenchmarkResult.case_id.ilike(query_lower),
            )
        ).limit(limit).all()

        return [_db_to_benchmark_result(r) for r in db_results]

    def load_all_to_memory(self) -> None:
        """加载所有结果到内存（用于比较操作）"""
        db_results = self.session.query(BenchmarkResult).all()

        for db_result in db_results:
            result = _db_to_benchmark_result(db_result)
            if result.case_id not in self.results:
                super().add_result(result)


class DatabaseBenchmarkSuite(BenchmarkSuite):
    """
    数据库版本的基准测试套件
    """

    def __init__(self, session: Session):
        super().__init__()
        self.session = session


class BenchmarkRepository:
    """
    基准测试仓库

    统一管理基准测试和对比结果的数据库访问。
    """

    def __init__(self, session: Session):
        self.session = session
        self.comparator = DatabaseResultComparator(session)

    def upload_result(
        self,
        case_id: str,
        case_name: str,
        parameters: Dict[str, Any],
        outputs: Dict[str, float],
        execution_time: float = 0.0,
        mesh_info: Dict[str, Any] = None,
        solver_info: Dict[str, Any] = None,
        status: str = "completed",
    ) -> str:
        """上传案例结果"""
        from core.benchmark.comparison import CaseResult

        result = CaseResult(
            case_id=case_id,
            case_name=case_name,
            parameters=parameters,
            outputs=outputs,
            execution_time=execution_time,
            mesh_info=mesh_info or {},
            solver_info=solver_info or {},
            status=status,
        )

        self.comparator.add_result(result)
        return case_id

    def get_result(self, case_id: str):
        """获取案例结果"""
        return self.comparator.get_result(case_id)

    def list_results(self, limit: int = 100, offset: int = 0) -> tuple[int, List]:
        """列出所有案例结果"""
        total = self.session.query(BenchmarkResult).count()
        results = self.comparator.list_results(limit)
        return total, results

    def delete_result(self, case_id: str) -> bool:
        """删除案例结果"""
        return self.comparator.delete_result(case_id)

    def compare(
        self,
        baseline_id: str,
        comparison_ids: List[str],
        metrics: List[str],
    ) -> List[ComparisonResult]:
        """对比案例结果"""
        # 确保加载所有结果到内存
        self.comparator.load_all_to_memory()

        # 转换指标
        metric_enums = [ComparisonMetric(m) for m in metrics]

        return self.comparator.compare(
            baseline_id=baseline_id,
            comparison_ids=comparison_ids,
            metrics=metric_enums,
        )

    def calculate_statistics(self, case_ids: List[str], metric: str) -> Dict[str, Any]:
        """计算统计信息"""
        self.comparator.load_all_to_memory()
        metric_enum = ComparisonMetric(metric)
        return self.comparator.calculate_statistics(case_ids, metric_enum)

    def find_best(
        self,
        case_ids: List[str],
        metric: str,
        target: str = "minimize",
    ) -> Optional[str]:
        """找出最佳案例"""
        self.comparator.load_all_to_memory()
        metric_enum = ComparisonMetric(metric)
        return self.comparator.find_best(case_ids, metric_enum, target)

    def validate_against_benchmark(
        self,
        case_ids: List[str],
        benchmark_name: str,
    ) -> Dict[str, Any]:
        """对照基准验证结果"""
        self.comparator.load_all_to_memory()

        benchmark = self.comparator.get_benchmark(benchmark_name)
        if not benchmark:
            return {"error": f"Benchmark {benchmark_name} not found"}

        return self.comparator.compare_to_benchmark(case_ids, benchmark)

    def search(self, query: str, limit: int = 20) -> List:
        """搜索结果"""
        return self.comparator.search(query, limit)


# 全局仓库实例
_benchmark_repository: Optional[BenchmarkRepository] = None


def get_benchmark_repository() -> BenchmarkRepository:
    """获取全局基准测试仓库"""
    global _benchmark_repository
    if _benchmark_repository is None:
        from core.storage.database import get_db_sync
        session = get_db_sync()
        _benchmark_repository = BenchmarkRepository(session)
    return _benchmark_repository
