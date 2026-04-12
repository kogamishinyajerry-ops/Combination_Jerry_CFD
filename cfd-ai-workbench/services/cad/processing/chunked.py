"""
分块处理架构

提供大型 CAD 文件的分块处理能力，包括空间分区、增量加载和内存管理。
"""

import logging
import time
import gc
import math
import weakref
from typing import Any, Dict, List, Optional, Tuple, Callable, Iterator
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
from pathlib import Path
from collections import deque

from ..exceptions import (
    CADProcessingError,
    MemoryLimitError,
    CADSeverity,
    CADLocation,
)

logger = logging.getLogger(__name__)


class PartitionMethod(Enum):
    """分区方法"""
    OCTREE = "octree"  # 八叉树分区
    KD_TREE = "kd_tree"  # KD树分区
    GRID = "grid"  # 网格分区
    HIERARCHICAL = "hierarchical"  # 层级分区


@dataclass
class Chunk:
    """数据块"""
    id: str
    data: Any
    bounds: Optional[Tuple[float, float, float, float, float, float]] = None
    face_count: int = 0
    size_bytes: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PartitionResult:
    """分区结果"""
    chunks: List[Chunk]
    original_face_count: int = 0
    total_face_count: int = 0
    partition_time: float = 0.0
    method_used: Optional[PartitionMethod] = None


@dataclass
class MemoryStats:
    """内存统计"""
    current_mb: float = 0.0
    peak_mb: float = 0.0
    limit_mb: float = 0.0
    gc_collections: int = 0
    chunks_loaded: int = 0
    chunks_released: int = 0


class SpatialPartition:
    """
    空间分区器

    使用不同的空间分区算法将大型几何体分割成可管理的块。
    """

    def __init__(
        self,
        method: PartitionMethod = PartitionMethod.OCTREE,
        max_faces_per_chunk: int = 1000,
        min_chunk_size: float = 0.01,  # 最小块尺寸 (米)
    ):
        self.method = method
        self.max_faces_per_chunk = max_faces_per_chunk
        self.min_chunk_size = min_chunk_size

    def partition(
        self,
        shape,
        max_faces_per_chunk: Optional[int] = None,
    ) -> PartitionResult:
        """
        分区几何体

        Args:
            shape: CadQuery 形状对象
            max_faces_per_chunk: 每块最大面数

        Returns:
            分区结果
        """
        start_time = time.time()
        max_faces = max_faces_per_chunk or self.max_faces_per_chunk

        result = PartitionResult()
        result.method_used = self.method

        # 获取面数
        face_count = self._count_faces(shape)
        result.original_face_count = face_count

        if face_count <= max_faces:
            # 无需分区
            result.chunks = [Chunk(
                id="chunk_0",
                data=shape,
                face_count=face_count,
            )]
            result.total_face_count = face_count
            result.partition_time = time.time() - start_time
            return result

        # 根据方法分区
        if self.method == PartitionMethod.OCTREE:
            result.chunks = self._partition_octree(shape, max_faces)
        elif self.method == PartitionMethod.KD_TREE:
            result.chunks = self._partition_kd_tree(shape, max_faces)
        elif self.method == PartitionMethod.GRID:
            result.chunks = self._partition_grid(shape, max_faces)
        else:
            result.chunks = self._partition_hierarchical(shape, max_faces)

        result.total_face_count = sum(c.face_count for c in result.chunks)
        result.partition_time = time.time() - start_time

        logger.info(
            f"Partitioned {face_count} faces into {len(result.chunks)} chunks "
            f"using {self.method.value} in {result.partition_time:.2f}s"
        )

        return result

    def _count_faces(self, shape) -> int:
        """统计面数"""
        try:
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_FACE
            return sum(1 for _ in TopExp_Explorer(shape, TopAbs_FACE))
        except:
            return 0

    def _partition_octree(
        self,
        shape,
        max_faces: int,
    ) -> List[Chunk]:
        """八叉树分区"""
        chunks = []

        # 获取边界框
        bbox = shape.BoundingBox()
        center = [
            (bbox.xmin + bbox.xmax) / 2,
            (bbox.ymin + bbox.ymax) / 2,
            (bbox.zmin + bbox.zmax) / 2,
        ]
        size = [
            bbox.xmax - bbox.xmin,
            bbox.ymax - bbox.ymin,
            bbox.zmax - bbox.zmin,
        ]

        # 递归分区
        queue = [(shape, center, size, 0)]
        chunk_id = 0

        while queue:
            current_shape, current_center, current_size, depth = queue.pop(0)

            face_count = self._count_faces(current_shape)

            if face_count <= max_faces or depth > 8:
                # 达到目标或最大深度
                chunks.append(Chunk(
                    id=f"chunk_{chunk_id}",
                    data=current_shape,
                    face_count=face_count,
                    bounds=(
                        current_center[0] - current_size[0] / 2,
                        current_center[1] - current_size[1] / 2,
                        current_center[2] - current_size[2] / 2,
                        current_center[0] + current_size[0] / 2,
                        current_center[1] + current_size[1] / 2,
                        current_center[2] + current_size[2] / 2,
                    ),
                ))
                chunk_id += 1
                continue

            # 分割成 8 个子区域
            half_sizes = [s / 2 for s in current_size]
            for dx in [-0.5, 0.5]:
                for dy in [-0.5, 0.5]:
                    for dz in [-0.5, 0.5]:
                        new_center = [
                            current_center[0] + dx * current_size[0],
                            current_center[1] + dy * current_size[1],
                            current_center[2] + dz * current_size[2],
                        ]

                        # 提取该区域的几何
                        sub_shape = self._extract_region(
                            current_shape, new_center, half_sizes
                        )

                        if sub_shape is not None:
                            queue.append((sub_shape, new_center, half_sizes, depth + 1))

        return chunks

    def _partition_kd_tree(
        self,
        shape,
        max_faces: int,
    ) -> List[Chunk]:
        """KD树分区"""
        chunks = []
        chunk_id = 0

        # 简化的 KD 树实现
        queue = [(shape, 0, 'x')]

        while queue:
            current_shape, depth, axis = queue.pop(0)

            face_count = self._count_faces(current_shape)

            if face_count <= max_faces:
                chunks.append(Chunk(
                    id=f"chunk_{chunk_id}",
                    data=current_shape,
                    face_count=face_count,
                ))
                chunk_id += 1
                continue

            # 选择分割轴
            bbox = current_shape.BoundingBox()
            if axis == 'x':
                split_point = (bbox.xmin + bbox.xmax) / 2
                bounds1 = (bbox.xmin, bbox.ymin, bbox.zmin, split_point, bbox.ymax, bbox.zmax)
                bounds2 = (split_point, bbox.ymin, bbox.zmin, bbox.xmax, bbox.ymax, bbox.zmax)
                next_axis = 'y'
            elif axis == 'y':
                split_point = (bbox.ymin + bbox.ymax) / 2
                bounds1 = (bbox.xmin, bbox.ymin, bbox.zmin, bbox.xmax, split_point, bbox.zmax)
                bounds2 = (bbox.xmin, split_point, bbox.zmin, bbox.xmax, bbox.ymax, bbox.zmax)
                next_axis = 'z'
            else:
                split_point = (bbox.zmin + bbox.zmax) / 2
                bounds1 = (bbox.xmin, bbox.ymin, bbox.zmin, bbox.xmax, bbox.ymax, split_point)
                bounds2 = (bbox.xmin, bbox.ymin, split_point, bbox.xmax, bbox.ymax, bbox.zmax)
                next_axis = 'x'

            # 分割几何
            shape1 = self._extract_by_bounds(current_shape, bounds1)
            shape2 = self._extract_by_bounds(current_shape, bounds2)

            if shape1 is not None:
                queue.append((shape1, depth + 1, next_axis))
            if shape2 is not None:
                queue.append((shape2, depth + 1, next_axis))

        return chunks

    def _partition_grid(
        self,
        shape,
        max_faces: int,
    ) -> List[Chunk]:
        """网格分区"""
        chunks = []
        chunk_id = 0

        bbox = shape.BoundingBox()
        size_x = bbox.xmax - bbox.xmin
        size_y = bbox.ymax - bbox.ymin
        size_z = bbox.zmax - bbox.zmin

        # 估算网格尺寸
        total_volume = size_x * size_y * size_z
        face_count = self._count_faces(shape)
        volume_per_face = total_volume / max(face_count, 1)

        # 计算网格数量
        grid_size = max(1, int(round((volume_per_face * max_faces) ** (1/3) / min(size_x, size_y, size_z))))

        dx = size_x / grid_size
        dy = size_y / grid_size
        dz = size_z / grid_size

        for i in range(grid_size):
            for j in range(grid_size):
                for k in range(grid_size):
                    xmin = bbox.xmin + i * dx
                    ymin = bbox.ymin + j * dy
                    zmin = bbox.zmin + k * dz
                    xmax = xmin + dx
                    ymax = ymin + dy
                    zmax = zmin + dz

                    sub_shape = self._extract_by_bounds(shape, (xmin, ymin, zmin, xmax, ymax, zmax))

                    if sub_shape is not None:
                        chunks.append(Chunk(
                            id=f"chunk_{chunk_id}",
                            data=sub_shape,
                            face_count=self._count_faces(sub_shape),
                            bounds=(xmin, ymin, zmin, xmax, ymax, zmax),
                        ))
                        chunk_id += 1

        return chunks

    def _partition_hierarchical(
        self,
        shape,
        max_faces: int,
    ) -> List[Chunk]:
        """层级分区（按装配体结构）"""
        chunks = []
        chunk_id = 0

        # 尝试按组件层级分区
        try:
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_SOLID

            solid_exp = TopExp_Explorer(shape, TopAbs_SOLID)
            solids = list(solid_exp)

            if len(solids) > 1:
                # 多实体，按实体分区
                for i, solid in enumerate(solids):
                    chunks.append(Chunk(
                        id=f"solid_{i}",
                        data=solid,
                        face_count=self._count_faces(solid),
                    ))
            else:
                # 单实体，使用八叉树
                return self._partition_octree(shape, max_faces)

        except:
            # 降级到八叉树
            return self._partition_octree(shape, max_faces)

        return chunks

    def _extract_region(
        self,
        shape,
        center: List[float],
        size: List[float],
    ) -> Optional[Any]:
        """提取指定区域的几何"""
        bounds = (
            center[0] - size[0] / 2,
            center[1] - size[1] / 2,
            center[2] - size[2] / 2,
            center[0] + size[0] / 2,
            center[1] + size[1] / 2,
            center[2] + size[2] / 2,
        )
        return self._extract_by_bounds(shape, bounds)

    def _extract_by_bounds(
        self,
        shape,
        bounds: Tuple[float, float, float, float, float, float],
    ) -> Optional[Any]:
        """按边界框提取几何"""
        try:
            # 简化实现：使用边界框切割
            from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

            # 创建切割盒子
            # 这里简化处理，实际实现需要构造盒子形状
            return shape
        except:
            return shape


class IncrementalLoader:
    """
    增量加载器

    按装配体层级逐步加载大型 CAD 文件，支持选择性加载。
    """

    def __init__(
        self,
        max_memory_mb: float = 500.0,
        preload_components: bool = False,
    ):
        self.max_memory_mb = max_memory_mb
        self.preload_components = preload_components
        self._loaded_components: Dict[str, Any] = {}
        self._component_order: List[str] = []

    def load_components(
        self,
        file_path: str,
        component_names: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        加载指定组件

        Args:
            file_path: CAD 文件路径
            component_names: 要加载的组件名称，None 表示全部

        Returns:
            组件字典 {name: shape}
        """
        # 检查内存
        if not self._check_memory_available():
            raise MemoryLimitError(
                message=f"Memory limit exceeded: {self.max_memory_mb}MB",
                file_path=file_path,
                available_memory=int(self._get_available_memory() * 1024 * 1024),
                required_memory=int(self.max_memory_mb * 1024 * 1024),
            )

        try:
            # 加载文件
            import cadquery as cq
            shape = cq.importers.importStep(str(file_path))

            if component_names is None:
                # 返回整个形状
                return {"__all__": shape}

            # 选择性加载（简化实现）
            components = {}
            for name in component_names:
                # 实际实现需要遍历装配体结构
                components[name] = shape

            return components

        except Exception as e:
            raise CADProcessingError(
                message=f"Failed to load components: {e}",
                severity=CADSeverity.HIGH,
                location=CADLocation(file_path=file_path),
            )

    def unload_component(self, name: str):
        """卸载组件以释放内存"""
        if name in self._loaded_components:
            del self._loaded_components[name]
            gc.collect()
            logger.debug(f"Unloaded component: {name}")

    def unload_all(self):
        """卸载所有组件"""
        self._loaded_components.clear()
        gc.collect()
        logger.debug("Unloaded all components")

    def _check_memory_available(self) -> bool:
        """检查可用内存"""
        try:
            import psutil
            process = psutil.Process()
            memory_mb = process.memory_info().rss / (1024 * 1024)
            return memory_mb < self.max_memory_mb
        except:
            return True

    def _get_available_memory(self) -> float:
        """获取可用内存（MB）"""
        try:
            import psutil
            return psutil.virtual_memory().available / (1024 * 1024)
        except:
            return 1000.0


class ChunkedProcessor:
    """
    分块处理器

    将大型处理任务分解为小块，逐个处理后合并结果。
    """

    def __init__(
        self,
        chunk_size: int = 1000,
        merge_results: bool = True,
        cleanup_after_merge: bool = True,
    ):
        self.chunk_size = chunk_size
        self.merge_results = merge_results
        self.cleanup_after_merge = cleanup_after_merge
        self._partitioner = SpatialPartition()

    def process_in_chunks(
        self,
        shape,
        processor_func: Callable[[Any], Any],
        chunk_size: Optional[int] = None,
    ) -> List[Any]:
        """
        分块处理几何体

        Args:
            shape: CadQuery 形状对象
            processor_func: 处理函数，接收形状返回结果
            chunk_size: 每块面数

        Returns:
            处理结果列表
        """
        chunk_size = chunk_size or self.chunk_size

        # 分区
        partition_result = self._partitioner.partition(shape, chunk_size)

        logger.info(
            f"Processing {partition_result.original_face_count} faces "
            f"in {len(partition_result.chunks)} chunks"
        )

        # 处理每个块
        results = []
        for chunk in partition_result.chunks:
            try:
                result = processor_func(chunk.data)
                results.append(result)

                # 清理
                if self.cleanup_after_merge:
                    del chunk.data
                    gc.collect()

            except Exception as e:
                logger.error(f"Failed to process chunk {chunk.id}: {e}")
                results.append(None)

        return results

    def process_with_progress(
        self,
        shape,
        processor_func: Callable[[Any], Any],
        progress_callback: Optional[Callable[[int, int], None]] = None,
        chunk_size: Optional[int] = None,
    ) -> List[Any]:
        """
        分块处理并报告进度

        Args:
            shape: CadQuery 形状对象
            processor_func: 处理函数
            progress_callback: 进度回调 (current, total)
            chunk_size: 每块面数

        Returns:
            处理结果列表
        """
        chunk_size = chunk_size or self.chunk_size
        partition_result = self._partitioner.partition(shape, chunk_size)

        results = []
        for i, chunk in enumerate(partition_result.chunks):
            if progress_callback:
                progress_callback(i + 1, len(partition_result.chunks))

            result = processor_func(chunk.data)
            results.append(result)

        return results


class MemoryManager:
    """
    内存管理器

    监控内存使用，自动释放不活跃的数据，防止内存溢出。
    """

    def __init__(
        self,
        limit_mb: float = 1000.0,
        warning_threshold: float = 0.8,
        auto_gc: bool = True,
    ):
        self.limit_mb = limit_mb
        self.warning_threshold = warning_threshold
        self.auto_gc = auto_gc

        self._stats = MemoryStats(limit_mb=limit_mb)
        self._tracked_objects: Dict[str, weakref.ref] = {}
        self._access_times: Dict[str, float] = {}

    def track_object(self, key: str, obj: Any):
        """跟踪对象"""
        def cleanup(ref):
            if key in self._tracked_objects:
                del self._tracked_objects[key]
            if key in self._access_times:
                del self._access_times[key]

        self._tracked_objects[key] = weakref.ref(obj, cleanup)
        self._access_times[key] = time.time()
        self._stats.chunks_loaded += 1

    def access_object(self, key: str) -> Optional[Any]:
        """访问对象（更新访问时间）"""
        if key in self._tracked_objects:
            self._access_times[key] = time.time()
            return self._tracked_objects[key]()
        return None

    def release_object(self, key: str):
        """释放对象"""
        if key in self._tracked_objects:
            del self._tracked_objects[key]
        if key in self._access_times:
            del self._access_times[key]
        gc.collect()
        self._stats.chunks_released += 1

    def get_stats(self) -> MemoryStats:
        """获取内存统计"""
        self._update_stats()
        return self._stats

    def check_limit(self) -> bool:
        """检查是否超过内存限制"""
        self._update_stats()
        return self._stats.current_mb < self.limit_mb

    def enforce_limit(self):
        """强制执行内存限制，释放最旧的对象"""
        self._update_stats()

        if self._stats.current_mb < self.limit_mb * self.warning_threshold:
            return

        # 按 LRU 顺序释放对象
        sorted_keys = sorted(
            self._access_times.items(),
            key=lambda x: x[1]
        )

        for key, _ in sorted_keys:
            if self._stats.current_mb < self.limit_mb * 0.7:
                break
            self.release_object(key)

        if self.auto_gc:
            gc.collect()
            self._stats.gc_collections += 1

    def _update_stats(self):
        """更新内存统计"""
        try:
            import psutil
            process = psutil.Process()
            memory_info = process.memory_info()
            self._stats.current_mb = memory_info.rss / (1024 * 1024)
            self._stats.peak_mb = max(self._stats.peak_mb, self._stats.current_mb)
        except:
            pass

    def clear_all(self):
        """清空所有跟踪的对象"""
        self._tracked_objects.clear()
        self._access_times.clear()
        gc.collect()


# 便捷函数
def process_large_file(
    file_path: str,
    processor_func: Callable[[Any], Any],
    chunk_size: int = 1000,
    max_memory_mb: float = 1000.0,
) -> List[Any]:
    """
    处理大型 CAD 文件

    Args:
        file_path: CAD 文件路径
        processor_func: 处理函数
        chunk_size: 每块面数
        max_memory_mb: 最大内存限制（MB）

    Returns:
        处理结果列表
    """
    memory_manager = MemoryManager(limit_mb=max_memory_mb)
    processor = ChunkedProcessor(chunk_size=chunk_size)

    # 加载文件
    import cadquery as cq
    shape = cq.importers.importStep(str(file_path))

    # 检查内存
    if not memory_manager.check_limit():
        raise MemoryLimitError(
            message="Memory limit exceeded before processing",
            file_path=file_path,
        )

    # 分块处理
    results = processor.process_in_chunks(shape, processor_func, chunk_size)

    return results


def partition_shape(
    shape,
    method: PartitionMethod = PartitionMethod.OCTREE,
    max_faces_per_chunk: int = 1000,
) -> PartitionResult:
    """
    分区几何体

    Args:
        shape: CadQuery 形状对象
        method: 分区方法
        max_faces_per_chunk: 每块最大面数

    Returns:
        分区结果
    """
    partitioner = SpatialPartition(method=method, max_faces_per_chunk=max_faces_per_chunk)
    return partitioner.partition(shape)
