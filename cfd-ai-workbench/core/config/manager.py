"""
集中配置管理器

提供统一的配置管理、验证、热更新和监控功能。
支持环境变量、配置文件、动态配置等多种配置源。
"""

from __future__ import annotations

import os
import json
import yaml
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable, Union, TypeVar
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
from functools import lru_cache
import threading

from pydantic import BaseModel, Field, validator

logger = logging.getLogger(__name__)


class ConfigSource(Enum):
    """配置来源"""
    ENV = "environment"        # 环境变量
    FILE = "file"              # 配置文件
    DEFAULT = "default"         # 默认值
    RUNTIME = "runtime"         # 运行时动态配置


class ConfigFormat(Enum):
    """配置文件格式"""
    JSON = "json"
    YAML = "yaml"
    ENV = "env"
    INI = "ini"


@dataclass
class ConfigEntry:
    """配置条目"""
    key: str
    value: Any
    source: ConfigSource
    updated_at: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "value": str(self.value) if self.value is not None else None,
            "source": self.source.value,
            "updated_at": self.updated_at.isoformat(),
            "metadata": self.metadata,
        }


class ConfigValidator:
    """配置验证器"""

    @staticmethod
    def validate_database_url(url: str) -> bool:
        """验证数据库 URL"""
        if not url:
            return True  # 空值使用默认
        return url.startswith(("postgresql://", "sqlite:///"))

    @staticmethod
    def validate_redis_url(url: str) -> bool:
        """验证 Redis URL"""
        if not url:
            return True
        return url.startswith("redis://")

    @staticmethod
    def validate_port(port: int) -> bool:
        """验证端口号"""
        return 1 <= port <= 65535

    @staticmethod
    def validate_path(path: str) -> bool:
        """验证路径"""
        try:
            Path(path).expanduser().resolve()
            return True
        except (OSError, RuntimeError):
            return False


class ConfigWatcher:
    """配置文件监听器"""

    def __init__(self, config_path: Path, callback: Callable[[], None]):
        self.config_path = config_path
        self.callback = callback
        self._last_modified = 0
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        """启动监听"""
        if self.config_path.exists():
            self._last_modified = self.config_path.stat().st_mtime

        self._running = True
        self._thread = threading.Thread(target=self._watch, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """停止监听"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=1)

    def _watch(self) -> None:
        """监听文件变化"""
        import time

        while self._running:
            try:
                if self.config_path.exists():
                    current_mtime = self.config_path.stat().st_mtime
                    if current_mtime != self._last_modified:
                        self._last_modified = current_mtime
                        logger.info(f"Configuration file changed: {self.config_path}")
                        self.callback()
            except Exception as e:
                logger.error(f"Error watching config file: {e}")

            time.sleep(1)


class ConfigManager:
    """
    集中配置管理器

    功能：
    - 多源配置加载（环境变量、文件、默认值）
    - 配置验证
    - 配置热更新
    - 配置变更监听
    - 配置导出
    """

    _instance: Optional["ConfigManager"] = None
    _lock = threading.Lock()

    def __new__(cls) -> "ConfigManager":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, "_initialized"):
            return

        self._config: Dict[str, ConfigEntry] = {}
        self._validators: Dict[str, List[Callable]] = {}
        self._watchers: List[ConfigWatcher] = []
        self._change_callbacks: List[Callable[[str, Any, Any], None]] = []
        self._config_paths: List[Path] = []
        self._env_prefix = "CFD_AI_"

        # 加载默认配置
        self._load_defaults()
        self._initialized = True

    def _load_defaults(self) -> None:
        """加载默认配置"""
        defaults = self._get_default_config()
        for key, value in defaults.items():
            self._set_config(key, value, ConfigSource.DEFAULT)

    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            # 应用配置
            "app.name": "CFD-AI Workbench",
            "app.version": "0.2.0",
            "app.debug": False,
            "app.environment": "development",

            # 数据库配置
            "database.url": "",
            "database.pool_size": 5,
            "database.max_overflow": 10,
            "database.pool_timeout": 30,
            "database.pool_recycle": 3600,
            "database.echo": False,

            # Redis 配置
            "redis.url": "redis://localhost:6379/0",
            "redis.result_backend": "redis://localhost:6379/1",
            "redis.default_ttl": 3600,
            "redis.max_connections": 50,

            # API 配置
            "api.host": "127.0.0.1",
            "api.port": 8000,
            "api.prefix": "/api/v1",
            "api.workers": 1,
            "api.timeout": 30,

            # Web UI 配置
            "web.host": "127.0.0.1",
            "web.port": 8501,

            # 文件上传配置
            "upload.max_size_mb": 500,
            "upload.allowed_extensions": ".step,.stp,.iges,.igs,.brep",
            "upload.chunk_size": 8192,

            # 处理配置
            "processing.max_retries": 3,
            "processing.timeout_seconds": 3600,
            "processing.concurrent_tasks": 4,

            # OpenFOAM 配置
            "openfoam.path": "",
            "openfoam.version": "2406",
            "openfoam.docker_image": "openfoam/openfoam-dev:2406",

            # 缓存配置
            "cache.enabled": True,
            "cache.backend": "memory",  # memory, redis
            "cache.default_ttl": 300,
            "cache.max_size": 1000,

            # 日志配置
            "log.level": "INFO",
            "log.format": "json",
            "log.dir": "",

            # 安全配置
            "security.secret_key": "",
            "security.jwt_ttl": 86400,
            "security.max_login_attempts": 5,

            # WebSocket 配置
            "websocket.enabled": True,
            "websocket.heartbeat_interval": 30,
            "websocket.max_connections": 100,

            # 监控配置
            "monitoring.enabled": False,
            "monitoring.metrics_port": 9090,
            "monitoring.health_check_interval": 60,
        }

    def load_from_env(self, prefix: str = "CFD_AI_") -> None:
        """
        从环境变量加载配置

        Args:
            prefix: 环境变量前缀
        """
        self._env_prefix = prefix

        for key, value in os.environ.items():
            if key.startswith(prefix):
                config_key = key[len(prefix):].lower()
                # 转换 __ 为 .
                config_key = config_key.replace("__", ".")

                # 类型转换
                parsed_value = self._parse_env_value(value)
                self._set_config(config_key, parsed_value, ConfigSource.ENV)

        logger.info(f"Loaded configuration from environment (prefix: {prefix})")

    def _parse_env_value(self, value: str) -> Any:
        """解析环境变量值"""
        # 尝试转换为布尔值
        if value.lower() in ("true", "yes", "1", "on"):
            return True
        if value.lower() in ("false", "no", "0", "off"):
            return False

        # 尝试转换为数字
        try:
            if "." in value:
                return float(value)
            return int(value)
        except ValueError:
            pass

        # 尝试解析 JSON
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            pass

        # 返回字符串
        return value

    def load_from_file(
        self,
        path: Union[str, Path],
        format: Optional[ConfigFormat] = None,
        watch: bool = False,
    ) -> None:
        """
        从配置文件加载配置

        Args:
            path: 配置文件路径
            format: 配置文件格式（自动检测如果为 None）
            watch: 是否监听文件变化
        """
        config_path = Path(path).expanduser().resolve()

        if not config_path.exists():
            logger.warning(f"Configuration file not found: {config_path}")
            return

        # 自动检测格式
        if format is None:
            suffix = config_path.suffix.lower()
            format_map = {
                ".json": ConfigFormat.JSON,
                ".yaml": ConfigFormat.YAML,
                ".yml": ConfigFormat.YAML,
                ".env": ConfigFormat.ENV,
                ".ini": ConfigFormat.INI,
            }
            format = format_map.get(suffix, ConfigFormat.JSON)

        # 读取配置
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                if format == ConfigFormat.JSON:
                    config_data = json.load(f)
                elif format == ConfigFormat.YAML:
                    config_data = yaml.safe_load(f) or {}
                elif format == ConfigFormat.ENV:
                    config_data = self._parse_env_file(f)
                else:
                    logger.warning(f"Unsupported config format: {format}")
                    return

            # 展平嵌套字典
            flattened = self._flatten_dict(config_data)

            for key, value in flattened.items():
                self._set_config(key, value, ConfigSource.FILE)

            self._config_paths.append(config_path)
            logger.info(f"Loaded configuration from file: {config_path}")

            # 设置文件监听
            if watch:
                watcher = ConfigWatcher(config_path, self._on_file_changed)
                watcher.start()
                self._watchers.append(watcher)

        except Exception as e:
            logger.error(f"Error loading config from {config_path}: {e}")

    def _parse_env_file(self, file) -> Dict[str, Any]:
        """解析 .env 文件"""
        config = {}
        for line in file:
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            if "=" in line:
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"\'')
                config[key] = self._parse_env_value(value)

        return config

    def _flatten_dict(self, d: Dict[str, Any], parent_key: str = "") -> Dict[str, Any]:
        """展平嵌套字典"""
        items = []
        for k, v in d.items():
            new_key = f"{parent_key}.{k}" if parent_key else k
            if isinstance(v, dict):
                items.extend(self._flatten_dict(v, new_key).items())
            else:
                items.append((new_key, v))
        return dict(items)

    def _set_config(self, key: str, value: Any, source: ConfigSource) -> None:
        """设置配置项"""
        # 获取旧值
        old_value = None
        if key in self._config:
            old_value = self._config[key].value

        # 创建配置条目
        entry = ConfigEntry(key=key, value=value, source=source)
        self._config[key] = entry

        # 触发回调
        for callback in self._change_callbacks:
            try:
                callback(key, old_value, value)
            except Exception as e:
                logger.error(f"Error in config change callback: {e}")

    def _on_file_changed(self) -> None:
        """配置文件变化回调"""
        logger.info("Configuration file changed, reloading...")
        self.reload()

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值

        Args:
            key: 配置键（支持点分隔路径）
            default: 默认值

        Returns:
            配置值
        """
        return self._config.get(key, ConfigEntry(key, default, ConfigSource.DEFAULT)).value

    def get_int(self, key: str, default: int = 0) -> int:
        """获取整数配置"""
        value = self.get(key)
        if isinstance(value, int):
            return value
        try:
            return int(value)
        except (ValueError, TypeError):
            return default

    def get_float(self, key: str, default: float = 0.0) -> float:
        """获取浮点数配置"""
        value = self.get(key)
        if isinstance(value, (int, float)):
            return float(value)
        try:
            return float(value)
        except (ValueError, TypeError):
            return default

    def get_bool(self, key: str, default: bool = False) -> bool:
        """获取布尔配置"""
        value = self.get(key)
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() in ("true", "yes", "1", "on")
        return bool(value)

    def get_list(self, key: str, default: List[str] = None) -> List[str]:
        """获取列表配置"""
        value = self.get(key)
        if default is None:
            default = []

        if isinstance(value, list):
            return [str(v) for v in value]
        if isinstance(value, str):
            return [v.strip() for v in value.split(",")]
        return default

    def set(self, key: str, value: Any, source: ConfigSource = ConfigSource.RUNTIME) -> None:
        """
        设置配置值

        Args:
            key: 配置键
            value: 配置值
            source: 配置来源
        """
        # 验证配置
        if key in self._validators:
            for validator in self._validators[key]:
                if not validator(value):
                    logger.warning(f"Configuration validation failed for {key}")
                    return

        self._set_config(key, value, source)
        logger.debug(f"Configuration updated: {key} = {value}")

    def add_validator(self, key: str, validator: Callable[[Any], bool]) -> None:
        """添加配置验证器"""
        if key not in self._validators:
            self._validators[key] = []
        self._validators[key].append(validator)

    def on_change(self, callback: Callable[[str, Any, Any], None]) -> None:
        """注册配置变化回调"""
        self._change_callbacks.append(callback)

    def reload(self) -> None:
        """重新加载所有配置"""
        # 保留运行时配置
        runtime_config = {
            k: v for k, v in self._config.items()
            if v.source == ConfigSource.RUNTIME
        }

        # 清空配置
        self._config.clear()

        # 重新加载
        self._load_defaults()
        self.load_from_env(self._env_prefix)

        for config_path in self._config_paths:
            self.load_from_file(config_path)

        # 恢复运行时配置
        for key, entry in runtime_config.items():
            self._config[key] = entry

        logger.info("Configuration reloaded")

    def export(self, format: ConfigFormat = ConfigFormat.JSON) -> str:
        """
        导出当前配置

        Args:
            format: 导出格式

        Returns:
            序列化的配置字符串
        """
        config_dict = {k: v.value for k, v in self._config.items()}

        if format == ConfigFormat.JSON:
            return json.dumps(config_dict, indent=2, default=str)
        elif format == ConfigFormat.YAML:
            return yaml.dump(config_dict, default_flow_style=False)
        else:
            raise ValueError(f"Unsupported export format: {format}")

    def save_to_file(self, path: Union[str, Path], format: ConfigFormat = ConfigFormat.JSON) -> None:
        """
        保存配置到文件

        Args:
            path: 文件路径
            format: 文件格式
        """
        config_path = Path(path).expanduser().resolve()
        config_path.parent.mkdir(parents=True, exist_ok=True)

        config_str = self.export(format)
        config_path.write_text(config_str, encoding="utf-8")

        logger.info(f"Configuration saved to: {config_path}")

    def get_all(self) -> Dict[str, Any]:
        """获取所有配置"""
        return {k: v.to_dict() for k, v in self._config.items()}

    def get_by_source(self, source: ConfigSource) -> Dict[str, Any]:
        """按来源获取配置"""
        return {
            k: v.to_dict()
            for k, v in self._config.items()
            if v.source == source
        }

    def shutdown(self) -> None:
        """关闭配置管理器"""
        for watcher in self._watchers:
            watcher.stop()
        self._watchers.clear()


# 全局配置管理器实例
_config_manager: Optional[ConfigManager] = None


def get_config_manager() -> ConfigManager:
    """获取全局配置管理器"""
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigManager()
    return _config_manager


@lru_cache()
def get_config() -> ConfigManager:
    """获取配置管理器（缓存版本）"""
    return get_config_manager()


def init_config(
    env_prefix: str = "CFD_AI_",
    config_paths: List[Union[str, Path]] = None,
) -> ConfigManager:
    """
    初始化配置管理器

    Args:
        env_prefix: 环境变量前缀
        config_paths: 配置文件路径列表

    Returns:
        ConfigManager 实例
    """
    manager = get_config_manager()

    # 加载环境变量
    manager.load_from_env(env_prefix)

    # 加载配置文件
    if config_paths:
        for path in config_paths:
            manager.load_from_file(path)

    return manager
