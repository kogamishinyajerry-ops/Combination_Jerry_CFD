"""
配置模式定义

使用 Pydantic 提供类型安全的配置验证。
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional, List
from datetime import timedelta

from pydantic import BaseModel, Field, validator


class AppConfig(BaseModel):
    """应用配置"""
    name: str = "CFD-AI Workbench"
    version: str = "0.2.0"
    debug: bool = False
    environment: str = "development"

    @validator("environment")
    def validate_environment(cls, v):
        valid = ["development", "testing", "staging", "production"]
        if v not in valid:
            raise ValueError(f"Invalid environment: {v}. Must be one of {valid}")
        return v


class DatabaseConfig(BaseModel):
    """数据库配置"""
    url: str = ""
    pool_size: int = Field(default=5, ge=1, le=100)
    max_overflow: int = Field(default=10, ge=0, le=100)
    pool_timeout: int = Field(default=30, ge=1)
    pool_recycle: int = Field(default=3600, ge=0)
    echo: bool = False

    @property
    def use_postgresql(self) -> bool:
        """是否使用 PostgreSQL"""
        return self.url.startswith("postgresql://") if self.url else False

    @property
    def use_sqlite(self) -> bool:
        """是否使用 SQLite"""
        return not self.use_postgresql

    @property
    def connection_string(self) -> str:
        """获取连接字符串"""
        if self.url:
            return self.url
        # 默认 SQLite
        return "sqlite:///workspace/cfd_ai_workbench.db"


class RedisConfig(BaseModel):
    """Redis 配置"""
    url: str = "redis://localhost:6379/0"
    result_backend: str = "redis://localhost:6379/1"
    default_ttl: int = Field(default=3600, ge=0)
    max_connections: int = Field(default=50, ge=1)
    socket_timeout: float = Field(default=5.0, ge=0)
    socket_connect_timeout: float = Field(default=5.0, ge=0)

    @property
    def enabled(self) -> bool:
        """是否启用 Redis"""
        return bool(self.url and not self.url.startswith("redis://localhost"))

    @property
    def host(self) -> str:
        """获取主机"""
        if not self.url:
            return "localhost"
        # redis://host:port/db
        parts = self.url.replace("redis://", "").split(":")
        return parts[0] if parts else "localhost"

    @property
    def port(self) -> int:
        """获取端口"""
        if not self.url:
            return 6379
        parts = self.url.replace("redis://", "").split(":")
        if len(parts) > 1:
            return int(parts[1].split("/")[0])
        return 6379

    @property
    def db(self) -> int:
        """获取数据库编号"""
        if not self.url:
            return 0
        parts = self.url.split("/")
        return int(parts[-1]) if parts[-1].isdigit() else 0


class APIConfig(BaseModel):
    """API 服务配置"""
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    prefix: str = "/api/v1"
    workers: int = Field(default=1, ge=1)
    timeout: int = Field(default=30, ge=1)
    cors_origins: List[str] = Field(default_factory=list)
    max_request_size: int = Field(default=16 * 1024 * 1024, ge=0)  # 16 MB

    @property
    def bind_address(self) -> str:
        """获取绑定地址"""
        return f"{self.host}:{self.port}"

    @property
    def base_url(self) -> str:
        """获取基础 URL"""
        return f"http://{self.bind_address}{self.prefix}"


class WebUIConfig(BaseModel):
    """Web UI 配置"""
    host: str = "127.0.0.1"
    port: int = Field(default=8501, ge=1, le=65535)
    title: str = "CFD-AI Workbench"
    theme: str = "light"

    @property
    def bind_address(self) -> str:
        """获取绑定地址"""
        return f"{self.host}:{self.port}"


class UploadConfig(BaseModel):
    """文件上传配置"""
    max_size_mb: int = Field(default=500, ge=1)
    allowed_extensions: List[str] = Field(
        default_factory=lambda: [".step", ".stp", ".iges", ".igs", ".brep"]
    )
    chunk_size: int = Field(default=8192, ge=1024)
    temp_dir: Optional[str] = None

    @property
    def max_size_bytes(self) -> int:
        """获取最大文件大小（字节）"""
        return self.max_size_mb * 1024 * 1024

    def is_extension_allowed(self, ext: str) -> bool:
        """检查扩展名是否允许"""
        return ext.lower() in self.allowed_extensions


class ProcessingConfig(BaseModel):
    """处理配置"""
    max_retries: int = Field(default=3, ge=0)
    timeout_seconds: int = Field(default=3600, ge=1)
    concurrent_tasks: int = Field(default=4, ge=1)
    queue_size: int = Field(default=1000, ge=1)

    @property
    def timeout_delta(self) -> timedelta:
        """获取超时时长"""
        return timedelta(seconds=self.timeout_seconds)


class OpenFOAMConfig(BaseModel):
    """OpenFOAM 配置"""
    path: Optional[str] = None
    version: str = "2406"
    docker_image: str = "openfoam/openfoam-dev:2406"
    use_docker: bool = True
    default_solver: str = "simpleFoam"
    default_turbulence_model: str = "kOmegaSST"

    @validator("path")
    def validate_path(cls, v):
        if v:
            path = Path(v).expanduser()
            if not path.exists():
                import warnings
                warnings.warn(f"OpenFOAM path does not exist: {v}")
        return v


class CacheConfig(BaseModel):
    """缓存配置"""
    enabled: bool = True
    backend: str = Field(default="memory", regex="^(memory|redis)$")
    default_ttl: int = Field(default=300, ge=0)
    max_size: int = Field(default=1000, ge=1)
    key_prefix: str = "cfd_ai:"

    @property
    def use_memory(self) -> bool:
        """是否使用内存缓存"""
        return self.backend == "memory"

    @property
    def use_redis(self) -> bool:
        """是否使用 Redis 缓存"""
        return self.backend == "redis"


class LogConfig(BaseModel):
    """日志配置"""
    level: str = Field(default="INFO", regex="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")
    format: str = Field(default="json", regex="^(json|text)$")
    dir: Optional[str] = None
    max_size_mb: int = Field(default=100, ge=1)
    backup_count: int = Field(default=5, ge=0)
    rotation: str = "size"  # size, time

    @property
    def log_dir(self) -> Optional[Path]:
        """获取日志目录"""
        if self.dir:
            return Path(self.dir).expanduser()
        return None


class SecurityConfig(BaseModel):
    """安全配置"""
    secret_key: str = ""
    jwt_ttl: int = Field(default=86400, ge=60)
    max_login_attempts: int = Field(default=5, ge=1)
    lockout_duration: int = Field(default=900, ge=0)
    password_min_length: int = Field(default=8, ge=4)

    @validator("secret_key")
    def validate_secret_key(cls, v):
        if not v:
            # 开发环境生成随机密钥
            import secrets
            return secrets.token_hex(32)
        return v


class WebSocketConfig(BaseModel):
    """WebSocket 配置"""
    enabled: bool = True
    heartbeat_interval: int = Field(default=30, ge=1)
    max_connections: int = Field(default=100, ge=1)
    message_queue_size: int = Field(default=100, ge=1)


class MonitoringConfig(BaseModel):
    """监控配置"""
    enabled: bool = False
    metrics_port: int = Field(default=9090, ge=1, le=65535)
    health_check_interval: int = Field(default=60, ge=1)
    trace_enabled: bool = False
    prometheus_enabled: bool = False


class Settings(BaseModel):
    """
    完整应用设置

    汇聚所有配置模块，提供统一的配置访问接口。
    """
    app: AppConfig = Field(default_factory=AppConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    redis: RedisConfig = Field(default_factory=RedisConfig)
    api: APIConfig = Field(default_factory=APIConfig)
    web_ui: WebUIConfig = Field(default_factory=WebUIConfig)
    upload: UploadConfig = Field(default_factory=UploadConfig)
    processing: ProcessingConfig = Field(default_factory=ProcessingConfig)
    openfoam: OpenFOAMConfig = Field(default_factory=OpenFOAMConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    log: LogConfig = Field(default_factory=LogConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)
    websocket: WebSocketConfig = Field(default_factory=WebSocketConfig)
    monitoring: MonitoringConfig = Field(default_factory=MonitoringConfig)

    @classmethod
    def from_dict(cls, config_dict: dict) -> "Settings":
        """从字典创建设置"""
        # 分组配置
        grouped = {}
        for key, value in config_dict.items():
            parts = key.split(".")
            if len(parts) == 2:
                section, setting = parts
                if section not in grouped:
                    grouped[section] = {}
                grouped[section][setting.replace("_", "")] = value

        # 创建配置对象
        return cls(
            app=AppConfig(**grouped.get("app", {})),
            database=DatabaseConfig(**grouped.get("database", {})),
            redis=RedisConfig(**grouped.get("redis", {})),
            api=APIConfig(**grouped.get("api", {})),
            web_ui=WebUIConfig(**grouped.get("web", {})),
            upload=UploadConfig(**grouped.get("upload", {})),
            processing=ProcessingConfig(**grouped.get("processing", {})),
            openfoam=OpenFOAMConfig(**grouped.get("openfoam", {})),
            cache=CacheConfig(**grouped.get("cache", {})),
            log=LogConfig(**grouped.get("log", {})),
            security=SecurityConfig(**grouped.get("security", {})),
            websocket=WebSocketConfig(**grouped.get("websocket", {})),
            monitoring=MonitoringConfig(**grouped.get("monitoring", {})),
        )

    @classmethod
    def from_env(cls, prefix: str = "CFD_AI_") -> "Settings":
        """从环境变量创建设置"""
        config_dict = {}

        for key, value in os.environ.items():
            if key.startswith(prefix):
                config_key = key[len(prefix):].lower()
                config_key = config_key.replace("__", ".")
                config_dict[config_key] = value

        return cls.from_dict(config_dict)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "app": self.app.dict(),
            "database": self.database.dict(),
            "redis": self.redis.dict(),
            "api": self.api.dict(),
            "web_ui": self.web_ui.dict(),
            "upload": self.upload.dict(),
            "processing": self.processing.dict(),
            "openfoam": self.openfoam.dict(),
            "cache": self.cache.dict(),
            "log": self.log.dict(),
            "security": self.security.dict(),
            "websocket": self.websocket.dict(),
            "monitoring": self.monitoring.dict(),
        }

    class Config:
        """Pydantic 配置"""
        validate_assignment = True
        arbitrary_types_allowed = True
