"""
CAD 几何并行处理引擎

实现基于多进程的 CAD 几何并行处理，解决 OpenCASCADE 对象不能直接 pickle 的问题。
使用进程池、共享内存和管理器来实现高效的并行计算。

核心特性:
- 基于 ProcessPoolExecutor 的并行执行器
- 避免跨进程传递大型 CAD 对象，改用索引/ID 传递
- 支持面并行分析和组件并行识别
- 批处理处理器支持大任务分批处理
- 完整的超时处理和资源清理机制
"""

import os
import logging
import time
import pickle
import multiprocessing as mp
from multiprocessing import managers, shared_memory
from typing import Any, Dict, List, Optional, Callable, Tuple, TypeVar, Generic
from dataclasses import dataclass, field
from enum import Enum
from concurrent.futures import ProcessPoolExecutor, as_completed, TimeoutError
from functools import partial
from threading import Lock
from abc import ABC, abstractmethod
from contextlib import contextmanager

from ..exceptions import (
    CADProcessingError,
    CADSeverity,
    TimeoutError as CADTimeoutError,
    MemoryLimitError,
)

logger = logging.getLogger(__name__)

# 类型变量
T = TypeVar("T")
R = TypeVar("R")


class ProcessingStrategy(Enum):
    """并行处理策略"""
    PROCESS_POOL = "process_pool"  # 进程池
    THREAD_POOL = "thread_pool"  # 线程池
    HYBRID = "hybrid"  # 混合模式
    SEQUENTIAL = "sequential"  # 顺序执行（回退）


@dataclass
class ParallelResult:
    """
    并行处理结果

    Attributes:
        success: 是否成功
        results: 结果列表
        errors: 错误列表
        total_items: 总项目数
        processed_count: 已处理数量
        failed_count: 失败数量
        execution_time: 执行时间（秒）
        worker_count: 使用的工作进程数
        strategy: 使用的处理策略
    """
    success: bool
    results: List[Any] = field(default_factory=list)
    errors: List[Exception] = field(default_factory=list)
    total_items: int = 0
    processed_count: int = 0
    failed_count: int = 0
    execution_time: float = 0.0
    worker_count: int = 0
    strategy: ProcessingStrategy = ProcessingStrategy.PROCESS_POOL

    @property
    def success_rate(self) -> float:
        """成功率"""
        if self.total_items == 0:
            return 0.0
        return self.processed_count / self.total_items

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "total_items": self.total_items,
            "processed_count": self.processed_count,
            "failed_count": self.failed_count,
            "success_rate": self.success_rate,
            "execution_time": self.execution_time,
            "worker_count": self.worker_count,
            "strategy": self.strategy.value,
            "error_count": len(self.errors),
        }


@dataclass
class BatchProgress:
    """
    批处理进度

    Attributes:
        total_batches: 总批次数
        completed_batches: 已完成批次
        total_items: 总项目数
        processed_items: 已处理项目数
        current_batch: 当前批次号
        start_time: 开始时间
        last_update: 最后更新时间
    """
    total_batches: int
    completed_batches: int = 0
    total_items: int = 0
    processed_items: int = 0
    current_batch: int = 0
    start_time: float = field(default_factory=time.time)
    last_update: float = field(default_factory=time.time)

    @property
    def progress_ratio(self) -> float:
        """进度比例"""
        if self.total_batches == 0:
            return 0.0
        return self.completed_batches / self.total_batches

    @property
    def progress_percent(self) -> float:
        """进度百分比"""
        return self.progress_ratio * 100

    @property
    def elapsed_time(self) -> float:
        """已用时间（秒）"""
        return time.time() - self.start_time

    @property
    def estimated_remaining(self) -> float:
        """预计剩余时间（秒）"""
        if self.completed_batches == 0:
            return 0.0
        elapsed = self.elapsed_time
        rate = self.completed_batches / elapsed
        if rate == 0:
            return 0.0
        return (self.total_batches - self.completed_batches) / rate

    def update(self, batch_num: int, items_processed: int):
        """更新进度"""
        self.completed_batches = batch_num
        self.processed_items = items_processed
        self.current_batch = batch_num
        self.last_update = time.time()


class CADDataManager:
    """
    CAD 数据管理器

    在共享内存中管理 CAD 对象的序列化数据，避免跨进程传递大型对象。
    使用单例模式确保全局唯一性。
    """

    _instance: Optional["CADDataManager"] = None
    _lock = Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, "_initialized"):
            return
        self._initialized = True
        self._data: Dict[str, Any] = {}
        self._lock = Lock()
        self._shared_memory_blocks: Dict[str, shared_memory.SharedMemory] = {}
        self._next_id = 0

    def register_data(self, data: Any, key: Optional[str] = None) -> str:
        """
        注册数据到管理器

        Args:
            data: 要注册的数据（必须可序列化）
            key: 可选的键名，如果不提供则自动生成

        Returns:
            数据的唯一标识符

        Raises:
            CADProcessingError: 如果数据无法序列化
        """
        try:
            # 尝试序列化以验证
            serialized = pickle.dumps(data)
        except (pickle.PicklingError, TypeError) as e:
            raise CADProcessingError(
                message=f"数据无法序列化，无法在进程间传递: {e}",
                severity=CADSeverity.ERROR,
            )

        if key is None:
            key = f"data_{self._next_id}"
            self._next_id += 1

        with self._lock:
            self._data[key] = serialized

        logger.debug(f"Registered data with key: {key}, size: {len(serialized)} bytes")
        return key

    def get_data(self, key: str) -> Any:
        """
        获取数据

        Args:
            key: 数据标识符

        Returns:
            反序列化后的数据

        Raises:
            CADProcessingError: 如果数据不存在或反序列化失败
        """
        with self._lock:
            if key not in self._data:
                raise CADProcessingError(
                    message=f"数据不存在: {key}",
                    severity=CADSeverity.ERROR,
                )
            serialized = self._data[key]

        try:
            return pickle.loads(serialized)
        except (pickle.PicklingError, TypeError) as e:
            raise CADProcessingError(
                message=f"数据反序列化失败: {e}",
                severity=CADSeverity.ERROR,
            )

    def unregister_data(self, key: str) -> bool:
        """
        注销数据

        Args:
            key: 数据标识符

        Returns:
            是否成功注销
        """
        with self._lock:
            if key in self._data:
                del self._data[key]
                logger.debug(f"Unregistered data: {key}")
                return True
            return False

    def clear_all(self):
        """清空所有数据"""
        with self._lock:
            self._data.clear()
            self._cleanup_shared_memory()

    def _cleanup_shared_memory(self):
        """清理共享内存块"""
        for name, block in self._shared_memory_blocks.items():
            try:
                block.close()
                block.unlink()
            except Exception as e:
                logger.warning(f"Failed to cleanup shared memory {name}: {e}")
        self._shared_memory_blocks.clear()


class ParallelExecutor:
    """
    并行执行器

    基于 ProcessPoolExecutor 实现的通用并行执行器。
    支持 Map-Reduce 模式，自动检测 CPU 核心数。

    Attributes:
        max_workers: 最大工作进程数，None 表示自动检测
        timeout: 默认超时时间（秒）
        fallback_to_sequential: 并行失败时是否回退到顺序执行
    """

    def __init__(
        self,
        max_workers: Optional[int] = None,
        timeout: float = 300,
        fallback_to_sequential: bool = True,
    ):
        self.max_workers = max_workers or self._detect_cpu_count()
        self.timeout = timeout
        self.fallback_to_sequential = fallback_to_sequential
        self._executor: Optional[ProcessPoolExecutor] = None

    @staticmethod
    def _detect_cpu_count() -> int:
        """检测可用的 CPU 核心数"""
        try:
            count = os.cpu_count() or 1
            # 保留一个核心给主进程
            return max(1, count - 1)
        except Exception:
            return 1

    @contextmanager
    def _get_executor(self):
        """获取进程池执行器的上下文管理器"""
        executor = ProcessPoolExecutor(max_workers=self.max_workers)
        try:
            yield executor
        finally:
            executor.shutdown(wait=True)

    def parallel_map(
        self,
        func: Callable[[T], R],
        items: List[T],
        timeout: Optional[float] = None,
        chunk_size: Optional[int] = None,
    ) -> ParallelResult:
        """
        并行映射函数到项目列表

        Args:
            func: 要执行的函数
            items: 项目列表
            timeout: 单个任务的超时时间（秒），None 使用默认值
            chunk_size: 分块大小，None 自动计算

        Returns:
            并行处理结果

        Raises:
            CADProcessingError: 如果所有尝试都失败
        """
        start_time = time.time()
        result = ParallelResult(
            success=False,
            total_items=len(items),
            worker_count=self.max_workers,
        )

        if not items:
            result.success = True
            return result

        timeout = timeout or self.timeout

        # 尝试并行执行
        try:
            with self._get_executor() as executor:
                # 提交所有任务
                future_to_item = {}
                for item in items:
                    future = executor.submit(func, item)
                    future_to_item[future] = item

                # 收集结果
                for future in as_completed(future_to_item, timeout=timeout):
                    try:
                        result_item = future.result()
                        result.results.append(result_item)
                        result.processed_count += 1
                    except Exception as e:
                        result.errors.append(e)
                        result.failed_count += 1
                        logger.warning(f"Task failed: {e}")

            result.execution_time = time.time() - start_time
            result.success = result.processed_count > 0

            if not result.success and self.fallback_to_sequential:
                logger.info("Parallel execution failed, falling back to sequential")
                return self._sequential_fallback(func, items, start_time)

            return result

        except (TimeoutError, mp.TimeoutError) as e:
            result.execution_time = time.time() - start_time
            if self.fallback_to_sequential:
                logger.warning(f"Parallel timeout: {e}, falling back to sequential")
                return self._sequential_fallback(func, items, start_time)
            raise CADTimeoutError(
                message=f"并行处理超时: {e}",
                operation="parallel_map",
                timeout_seconds=timeout,
                elapsed_seconds=result.execution_time,
                severity=CADSeverity.ERROR,
            )

        except Exception as e:
            result.execution_time = time.time() - start_time
            if self.fallback_to_sequential:
                logger.warning(f"Parallel execution failed: {e}, falling back to sequential")
                return self._sequential_fallback(func, items, start_time)
            raise CADProcessingError(
                message=f"并行执行失败: {e}",
                severity=CADSeverity.ERROR,
            )

    def parallel_reduce(
        self,
        func: Callable[[T], R],
        items: List[T],
        reduce_func: Callable[[List[R]], Any],
        timeout: Optional[float] = None,
    ) -> Any:
        """
        并行 Map-Reduce 操作

        Args:
            func: 映射函数
            items: 项目列表
            reduce_func: 归约函数
            timeout: 超时时间

        Returns:
            归约后的结果
        """
        map_result = self.parallel_map(func, items, timeout)
        if not map_result.success:
            raise CADProcessingError(
                message="Map-Reduce: 映射阶段失败",
                severity=CADSeverity.ERROR,
            )
        return reduce_func(map_result.results)

    def _sequential_fallback(
        self,
        func: Callable[[T], R],
        items: List[T],
        start_time: float,
    ) -> ParallelResult:
        """
        顺序执行回退

        当并行执行失败时，顺序执行所有任务。
        """
        result = ParallelResult(
            success=False,
            total_items=len(items),
            worker_count=1,
            strategy=ProcessingStrategy.SEQUENTIAL,
        )

        for item in items:
            try:
                result_item = func(item)
                result.results.append(result_item)
                result.processed_count += 1
            except Exception as e:
                result.errors.append(e)
                result.failed_count += 1

        result.execution_time = time.time() - start_time
        result.success = result.processed_count > 0
        return result

    def shutdown(self):
        """关闭执行器"""
        if self._executor is not None:
            self._executor.shutdown(wait=True)
            self._executor = None


class ParallelFaceAnalyzer:
    """
    面并行分析器

    将面分析任务分发到多个进程，避免跨进程传递大型 CAD 对象。
    使用数据索引/ID 传递策略，在各进程中访问共享数据。

    Attributes:
        executor: 并行执行器
        data_manager: CAD 数据管理器
        chunk_size: 每个批次处理的面数
    """

    def __init__(
        self,
        max_workers: Optional[int] = None,
        chunk_size: int = 50,
    ):
        self.executor = ParallelExecutor(max_workers=max_workers)
        self.chunk_size = chunk_size
        self._data_manager = CADDataManager()

    def analyze_faces_parallel(
        self,
        shape,
        analyzer_func: Callable[[Any, int], Dict[str, Any]],
        timeout: float = 300,
    ) -> ParallelResult:
        """
        并行分析面

        Args:
            shape: CadQuery 形状对象
            analyzer_func: 分析函数，接收 (shape_data, face_index) 返回分析结果
            timeout: 超时时间（秒）

        Returns:
            并行处理结果

        注意:
            - shape 对象不会被直接传递到子进程
            - 使用索引和预提取数据的方式避免 pickle 问题
        """
        start_time = time.time()

        try:
            # 提取面索引列表
            face_indices = self._extract_face_indices(shape)

            if not face_indices:
                return ParallelResult(
                    success=True,
                    total_items=0,
                    worker_count=self.executor.max_workers,
                )

            # 将形状数据序列化并存储（用于几何属性查询）
            try:
                shape_key = self._data_manager.register_data({
                    "bounding_box": self._get_bounding_box(shape),
                    "face_count": len(face_indices),
                    "metadata": {
                        "area": self._get_area(shape),
                        "volume": self._get_volume(shape),
                    }
                })
            except Exception as e:
                logger.warning(f"Failed to register shape data, using minimal info: {e}")
                shape_key = self._data_manager.register_data({
                    "face_count": len(face_indices),
                    "bounding_box": None,
                })

            # 创建分块任务
            tasks = self._create_face_chunks(face_indices)

            # 定义并行执行函数
            def process_chunk(chunk_indices: List[int]) -> List[Dict[str, Any]]:
                """处理一个面块"""
                results = []
                for idx in chunk_indices:
                    try:
                        # 这里 analyzer_func 需要能够根据索引访问面
                        # 由于不能直接传递 shape，analyzer_func 应该能够从某种数据源获取
                        result = analyzer_func(shape_key, idx)
                        results.append(result)
                    except Exception as e:
                        logger.warning(f"Face {idx} analysis failed: {e}")
                        results.append({
                            "index": idx,
                            "error": str(e),
                            "success": False,
                        })
                return results

            # 执行并行分析
            result = self.executor.parallel_map(
                lambda chunk: process_chunk(chunk),
                tasks,
                timeout=timeout,
            )

            # 清理数据
            self._data_manager.unregister_data(shape_key)

            # 展平结果
            flattened_results = []
            for chunk_result in result.results:
                if isinstance(chunk_result, list):
                    flattened_results.extend(chunk_result)
                else:
                    flattened_results.append(chunk_result)

            result.results = flattened_results
            result.total_items = len(face_indices)
            result.execution_time = time.time() - start_time

            return result

        except Exception as e:
            logger.error(f"Parallel face analysis failed: {e}")
            raise CADProcessingError(
                message=f"面并行分析失败: {e}",
                severity=CADSeverity.ERROR,
            )

    def _extract_face_indices(self, shape) -> List[int]:
        """提取所有面的索引"""
        try:
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_FACE

            indices = []
            explorer = TopExp_Explorer(shape.wrapped, TopAbs_FACE)
            idx = 0
            while explorer.More():
                indices.append(idx)
                explorer.Next()
                idx += 1
            return indices

        except Exception as e:
            logger.error(f"Failed to extract face indices: {e}")
            return []

    def _get_bounding_box(self, shape) -> Optional[Dict[str, float]]:
        """获取边界框"""
        try:
            bbox = shape.BoundingBox()
            return {
                "xmin": float(bbox.xmin),
                "ymin": float(bbox.ymin),
                "zmin": float(bbox.zmin),
                "xmax": float(bbox.xmax),
                "ymax": float(bbox.ymax),
                "zmax": float(bbox.zmax),
            }
        except Exception:
            return None

    def _get_area(self, shape) -> float:
        """获取表面积"""
        try:
            return float(shape.Area())
        except Exception:
            return 0.0

    def _get_volume(self, shape) -> float:
        """获取体积"""
        try:
            return float(shape.Volume())
        except Exception:
            return 0.0

    def _create_face_chunks(self, face_indices: List[int]) -> List[List[int]]:
        """创建面分块"""
        chunks = []
        for i in range(0, len(face_indices), self.chunk_size):
            chunk = face_indices[i:i + self.chunk_size]
            chunks.append(chunk)
        return chunks


class ParallelComponentRecognizer:
    """
    组件并行识别器

    并行处理多个组件的识别任务，支持结果合并。

    Attributes:
        executor: 并行执行器
        merge_strategy: 结果合并策略
    """

    class MergeStrategy(Enum):
        """合并策略"""
        FIRST = "first"  # 取第一个有效结果
        BEST_CONFIDENCE = "best_confidence"  # 取置信度最高的
        MAJORITY_VOTE = "majority_vote"  # 多数投票
        ALL = "all"  # 保留所有结果

    def __init__(
        self,
        max_workers: Optional[int] = None,
        merge_strategy: MergeStrategy = MergeStrategy.BEST_CONFIDENCE,
    ):
        self.executor = ParallelExecutor(max_workers=max_workers)
        self.merge_strategy = merge_strategy

    def recognize_components_parallel(
        self,
        shapes: List[Any],
        recognizer_func: Callable[[Any], Dict[str, Any]],
        timeout: float = 300,
    ) -> ParallelResult:
        """
        并行识别多个组件

        Args:
            shapes: 形状对象列表
            recognizer_func: 识别函数，接收 shape 返回识别结果
            timeout: 超时时间（秒）

        Returns:
            并行处理结果

        注意:
            - 由于 OpenCASCADE 对象不能 pickle，这里使用形状代理
            - 形状代理包含可以重建形状的信息
        """
        start_time = time.time()

        if not shapes:
            return ParallelResult(
                success=True,
                total_items=0,
                worker_count=self.executor.max_workers,
            )

        # 创建形状代理（包含可序列化的形状信息）
        shape_proxies = []
        for idx, shape in enumerate(shapes):
            proxy = self._create_shape_proxy(shape, idx)
            shape_proxies.append(proxy)

        # 定义识别包装函数
        def recognize_with_proxy(proxy: Dict[str, Any]) -> Dict[str, Any]:
            """使用形状代理进行识别"""
            try:
                return recognizer_func(proxy)
            except Exception as e:
                return {
                    "index": proxy.get("index", -1),
                    "error": str(e),
                    "success": False,
                    "component_type": None,
                }

        # 执行并行识别
        result = self.executor.parallel_map(
            recognize_with_proxy,
            shape_proxies,
            timeout=timeout,
        )

        # 应用合并策略
        if self.merge_strategy != self.MergeStrategy.ALL:
            merged_result = self._merge_results(result.results)
            result.results = [merged_result] if merged_result else []

        result.total_items = len(shapes)
        result.execution_time = time.time() - start_time

        return result

    def _create_shape_proxy(self, shape, index: int) -> Dict[str, Any]:
        """
        创建形状代理

        形状代理包含可以重建或识别形状所需的可序列化信息。
        """
        proxy = {
            "index": index,
            "hash": self._compute_shape_hash(shape),
        }

        try:
            # 添加几何属性
            bbox = shape.BoundingBox()
            proxy["bounding_box"] = {
                "xmin": float(bbox.xmin),
                "ymin": float(bbox.ymin),
                "zmin": float(bbox.zmin),
                "xmax": float(bbox.xmax),
                "ymax": float(bbox.ymax),
                "zmax": float(bbox.zmax),
            }
            proxy["volume"] = float(shape.Volume())
            proxy["area"] = float(shape.Area())
        except Exception as e:
            logger.warning(f"Failed to extract geometry for proxy {index}: {e}")

        # 计算一些统计特征
        try:
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_FACE, TopAbs_EDGE

            face_exp = TopExp_Explorer(shape.wrapped, TopAbs_FACE)
            edge_exp = TopExp_Explorer(shape.wrapped, TopAbs_EDGE)

            proxy["face_count"] = sum(1 for _ in face_exp)
            proxy["edge_count"] = sum(1 for _ in edge_exp)
        except Exception as e:
            logger.debug(f"Failed to count topology for proxy {index}: {e}")

        return proxy

    def _compute_shape_hash(self, shape) -> str:
        """计算形状哈希（用于去重）"""
        try:
            import hashlib
            bbox = shape.BoundingBox()
            data = f"{bbox.xmin}{bbox.xmax}{bbox.ymin}{bbox.ymax}{bbox.zmin}{bbox.zmax}"
            return hashlib.md5(data.encode()).hexdigest()
        except Exception:
            return f"shape_{id(shape)}"

    def _merge_results(self, results: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """
        合并识别结果

        Args:
            results: 识别结果列表

        Returns:
            合并后的结果
        """
        if not results:
            return None

        valid_results = [r for r in results if r.get("success", True)]

        if not valid_results:
            return results[0] if results else None

        if self.merge_strategy == self.MergeStrategy.FIRST:
            return valid_results[0]

        elif self.merge_strategy == self.MergeStrategy.BEST_CONFIDENCE:
            # 取置信度最高的结果
            best = max(
                valid_results,
                key=lambda r: r.get("confidence", 0.0)
            )
            return best

        elif self.merge_strategy == self.MergeStrategy.MAJORITY_VOTE:
            # 多数投票
            from collections import Counter
            component_types = [r.get("component_type") for r in valid_results if r.get("component_type")]
            if component_types:
                most_common = Counter(component_types).most_common(1)[0][0]
                # 找到第一个匹配的结果
                for r in valid_results:
                    if r.get("component_type") == most_common:
                        return r
            return valid_results[0]

        return valid_results[0]


class BatchProcessor:
    """
    批处理处理器

    将大任务分批处理，支持进度跟踪和回调。
    适用于内存受限或需要流式处理的大型 CAD 文件。

    Attributes:
        batch_size: 每批处理的项目数
        max_workers: 最大并行批次数
        timeout_per_batch: 每批的超时时间
        enable_progress_tracking: 是否启用进度跟踪
    """

    def __init__(
        self,
        batch_size: int = 100,
        max_workers: Optional[int] = None,
        timeout_per_batch: float = 60,
        enable_progress_tracking: bool = True,
    ):
        self.batch_size = batch_size
        self.max_workers = max_workers
        self.timeout_per_batch = timeout_per_batch
        self.enable_progress_tracking = enable_progress_tracking
        self._progress: Optional[BatchProgress] = None

    def process_batches(
        self,
        items: List[Any],
        processor_func: Callable[[List[Any]], List[Any]],
        callback: Optional[Callable[[BatchProgress], None]] = None,
    ) -> ParallelResult:
        """
        分批处理项目

        Args:
            items: 要处理的项目列表
            processor_func: 处理函数，接收一批项目，返回处理结果
            callback: 进度回调函数

        Returns:
            并行处理结果
        """
        start_time = time.time()

        if not items:
            return ParallelResult(
                success=True,
                total_items=0,
                worker_count=self.max_workers or 1,
            )

        # 创建批次
        batches = self._create_batches(items)
        total_batches = len(batches)

        # 初始化进度
        if self.enable_progress_tracking:
            self._progress = BatchProgress(
                total_batches=total_batches,
                total_items=len(items),
            )

        result = ParallelResult(
            success=False,
            total_items=len(items),
            worker_count=self.max_workers or 1,
        )

        # 处理批次
        processed_items = 0
        for batch_idx, batch in enumerate(batches, 1):
            batch_start = time.time()

            try:
                batch_results = processor_func(batch)

                result.results.extend(batch_results if isinstance(batch_results, list) else [batch_results])
                result.processed_count += len(batch)
                processed_items += len(batch)

            except Exception as e:
                result.errors.append(e)
                result.failed_count += len(batch)
                logger.error(f"Batch {batch_idx} failed: {e}")

            # 更新进度
            if self._progress:
                self._progress.update(batch_idx, processed_items)
                if callback:
                    try:
                        callback(self._progress)
                    except Exception as e:
                        logger.warning(f"Progress callback failed: {e}")

            # 检查超时
            batch_time = time.time() - batch_start
            if batch_time > self.timeout_per_batch:
                logger.warning(f"Batch {batch_idx} exceeded timeout: {batch_time:.2f}s")

        result.execution_time = time.time() - start_time
        result.success = result.processed_count > 0

        return result

    def process_batches_parallel(
        self,
        items: List[Any],
        processor_func: Callable[[List[Any]], List[Any]],
        callback: Optional[Callable[[BatchProgress], None]] = None,
    ) -> ParallelResult:
        """
        并行分批处理项目

        Args:
            items: 要处理的项目列表
            processor_func: 处理函数
            callback: 进度回调函数

        Returns:
            并行处理结果
        """
        start_time = time.time()

        if not items:
            return ParallelResult(
                success=True,
                total_items=0,
                worker_count=self.max_workers or 1,
            )

        # 创建批次
        batches = self._create_batches(items)
        total_batches = len(batches)

        # 初始化进度
        if self.enable_progress_tracking:
            self._progress = BatchProgress(
                total_batches=total_batches,
                total_items=len(items),
            )

        # 使用并行执行器
        executor = ParallelExecutor(
            max_workers=self.max_workers,
            timeout=self.timeout_per_batch,
        )

        # 定义批次处理包装函数
        def process_batch_with_tracking(batch: List[Any]) -> Tuple[List[Any], int]:
            """处理批次并返回结果和处理的数量"""
            try:
                results = processor_func(batch)
                return results if isinstance(results, list) else [results], len(batch)
            except Exception as e:
                logger.error(f"Batch processing failed: {e}")
                return [], len(batch)

        # 执行并行批处理
        map_result = executor.parallel_map(
            lambda batch: process_batch_with_tracking(batch),
            batches,
            timeout=self.timeout_per_batch * 2,  # 总超时时间
        )

        # 合并结果
        result = ParallelResult(
            success=map_result.success,
            total_items=len(items),
            worker_count=map_result.worker_count,
            errors=map_result.errors,
            execution_time=time.time() - start_time,
        )

        for batch_result, processed_count in map_result.results:
            result.results.extend(batch_result)
            result.processed_count += processed_count

        result.failed_count = result.total_items - result.processed_count

        return result

    def _create_batches(self, items: List[Any]) -> List[List[Any]]:
        """创建批次"""
        batches = []
        for i in range(0, len(items), self.batch_size):
            batch = items[i:i + self.batch_size]
            batches.append(batch)
        return batches

    def get_progress(self) -> Optional[BatchProgress]:
        """获取当前进度"""
        return self._progress

    def reset_progress(self):
        """重置进度"""
        self._progress = None


# =============================================================================
# 工具函数
# =============================================================================

def get_optimal_worker_count(
    task_complexity: str = "medium",
    memory_per_worker_mb: int = 512,
    available_memory_mb: Optional[int] = None,
) -> int:
    """
    计算最优工作进程数

    Args:
        task_complexity: 任务复杂度 ("low", "medium", "high")
        memory_per_worker_mb: 每个工作进程的内存需求（MB）
        available_memory_mb: 可用内存（MB），None 表示自动检测

    Returns:
        推荐的工作进程数
    """
    # 基于 CPU 核心数
    cpu_count = os.cpu_count() or 1

    # 基于复杂度调整
    complexity_factor = {
        "low": 1.0,
        "medium": 0.8,
        "high": 0.5,
    }.get(task_complexity, 0.8)

    base_worker_count = max(1, int(cpu_count * complexity_factor))

    # 如果有内存限制，基于内存计算
    if available_memory_mb:
        memory_limited_workers = max(1, available_memory_mb // memory_per_worker_mb)
        return min(base_worker_count, memory_limited_workers)

    return base_worker_count


def create_parallel_executor(
    task_type: str = "general",
    max_workers: Optional[int] = None,
    auto_detect: bool = True,
) -> ParallelExecutor:
    """
    创建并行执行器的工厂函数

    Args:
        task_type: 任务类型 ("face_analysis", "component_recognition", "general")
        max_workers: 最大工作进程数
        auto_detect: 是否自动检测最优配置

    Returns:
        配置好的并行执行器
    """
    if auto_detect and max_workers is None:
        if task_type == "face_analysis":
            # 面分析通常是 CPU 密集型
            max_workers = get_optimal_worker_count("high")
        elif task_type == "component_recognition":
            # 组件识别可能是中等复杂度
            max_workers = get_optimal_worker_count("medium")
        else:
            max_workers = get_optimal_worker_count("medium")

    return ParallelExecutor(max_workers=max_workers)
