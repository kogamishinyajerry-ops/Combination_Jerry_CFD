"""
集中配置管理模块

提供统一的配置管理、验证、热更新和监控功能。
"""

from .manager import (
    ConfigManager,
    ConfigSource,
    ConfigFormat,
    ConfigValidator,
    ConfigEntry,
    ConfigWatcher,
    get_config_manager,
    get_config,
    init_config,
)
from .schema import (
    AppConfig,
    DatabaseConfig,
    RedisConfig,
    APIConfig,
    WebUIConfig,
    UploadConfig,
    ProcessingConfig,
    OpenFOAMConfig,
    CacheConfig,
    LogConfig,
    SecurityConfig,
    WebSocketConfig,
    MonitoringConfig,
)

__all__ = [
    # Manager
    "ConfigManager",
    "ConfigSource",
    "ConfigFormat",
    "ConfigValidator",
    "ConfigEntry",
    "ConfigWatcher",
    "get_config_manager",
    "get_config",
    "init_config",
    # Schemas
    "AppConfig",
    "DatabaseConfig",
    "RedisConfig",
    "APIConfig",
    "WebUIConfig",
    "UploadConfig",
    "ProcessingConfig",
    "OpenFOAMConfig",
    "CacheConfig",
    "LogConfig",
    "SecurityConfig",
    "WebSocketConfig",
    "MonitoringConfig",
]
