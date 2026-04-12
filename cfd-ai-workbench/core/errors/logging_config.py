"""
增强日志配置

提供结构化日志、日志级别控制和上下文信息。
"""

import logging
import sys
import json
import traceback
from typing import Any, Dict, Optional, Union
from datetime import datetime
from pathlib import Path
from contextvars import ContextVar
from dataclasses import dataclass, asdict
import functools

# 请求上下文变量
_request_id_ctx: ContextVar[Optional[str]] = ContextVar('request_id', default=None)
_user_id_ctx: ContextVar[Optional[str]] = ContextVar('user_id', default=None)
_operation_ctx: ContextVar[Optional[str]] = ContextVar('operation', default=None)


@dataclass
class LogContext:
    """日志上下文"""
    request_id: Optional[str] = None
    user_id: Optional[str] = None
    operation: Optional[str] = None
    component: Optional[str] = None
    extra: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = {}
        for k, v in asdict(self).items():
            if v is not None:
                if k == 'extra':
                    result.update(v)
                else:
                    result[k] = v
        return result


class StructuredFormatter(logging.Formatter):
    """结构化日志格式化器"""

    def __init__(
        self,
        fmt: Optional[str] = None,
        datefmt: Optional[str] = None,
        style: str = '%',
        json_output: bool = True,
    ):
        super().__init__(fmt, datefmt, style)
        self.json_output = json_output

    def format(self, record: logging.LogRecord) -> str:
        """格式化日志记录"""
        # 基础信息
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # 添加线程和进程信息
        if record.thread:
            log_data["thread_id"] = record.thread
        if record.process:
            log_data["process_id"] = record.process

        # 添加异常信息
        if record.exc_info:
            log_data["exception"] = {
                "type": record.exc_info[0].__name__ if record.exc_info[0] else None,
                "message": str(record.exc_info[1]) if record.exc_info[1] else None,
                "traceback": self.formatException(record.exc_info),
            }

        # 添加上下文信息
        request_id = _request_id_ctx.get()
        user_id = _user_id_ctx.get()
        operation = _operation_ctx.get()

        if request_id:
            log_data["request_id"] = request_id
        if user_id:
            log_data["user_id"] = user_id
        if operation:
            log_data["operation"] = operation

        # 添加额外字段
        if hasattr(record, 'extra_fields'):
            log_data.update(record.extra_fields)

        # JSON 或文本输出
        if self.json_output:
            return json.dumps(log_data, default=str, ensure_ascii=False)
        else:
            # 文本格式
            parts = [
                f"[{log_data['timestamp']}]",
                f"{log_data['level']}",
            ]
            if request_id:
                parts.append(f"[{request_id}]")
            parts.append(f"{log_data['logger']}:{log_data['function']}:{log_data['line']}")
            parts.append(f"- {log_data['message']}")
            return " ".join(parts)


class CFDLoggerAdapter(logging.LoggerAdapter):
    """CFD 日志适配器"""

    def __init__(
        self,
        logger: logging.Logger,
        component: Optional[str] = None,
    ):
        super().__init__(logger, {})
        self.component = component

    def process(
        self,
        msg: Any,
        kwargs: Dict[str, Any],
    ) -> tuple[Any, Dict[str, Any]]:
        """处理日志消息"""
        # 添加组件信息
        if 'extra' not in kwargs:
            kwargs['extra'] = {}

        if self.component:
            extra_fields = kwargs['extra'].get('extra_fields', {})
            extra_fields['component'] = self.component
            kwargs['extra']['extra_fields'] = extra_fields

        return msg, kwargs

    def with_context(
        self,
        request_id: Optional[str] = None,
        user_id: Optional[str] = None,
        operation: Optional[str] = None,
    ) -> 'CFDLoggerAdapter':
        """创建带上下文的日志器"""
        tokens = []

        if request_id:
            tokens.append(request_id)
            _request_id_ctx.set(request_id)
        if user_id:
            tokens.append(user_id)
            _user_id_ctx.set(user_id)
        if operation:
            tokens.append(operation)
            _operation_ctx.set(operation)

        # 创建新的适配器
        adapter = CFDLoggerAdapter(self.logger, self.component)
        return adapter


class LoggerManager:
    """日志管理器"""

    _loggers: Dict[str, logging.Logger] = {}
    _handlers: Dict[str, logging.Handler] = {}

    @classmethod
    def setup_logging(
        cls,
        level: Union[str, int] = logging.INFO,
        log_file: Optional[str] = None,
        log_dir: Optional[str] = None,
        json_output: bool = True,
        console_output: bool = True,
    ) -> None:
        """
        设置日志系统

        Args:
            level: 日志级别
            log_file: 日志文件名
            log_dir: 日志目录
            json_output: 是否输出 JSON 格式
            console_output: 是否输出到控制台
        """
        root_logger = logging.getLogger()
        root_logger.setLevel(level)

        # 清除现有处理器
        root_logger.handlers.clear()

        formatter = StructuredFormatter(json_output=json_output)

        # 控制台处理器
        if console_output:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setFormatter(formatter)
            console_handler.setLevel(level)
            root_logger.addHandler(console_handler)
            cls._handlers['console'] = console_handler

        # 文件处理器
        if log_file:
            if log_dir:
                log_path = Path(log_dir) / log_file
            else:
                log_path = Path(log_file)

            log_path.parent.mkdir(parents=True, exist_ok=True)

            file_handler = logging.FileHandler(log_path, encoding='utf-8')
            file_handler.setFormatter(formatter)
            file_handler.setLevel(level)
            root_logger.addHandler(file_handler)
            cls._handlers['file'] = file_handler

    @classmethod
    def get_logger(
        cls,
        name: str,
        component: Optional[str] = None,
    ) -> CFDLoggerAdapter:
        """
        获取日志器

        Args:
            name: 日志器名称
            component: 组件名称

        Returns:
            CFDLoggerAdapter 实例
        """
        if name not in cls._loggers:
            cls._loggers[name] = logging.getLogger(name)

        return CFDLoggerAdapter(cls._loggers[name], component)

    @classmethod
    def add_file_handler(
        cls,
        name: str,
        filename: str,
        level: Union[str, int] = logging.DEBUG,
    ) -> None:
        """添加文件处理器"""
        path = Path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)

        handler = logging.FileHandler(path, encoding='utf-8')
        handler.setLevel(level)
        handler.setFormatter(StructuredFormatter(json_output=True))

        logging.getLogger().addHandler(handler)
        cls._handlers[name] = handler

    @classmethod
    def remove_handler(cls, name: str) -> None:
        """移除处理器"""
        if name in cls._handlers:
            logging.getLogger().removeHandler(cls._handlers[name])
            del cls._handlers[name]


# =============================================================================
# Convenience Functions
# =============================================================================

def get_logger(name: str, component: Optional[str] = None) -> CFDLoggerAdapter:
    """获取日志器"""
    return LoggerManager.get_logger(name, component)


def log_context(
    request_id: Optional[str] = None,
    user_id: Optional[str] = None,
    operation: Optional[str] = None,
):
    """
    日志上下文装饰器

    Example:
        @log_context(request_id="req-123", operation="create_case")
        async def create_case(data):
            ...
    """
    def decorator(func):
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            token_request = _request_id_ctx.set(request_id)
            token_user = _user_id_ctx.set(user_id)
            token_operation = _operation_ctx.set(operation)

            try:
                return await func(*args, **kwargs)
            finally:
                _request_id_ctx.reset(token_request)
                _user_id_ctx.reset(token_user)
                _operation_ctx.reset(token_operation)

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            token_request = _request_id_ctx.set(request_id)
            token_user = _user_id_ctx.set(user_id)
            token_operation = _operation_ctx.set(operation)

            try:
                return func(*args, **kwargs)
            finally:
                _request_id_ctx.reset(token_request)
                _user_id_ctx.reset(token_user)
                _operation_ctx.reset(token_operation)

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


def log_execution(
    logger: Optional[CFDLoggerAdapter] = None,
    level: int = logging.INFO,
    include_args: bool = False,
    include_result: bool = False,
):
    """
    执行日志装饰器

    记录函数调用、参数和结果。

    Example:
        @log_execution(include_args=True)
        async def process_case(case_id):
            ...
    """
    def decorator(func):
        func_logger = logger or get_logger(func.__module__)

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            func_name = func.__name__
            func_logger.log(
                level,
                f"Calling {func_name}",
                extra={
                    'extra_fields': {
                        'function': func_name,
                        'args': args if include_args else None,
                        'kwargs': kwargs if include_args else None,
                    }
                }
            )

            start_time = datetime.utcnow()
            try:
                result = await func(*args, **kwargs)
                duration = (datetime.utcnow() - start_time).total_seconds()

                func_logger.log(
                    level,
                    f"Completed {func_name} in {duration:.3f}s",
                    extra={
                        'extra_fields': {
                            'function': func_name,
                            'duration': duration,
                            'result': str(result) if include_result else None,
                            'success': True,
                        }
                    }
                )
                return result
            except Exception as e:
                duration = (datetime.utcnow() - start_time).total_seconds()

                func_logger.error(
                    f"Failed {func_name} after {duration:.3f}s: {e}",
                    extra={
                        'extra_fields': {
                            'function': func_name,
                            'duration': duration,
                            'success': False,
                            'error_type': type(e).__name__,
                        }
                    },
                    exc_info=True,
                )
                raise

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            func_name = func.__name__
            func_logger.log(
                level,
                f"Calling {func_name}",
                extra={
                    'extra_fields': {
                        'function': func_name,
                        'args': args if include_args else None,
                        'kwargs': kwargs if include_args else None,
                    }
                }
            )

            start_time = datetime.utcnow()
            try:
                result = func(*args, **kwargs)
                duration = (datetime.utcnow() - start_time).total_seconds()

                func_logger.log(
                    level,
                    f"Completed {func_name} in {duration:.3f}s",
                    extra={
                        'extra_fields': {
                            'function': func_name,
                            'duration': duration,
                            'result': str(result) if include_result else None,
                            'success': True,
                        }
                    }
                )
                return result
            except Exception as e:
                duration = (datetime.utcnow() - start_time).total_seconds()

                func_logger.error(
                    f"Failed {func_name} after {duration:.3f}s: {e}",
                    extra={
                        'extra_fields': {
                            'function': func_name,
                            'duration': duration,
                            'success': False,
                            'error_type': type(e).__name__,
                        }
                    },
                    exc_info=True,
                )
                raise

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


# =============================================================================
# Initialization
# =============================================================================

def init_logging(
    level: str = "INFO",
    log_dir: str = "workspace/logs",
    json_output: bool = True,
):
    """初始化日志系统"""
    Path(log_dir).mkdir(parents=True, exist_ok=True)

    LoggerManager.setup_logging(
        level=getattr(logging, level.upper()),
        log_file=f"cfd-{logging.getLevelName(getattr(logging, level.upper())).lower()}.log",
        log_dir=log_dir,
        json_output=json_output,
    )
