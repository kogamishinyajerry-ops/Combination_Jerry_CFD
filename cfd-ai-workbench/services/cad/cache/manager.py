"""
CAD 多层缓存管理器

实现高性能的三层缓存系统：
- L1: 内存缓存 (LRU, 1小时 TTL)
- L2: Redis 缓存 (可选, 24小时 TTL)
- L3: 磁盘缓存 (7天 TTL)

专为 CAD 几何处理优化，支持 OpenCASCADE 对象序列化。
"""

from __future__ import annotations

import os
import pickle
import json
import hashlib
import logging
import shutil
import tempfile
from abc import ABC, abstractmethod
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from functools import wraps
from pathlib import Path
from threading import RLock
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Optional,
    Tuple,
    TypeVar,
    Union,
)

# 延迟导入异常类以避免循环依赖
def _get_cad_error():
    from services.cad.exceptions import CADProcessingError
    return CADProcessingError

logger = logging.getLogger(__name__)

T = TypeVar("T")


# =============================================================================
# 枚举和数据类
# =============================================================================


class CacheLevel(Enum):
    """缓存层级"""
    L1_MEMORY = "l1_memory"      # 内存缓存
    L2_REDIS = "l2_redis"        # Redis 缓存
    L3_DISK = "l3_disk"          # 磁盘缓存


@dataclass
class CacheLayerStats:
    """单层缓存统计"""
    level: CacheLevel
    hits: int = 0
    misses: int = 0
    sets: int = 0
    deletes: int = 0
    evictions: int = 0
    size: int = 0
    max_size: int = 0
    enabled: bool = True

    @property
    def hit_rate(self) -> float:
        """缓存命中率"""
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0.0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "level": self.level.value,
            "hits": self.hits,
            "misses": self.misses,
            "sets": self.sets,
            "deletes": self.deletes,
            "evictions": self.evictions,
            "size": self.size,
            "max_size": self.max_size,
            "enabled": self.enabled,
            "hit_rate": f"{self.hit_rate:.2%}",
        }


@dataclass
class CADCacheStats:
    """CAD 缓存综合统计"""
    l1_stats: CacheLayerStats = field(default_factory=lambda: CacheLayerStats(CacheLevel.L1_MEMORY))
    l2_stats: CacheLayerStats = field(default_factory=lambda: CacheLayerStats(CacheLevel.L2_REDIS))
    l3_stats: CacheLayerStats = field(default_factory=lambda: CacheLayerStats(CacheLevel.L3_DISK))

    @property
    def total_hits(self) -> int:
        """总命中次数"""
        return self.l1_stats.hits + self.l2_stats.hits + self.l3_stats.hits

    @property
    def total_misses(self) -> int:
        """总未命中次数"""
        return self.l1_stats.misses + self.l2_stats.misses + self.l3_stats.misses

    @property
    def overall_hit_rate(self) -> float:
        """总体命中率"""
        total = self.total_hits + self.total_misses
        return self.total_hits / total if total > 0 else 0.0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "l1_memory": self.l1_stats.to_dict(),
            "l2_redis": self.l2_stats.to_dict(),
            "l3_disk": self.l3_stats.to_dict(),
            "total_hits": self.total_hits,
            "total_misses": self.total_misses,
            "overall_hit_rate": f"{self.overall_hit_rate:.2%}",
        }


@dataclass
class CacheEntry:
    """缓存条目"""
    key: str
    value: Any
    ttl: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)

    @property
    def is_expired(self) -> bool:
        """检查是否过期"""
        if self.ttl <= 0:
            return False
        return datetime.utcnow() - self.created_at > timedelta(seconds=self.ttl)

    @property
    def age_seconds(self) -> float:
        """获取缓存年龄（秒）"""
        return (datetime.utcnow() - self.created_at).total_seconds()


# =============================================================================
# 缓存后端接口
# =============================================================================


class CacheBackend(ABC):
    """缓存后端抽象接口"""

    @abstractmethod
    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        pass

    @abstractmethod
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """设置缓存值"""
        pass

    @abstractmethod
    def delete(self, key: str) -> bool:
        """删除缓存值"""
        pass

    @abstractmethod
    def exists(self, key: str) -> bool:
        """检查键是否存在"""
        pass

    @abstractmethod
    def clear(self) -> bool:
        """清空缓存"""
        pass

    @abstractmethod
    def get_stats(self) -> CacheLayerStats:
        """获取缓存统计"""
        pass


# =============================================================================
# L1: 内存缓存 (LRU)
# =============================================================================


class InMemoryCache(CacheBackend):
    """
    L1 内存缓存

    使用 LRU 算法的内存缓存实现，适合存储解析结果和中间数据。

    特性:
    - LRU 淘汰策略
    - 线程安全
    - TTL 支持
    """

    def __init__(
        self,
        max_size: int = 1000,
        default_ttl: int = 3600,  # 1小时
    ):
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._max_size = max_size
        self._default_ttl = default_ttl
        self._stats = CacheLayerStats(
            level=CacheLevel.L1_MEMORY,
            max_size=max_size,
        )
        self._lock = RLock()

    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        with self._lock:
            if key not in self._cache:
                self._stats.misses += 1
                return None

            entry = self._cache[key]

            # 检查过期
            if entry.is_expired:
                del self._cache[key]
                self._stats.misses += 1
                self._stats.evictions += 1
                self._stats.size = len(self._cache)
                return None

            # 更新 LRU 顺序
            self._cache.move_to_end(key)
            self._stats.hits += 1

            return entry.value

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """设置缓存值"""
        with self._lock:
            ttl = ttl if ttl is not None else self._default_ttl

            # 检查容量
            if key not in self._cache and len(self._cache) >= self._max_size:
                # LRU 淘汰
                oldest_key = next(iter(self._cache))
                del self._cache[oldest_key]
                self._stats.evictions += 1

            self._cache[key] = CacheEntry(key=key, value=value, ttl=ttl)
            self._cache.move_to_end(key)
            self._stats.sets += 1
            self._stats.size = len(self._cache)

            return True

    def delete(self, key: str) -> bool:
        """删除缓存值"""
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                self._stats.deletes += 1
                self._stats.size = len(self._cache)
                return True
            return False

    def exists(self, key: str) -> bool:
        """检查键是否存在"""
        with self._lock:
            if key not in self._cache:
                return False

            # 检查过期
            if self._cache[key].is_expired:
                del self._cache[key]
                self._stats.size = len(self._cache)
                return False

            return True

    def clear(self) -> bool:
        """清空缓存"""
        with self._lock:
            self._cache.clear()
            self._stats.size = 0
            return True

    def get_stats(self) -> CacheLayerStats:
        """获取缓存统计"""
        with self._lock:
            self._stats.size = len(self._cache)
            return self._stats

    def cleanup_expired(self) -> int:
        """清理过期条目"""
        with self._lock:
            expired_keys = [
                k for k, v in self._cache.items()
                if v.is_expired
            ]
            for key in expired_keys:
                del self._cache[key]
                self._stats.evictions += 1

            self._stats.size = len(self._cache)
            return len(expired_keys)


# =============================================================================
# L2: Redis 缓存 (可选)
# =============================================================================


class RedisCache(CacheBackend):
    """
    L2 Redis 缓存

    使用 Redis 作为分布式缓存后端。如果 Redis 不可用，可以优雅降级到磁盘缓存。

    特性:
    - 分布式缓存共享
    - 持久化支持
    - 自动重连
    """

    def __init__(
        self,
        url: str = "redis://localhost:6379/0",
        default_ttl: int = 86400,  # 24小时
        key_prefix: str = "cad_cache:",
        max_retries: int = 3,
    ):
        self._url = url
        self._default_ttl = default_ttl
        self._key_prefix = key_prefix
        self._max_retries = max_retries
        self._stats = CacheLayerStats(
            level=CacheLevel.L2_REDIS,
            enabled=False,
        )
        self._client = None
        self._available = False

        # 尝试连接 Redis
        self._connect()

    def _connect(self) -> None:
        """尝试连接 Redis"""
        try:
            import redis
            self._client = redis.from_url(
                self._url,
                decode_responses=False,
                socket_timeout=5,
                socket_connect_timeout=5,
            )
            # 测试连接
            self._client.ping()
            self._available = True
            self._stats.enabled = True
            logger.info("Redis 缓存连接成功")
        except Exception as e:
            self._available = False
            self._stats.enabled = False
            self._client = None
            logger.warning(f"Redis 缓存不可用，将降级到磁盘缓存: {e}")

    def _get_key(self, key: str) -> str:
        """获取带前缀的键"""
        return f"{self._key_prefix}{key}"

    def _serialize(self, value: Any) -> bytes:
        """序列化值"""
        try:
            # 尝试 JSON 序列化
            return json.dumps(value).encode()
        except (TypeError, ValueError):
            # 回退到 pickle
            return pickle.dumps(value)

    def _deserialize(self, data: bytes) -> Any:
        """反序列化值"""
        try:
            # 尝试 JSON 反序列化
            return json.loads(data.decode())
        except (json.JSONDecodeError, UnicodeDecodeError):
            # 回退到 pickle
            return pickle.loads(data)

    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        if not self._available:
            self._stats.misses += 1
            return None

        try:
            redis_key = self._get_key(key)
            data = self._client.get(redis_key)

            if data is None:
                self._stats.misses += 1
                return None

            self._stats.hits += 1
            return self._deserialize(data)

        except Exception as e:
            logger.error(f"Redis get error: {e}")
            self._stats.misses += 1
            return None

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """设置缓存值"""
        if not self._available:
            return False

        try:
            redis_key = self._get_key(key)
            ttl = ttl if ttl is not None else self._default_ttl
            data = self._serialize(value)

            if ttl > 0:
                self._client.setex(redis_key, ttl, data)
            else:
                self._client.set(redis_key, data)

            self._stats.sets += 1
            return True

        except Exception as e:
            logger.error(f"Redis set error: {e}")
            return False

    def delete(self, key: str) -> bool:
        """删除缓存值"""
        if not self._available:
            return False

        try:
            redis_key = self._get_key(key)
            result = self._client.delete(redis_key)

            if result > 0:
                self._stats.deletes += 1
                return True
            return False

        except Exception as e:
            logger.error(f"Redis delete error: {e}")
            return False

    def exists(self, key: str) -> bool:
        """检查键是否存在"""
        if not self._available:
            return False

        try:
            redis_key = self._get_key(key)
            return self._client.exists(redis_key) > 0
        except Exception:
            return False

    def clear(self) -> bool:
        """清空缓存"""
        if not self._available:
            return False

        try:
            pattern = f"{self._key_prefix}*"
            keys = []
            for key in self._client.scan_iter(match=pattern):
                keys.append(key)

            if keys:
                self._client.delete(*keys)

            return True
        except Exception as e:
            logger.error(f"Redis clear error: {e}")
            return False

    def get_stats(self) -> CacheLayerStats:
        """获取缓存统计"""
        if self._available and self._client:
            try:
                info = self._client.info("stats")
                self._stats.size = info.get("keyspace_hits", 0) + info.get("keyspace_misses", 0)
            except Exception:
                pass
        return self._stats

    @property
    def is_available(self) -> bool:
        """检查 Redis 是否可用"""
        return self._available


# =============================================================================
# L3: 磁盘缓存
# =============================================================================


class DiskCache(CacheBackend):
    """
    L3 磁盘缓存

    使用本地文件系统存储大型对象，如修复后的几何体。

    特性:
    - 支持 OpenCASCADE 对象 (BREP 格式)
    - LRU 空间管理
    - 自动清理过期文件
    """

    def __init__(
        self,
        cache_dir: Optional[Union[str, Path]] = None,
        default_ttl: int = 604800,  # 7天
        max_size_mb: int = 1024,  # 1GB
    ):
        if cache_dir is None:
            # 默认缓存目录
            cache_dir = Path.cwd() / "cache" / "cad"
        else:
            cache_dir = Path(cache_dir)

        self._cache_dir = Path(cache_dir)
        self._default_ttl = default_ttl
        self._max_size_bytes = max_size_mb * 1024 * 1024
        self._stats = CacheLayerStats(
            level=CacheLevel.L3_DISK,
            max_size=max_size_mb * 1024 * 1024,
        )
        self._lock = RLock()

        # 创建缓存目录
        self._cache_dir.mkdir(parents=True, exist_ok=True)

        # 元数据存储
        self._meta_file = self._cache_dir / ".metadata.json"
        self._metadata: Dict[str, Dict[str, Any]] = {}
        self._load_metadata()

        # 初始化时清理过期文件
        self._cleanup_expired()

    def _get_file_path(self, key: str) -> Path:
        """获取缓存文件路径"""
        # 使用哈希避免文件名过长或包含非法字符
        key_hash = hashlib.sha256(key.encode()).hexdigest()
        # 使用前两层作为子目录，避免单个目录文件过多
        subdir = self._cache_dir / key_hash[:2] / key_hash[2:4]
        subdir.mkdir(parents=True, exist_ok=True)
        return subdir / f"{key_hash[4:]}.cache"

    def _load_metadata(self) -> None:
        """加载元数据"""
        if self._meta_file.exists():
            try:
                with open(self._meta_file, "r", encoding="utf-8") as f:
                    self._metadata = json.load(f)
            except Exception as e:
                logger.warning(f"加载缓存元数据失败: {e}")
                self._metadata = {}
        else:
            self._metadata = {}

    def _save_metadata(self) -> None:
        """保存元数据"""
        try:
            with open(self._meta_file, "w", encoding="utf-8") as f:
                json.dump(self._metadata, f, indent=2)
        except Exception as e:
            logger.error(f"保存缓存元数据失败: {e}")

    def _cleanup_expired(self) -> int:
        """清理过期文件"""
        count = 0
        now = datetime.utcnow()

        with self._lock:
            expired_keys = []
            for key, meta in self._metadata.items():
                created_at = datetime.fromisoformat(meta.get("created_at", ""))
                ttl = meta.get("ttl", self._default_ttl)

                if ttl > 0 and (now - created_at) > timedelta(seconds=ttl):
                    expired_keys.append(key)

            for key in expired_keys:
                self._delete_file(key)
                count += 1

        return count

    def _cleanup_lru(self, required_bytes: int) -> None:
        """LRU 清理以释放空间"""
        if not self._metadata:
            return

        with self._lock:
            # 按访问时间排序
            sorted_keys = sorted(
                self._metadata.keys(),
                key=lambda k: self._metadata[k].get("last_accessed", "")
            )

            freed_bytes = 0
            for key in sorted_keys:
                file_size = self._metadata[key].get("size", 0)
                self._delete_file(key)
                freed_bytes += file_size
                self._stats.evictions += 1

                if freed_bytes >= required_bytes:
                    break

    def _delete_file(self, key: str) -> bool:
        """删除缓存文件"""
        try:
            file_path = self._get_file_path(key)
            if file_path.exists():
                file_path.unlink()

                # 清理空目录
                parent = file_path.parent
                if parent.is_dir() and not any(parent.iterdir()):
                    parent.rmdir()
                    grandparent = parent.parent
                    if grandparent.is_dir() and not any(grandparent.iterdir()):
                        grandparent.rmdir()

            if key in self._metadata:
                del self._metadata[key]

            return True
        except Exception as e:
            logger.error(f"删除缓存文件失败: {e}")
            return False

    def _get_current_size(self) -> int:
        """获取当前缓存大小"""
        return sum(m.get("size", 0) for m in self._metadata.values())

    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        with self._lock:
            if key not in self._metadata:
                self._stats.misses += 1
                return None

            meta = self._metadata[key]

            # 检查过期
            created_at = datetime.fromisoformat(meta.get("created_at", ""))
            ttl = meta.get("ttl", self._default_ttl)
            if ttl > 0 and (datetime.utcnow() - created_at) > timedelta(seconds=ttl):
                self._delete_file(key)
                self._stats.misses += 1
                self._stats.size = self._get_current_size()
                return None

            # 读取文件
            file_path = self._get_file_path(key)
            if not file_path.exists():
                del self._metadata[key]
                self._stats.misses += 1
                return None

            try:
                with open(file_path, "rb") as f:
                    value = pickle.load(f)

                # 更新访问时间
                self._metadata[key]["last_accessed"] = datetime.utcnow().isoformat()
                self._save_metadata()

                self._stats.hits += 1
                return value

            except Exception as e:
                logger.error(f"读取缓存文件失败: {e}")
                self._stats.misses += 1
                return None

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """设置缓存值"""
        with self._lock:
            ttl = ttl if ttl is not None else self._default_ttl
            file_path = self._get_file_path(key)

            # 序列化值
            try:
                # 使用临时文件确保原子性
                with tempfile.NamedTemporaryFile(
                    mode="wb",
                    dir=file_path.parent,
                    delete=False,
                ) as tmp_file:
                    pickle.dump(value, tmp_file)
                    tmp_size = tmp_file.tell()

                # 检查空间
                current_size = self._get_current_size()
                if current_size + tmp_size > self._max_size_bytes:
                    required = tmp_size - (self._max_size_bytes - current_size)
                    self._cleanup_lru(required)

                # 移动临时文件到目标位置
                import os
                os.replace(tmp_file.name, file_path)

                # 更新元数据
                now = datetime.utcnow()
                self._metadata[key] = {
                    "created_at": now.isoformat(),
                    "last_accessed": now.isoformat(),
                    "ttl": ttl,
                    "size": tmp_size,
                }
                self._save_metadata()

                self._stats.sets += 1
                self._stats.size = self._get_current_size()
                return True

            except Exception as e:
                logger.error(f"写入缓存文件失败: {e}")
                # 清理临时文件
                if "tmp_file" in locals():
                    try:
                        os.unlink(tmp_file.name)
                    except Exception:
                        pass
                return False

    def delete(self, key: str) -> bool:
        """删除缓存值"""
        with self._lock:
            if key in self._metadata:
                if self._delete_file(key):
                    self._stats.deletes += 1
                    self._stats.size = self._get_current_size()
                    self._save_metadata()
                    return True
            return False

    def exists(self, key: str) -> bool:
        """检查键是否存在"""
        with self._lock:
            if key not in self._metadata:
                return False

            # 检查过期
            meta = self._metadata[key]
            created_at = datetime.fromisoformat(meta.get("created_at", ""))
            ttl = meta.get("ttl", self._default_ttl)
            if ttl > 0 and (datetime.utcnow() - created_at) > timedelta(seconds=ttl):
                self._delete_file(key)
                self._stats.size = self._get_current_size()
                return False

            return True

    def clear(self) -> bool:
        """清空缓存"""
        with self._lock:
            try:
                # 删除所有缓存文件
                for subdir in self._cache_dir.iterdir():
                    if subdir.name == ".metadata.json":
                        continue
                    if subdir.is_dir():
                        shutil.rmtree(subdir)

                self._metadata.clear()
                self._save_metadata()
                self._stats.size = 0
                return True

            except Exception as e:
                logger.error(f"清空磁盘缓存失败: {e}")
                return False

    def get_stats(self) -> CacheLayerStats:
        """获取缓存统计"""
        with self._lock:
            self._stats.size = self._get_current_size()
            return self._stats


# =============================================================================
# 缓存键生成器
# =============================================================================


class CacheKeyGenerator:
    """
    缓存键生成器

    基于文件内容和参数生成稳定、一致的缓存键。
    """

    def __init__(self, prefix: str = "cad"):
        self._prefix = prefix

    def generate_key(
        self,
        file_path: Optional[Union[str, Path]] = None,
        params: Optional[Dict[str, Any]] = None,
        operation: str = "",
    ) -> str:
        """
        生成缓存键

        Args:
            file_path: 文件路径
            params: 参数字典
            operation: 操作名称

        Returns:
            缓存键字符串
        """
        parts = []

        if self._prefix:
            parts.append(self._prefix)

        if operation:
            parts.append(operation)

        if file_path:
            # 基于文件内容生成哈希
            file_hash = self._hash_file(file_path)
            parts.append(file_hash)

        if params:
            # 基于参数生成哈希
            param_hash = self._hash_params(params)
            parts.append(param_hash)

        return ":".join(parts)

    def _hash_file(self, file_path: Union[str, Path]) -> str:
        """计算文件内容哈希"""
        path = Path(file_path)

        if not path.exists():
            # 文件不存在，使用路径哈希
            return hashlib.sha256(str(path).encode()).hexdigest()[:16]

        # 读取文件内容
        try:
            # 对于大文件，只读取部分内容
            MAX_SIZE = 1024 * 1024  # 1MB
            file_size = path.stat().st_size

            sha256 = hashlib.sha256()

            with open(path, "rb") as f:
                if file_size <= MAX_SIZE:
                    sha256.update(f.read())
                else:
                    # 读取文件头部、中间和尾部
                    f.seek(0)
                    sha256.update(f.read(MAX_SIZE // 3))
                    f.seek(file_size // 2)
                    sha256.update(f.read(MAX_SIZE // 3))
                    f.seek(-MAX_SIZE // 3, 2)
                    sha256.update(f.read(MAX_SIZE // 3))

            return sha256.hexdigest()[:16]

        except Exception as e:
            logger.error(f"计算文件哈希失败: {e}")
            # 回退到路径哈希
            return hashlib.sha256(str(path).encode()).hexdigest()[:16]

    def _hash_params(self, params: Dict[str, Any]) -> str:
        """计算参数哈希"""
        try:
            # 规范化参数
            normalized = json.dumps(params, sort_keys=True, default=str)
            return hashlib.sha256(normalized.encode()).hexdigest()[:16]
        except Exception:
            return hashlib.sha256(str(params).encode()).hexdigest()[:16]


# =============================================================================
# CAD 缓存管理器
# =============================================================================


class CADCacheManager:
    """
    CAD 多层缓存管理器

    统一管理三层缓存，实现自动回退和层级间数据同步。

    特性:
    - L1/L2/L3 三层缓存
    - 自动回退机制
    - 缓存穿透保护
    - 统计信息收集
    """

    def __init__(
        self,
        l1_max_size: int = 1000,
        l1_ttl: int = 3600,
        l2_url: str = "redis://localhost:6379/0",
        l2_ttl: int = 86400,
        l3_cache_dir: Optional[Union[str, Path]] = None,
        l3_ttl: int = 604800,
        l3_max_size_mb: int = 1024,
        enable_l2: bool = True,
    ):
        # L1 内存缓存
        self._l1_cache = InMemoryCache(max_size=l1_max_size, default_ttl=l1_ttl)

        # L2 Redis 缓存（可选）
        self._l2_cache: Optional[RedisCache] = None
        if enable_l2:
            self._l2_cache = RedisCache(url=l2_url, default_ttl=l2_ttl)

        # L3 磁盘缓存
        self._l3_cache = DiskCache(
            cache_dir=l3_cache_dir,
            default_ttl=l3_ttl,
            max_size_mb=l3_max_size_mb,
        )

        # 键生成器
        self._key_generator = CacheKeyGenerator()

        logger.info(
            f"CAD 缓存管理器初始化完成: "
            f"L1(内存,{l1_max_size}条), "
            f"L2(Redis,{'启用' if self._l2_cache and self._l2_cache.is_available else '禁用'}), "
            f"L3(磁盘,{l3_max_size_mb}MB)"
        )

    def get(
        self,
        key: str,
        level: Optional[CacheLevel] = None,
    ) -> Optional[Any]:
        """
        从指定层级或自动层级获取缓存

        Args:
            key: 缓存键
            level: 指定层级，None 表示自动层级回退

        Returns:
            缓存值或 None
        """
        # 指定层级
        if level == CacheLevel.L1_MEMORY:
            return self._l1_cache.get(key)
        elif level == CacheLevel.L2_REDIS and self._l2_cache:
            return self._l2_cache.get(key)
        elif level == CacheLevel.L3_DISK:
            return self._l3_cache.get(key)

        # 自动层级回退: L1 -> L2 -> L3
        # 尝试 L1
        value = self._l1_cache.get(key)
        if value is not None:
            return value

        # 尝试 L2
        if self._l2_cache and self._l2_cache.is_available:
            value = self._l2_cache.get(key)
            if value is not None:
                # 回填 L1
                self._l1_cache.set(key, value)
                return value

        # 尝试 L3
        value = self._l3_cache.get(key)
        if value is not None:
            # 回填 L1
            self._l1_cache.set(key, value)
            # 回填 L2
            if self._l2_cache and self._l2_cache.is_available:
                self._l2_cache.set(key, value)
            return value

        return None

    def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
        level: Optional[CacheLevel] = None,
    ) -> bool:
        """
        设置缓存到指定层级或所有层级

        Args:
            key: 缓存键
            value: 缓存值
            ttl: 过期时间（秒）
            level: 指定层级，None 表示设置到所有层级

        Returns:
            是否成功
        """
        success = True

        if level is None or level == CacheLevel.L1_MEMORY:
            if not self._l1_cache.set(key, value, ttl):
                success = False

        if (level is None or level == CacheLevel.L2_REDIS) and self._l2_cache:
            if self._l2_cache.is_available:
                if not self._l2_cache.set(key, value, ttl):
                    success = False

        if level is None or level == CacheLevel.L3_DISK:
            if not self._l3_cache.set(key, value, ttl):
                success = False

        return success

    def invalidate(self, key: str) -> bool:
        """
        使缓存失效（从所有层级删除）

        Args:
            key: 缓存键

        Returns:
            是否成功
        """
        success = True

        if not self._l1_cache.delete(key):
            success = False

        if self._l2_cache and self._l2_cache.is_available:
            if not self._l2_cache.delete(key):
                success = False

        if not self._l3_cache.delete(key):
            success = False

        return success

    def clear(self, level: Optional[CacheLevel] = None) -> bool:
        """
        清空缓存

        Args:
            level: 指定层级，None 表示清空所有层级

        Returns:
            是否成功
        """
        success = True

        if level is None or level == CacheLevel.L1_MEMORY:
            if not self._l1_cache.clear():
                success = False

        if level is None or level == CacheLevel.L2_REDIS:
            if self._l2_cache and self._l2_cache.is_available:
                if not self._l2_cache.clear():
                    success = False

        if level is None or level == CacheLevel.L3_DISK:
            if not self._l3_cache.clear():
                success = False

        return success

    def get_stats(self) -> CADCacheStats:
        """获取所有层级缓存统计"""
        stats = CADCacheStats()
        stats.l1_stats = self._l1_cache.get_stats()

        if self._l2_cache:
            stats.l2_stats = self._l2_cache.get_stats()

        stats.l3_stats = self._l3_cache.get_stats()

        return stats

    def generate_key(
        self,
        file_path: Optional[Union[str, Path]] = None,
        params: Optional[Dict[str, Any]] = None,
        operation: str = "",
    ) -> str:
        """
        生成缓存键

        Args:
            file_path: 文件路径
            params: 参数
            operation: 操作名称

        Returns:
            缓存键
        """
        return self._key_generator.generate_key(file_path, params, operation)

    def get_or_compute(
        self,
        key: str,
        compute_fn: Callable[[], T],
        ttl: Optional[int] = None,
        level: Optional[CacheLevel] = None,
    ) -> T:
        """
        获取缓存值或计算新值

        Args:
            key: 缓存键
            compute_fn: 计算函数
            ttl: 过期时间
            level: 缓存层级

        Returns:
            缓存值或计算结果
        """
        value = self.get(key, level)
        if value is not None:
            return value

        try:
            value = compute_fn()
            self.set(key, value, ttl, level)
            return value
        except Exception as e:
            # 使用延迟导入获取异常类
            CADProcessingError = _get_cad_error()
            raise CADProcessingError(
                message=f"缓存计算失败: {str(e)}",
                details={"key": key, "error": str(e)},
            )

    @property
    def key_generator(self) -> CacheKeyGenerator:
        """获取键生成器"""
        return self._key_generator

    @property
    def l1_cache(self) -> InMemoryCache:
        """获取 L1 缓存"""
        return self._l1_cache

    @property
    def l2_cache(self) -> Optional[RedisCache]:
        """获取 L2 缓存"""
        return self._l2_cache

    @property
    def l3_cache(self) -> DiskCache:
        """获取 L3 缓存"""
        return self._l3_cache


# =============================================================================
# 缓存装饰器
# =============================================================================


def cad_cache(
    operation: str = "",
    ttl: int = 3600,
    level: Optional[CacheLevel] = None,
    key_func: Optional[Callable[..., str]] = None,
):
    """
    CAD 缓存装饰器

    自动缓存函数结果，支持基于文件路径和参数的键生成。

    Args:
        operation: 操作名称，用于生成缓存键
        ttl: 缓存过期时间（秒）
        level: 指定缓存层级
        key_func: 自定义键生成函数

    Usage:
        @cad_cache(operation="parse", ttl=7200)
        def parse_cad_file(file_path: Path, tolerance: float = 1e-6):
            ...

        @cad_cache(key_func=lambda fn, *args, **kw: f"custom:{args[0]}")
        def custom_function(data):
            ...
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache = get_cad_cache_manager()

            # 生成缓存键
            if key_func:
                cache_key = key_func(func, *args, **kwargs)
            else:
                # 默认键生成策略
                # 尝试从参数中提取 file_path
                file_path = None
                params = {}

                # 检查位置参数
                if args:
                    if len(args) > 0:
                        first_arg = args[0]
                        if isinstance(first_arg, (str, Path)):
                            file_path = first_arg
                        else:
                            # 第一个参数不是路径，作为参数处理
                            params["args"] = args

                # 检查关键字参数
                for k, v in kwargs.items():
                    if k == "file_path" and isinstance(v, (str, Path)):
                        file_path = v
                    elif k != "file_path":
                        params[k] = v

                cache_key = cache.generate_key(
                    file_path=file_path,
                    params=params if params else None,
                    operation=operation or func.__name__,
                )

            # 尝试从缓存获取
            value = cache.get(cache_key, level)
            if value is not None:
                return value

            # 执行函数
            try:
                result = func(*args, **kwargs)
                # 缓存结果
                cache.set(cache_key, result, ttl, level)
                return result
            except Exception:
                # 函数执行失败，不缓存
                raise

        return wrapper

    return decorator


# =============================================================================
# 全局实例
# =============================================================================

_cad_cache_manager: Optional[CADCacheManager] = None
_manager_lock = RLock()


def get_cad_cache_manager() -> CADCacheManager:
    """
    获取全局 CAD 缓存管理器实例

    Returns:
        CADCacheManager 实例
    """
    global _cad_cache_manager

    with _manager_lock:
        if _cad_cache_manager is None:
            _cad_cache_manager = CADCacheManager()

        return _cad_cache_manager


def init_cad_cache_manager(
    l1_max_size: int = 1000,
    l1_ttl: int = 3600,
    l2_url: str = "redis://localhost:6379/0",
    l2_ttl: int = 86400,
    l3_cache_dir: Optional[Union[str, Path]] = None,
    l3_ttl: int = 604800,
    l3_max_size_mb: int = 1024,
    enable_l2: bool = True,
) -> CADCacheManager:
    """
    初始化全局 CAD 缓存管理器

    Args:
        l1_max_size: L1 缓存最大条目数
        l1_ttl: L1 缓存默认 TTL（秒）
        l2_url: Redis 连接 URL
        l2_ttl: L2 缓存默认 TTL（秒）
        l3_cache_dir: L3 缓存目录
        l3_ttl: L3 缓存默认 TTL（秒）
        l3_max_size_mb: L3 缓存最大大小（MB）
        enable_l2: 是否启用 L2 缓存

    Returns:
        CADCacheManager 实例
    """
    global _cad_cache_manager

    with _manager_lock:
        _cad_cache_manager = CADCacheManager(
            l1_max_size=l1_max_size,
            l1_ttl=l1_ttl,
            l2_url=l2_url,
            l2_ttl=l2_ttl,
            l3_cache_dir=l3_cache_dir,
            l3_ttl=l3_ttl,
            l3_max_size_mb=l3_max_size_mb,
            enable_l2=enable_l2,
        )

        return _cad_cache_manager
