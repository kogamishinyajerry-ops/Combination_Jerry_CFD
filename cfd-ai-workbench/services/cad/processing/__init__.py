"""
CAD 处理模块

提供 CAD 几何的分块处理、并行处理和智能缓存功能。
"""

from .chunked import (
    SpatialPartition,
    IncrementalLoader,
    ChunkedProcessor,
    MemoryManager,
    Chunk,
    PartitionResult,
    PartitionMethod,
    MemoryStats,
    process_large_file,
    partition_shape,
)

from .parallel import (
    ParallelExecutor,
    ParallelFaceAnalyzer,
    ParallelComponentRecognizer,
    BatchProcessor,
    ParallelResult,
    BatchProgress,
    ProcessingStrategy,
)

__all__ = [
    # Chunked processing
    "SpatialPartition",
    "IncrementalLoader",
    "ChunkedProcessor",
    "MemoryManager",
    "Chunk",
    "PartitionResult",
    "PartitionMethod",
    "MemoryStats",
    "process_large_file",
    "partition_shape",
    # Parallel processing
    "ParallelExecutor",
    "ParallelFaceAnalyzer",
    "ParallelComponentRecognizer",
    "BatchProcessor",
    "ParallelResult",
    "BatchProgress",
    "ProcessingStrategy",
]
