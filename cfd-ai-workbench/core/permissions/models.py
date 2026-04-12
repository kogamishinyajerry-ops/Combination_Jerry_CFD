"""
权限与访问控制系统

提供基于角色的访问控制 (RBAC)、资源级权限和权限继承。
"""

from __future__ import annotations

import logging
from enum import Enum
from typing import Optional, List, Dict, Set, Any, Callable, Union
from dataclasses import dataclass, field
from datetime import datetime
from functools import wraps
import hashlib

logger = logging.getLogger(__name__)


class Permission(Enum):
    """权限定义"""
    # 项目权限
    PROJECT_CREATE = "project.create"
    PROJECT_READ = "project.read"
    PROJECT_UPDATE = "project.update"
    PROJECT_DELETE = "project.delete"
    PROJECT_SHARE = "project.share"

    # 案例权限
    CASE_CREATE = "case.create"
    CASE_READ = "case.read"
    CASE_UPDATE = "case.update"
    CASE_DELETE = "case.delete"
    CASE_RUN = "case.run"
    CASE_CLONE = "case.clone"

    # 工件权限
    ARTIFACT_READ = "artifact.read"
    ARTIFACT_DOWNLOAD = "artifact.download"
    ARTIFACT_DELETE = "artifact.delete"

    # OpenFOAM 权限
    OPENFOAM_USE = "openfoam.use"
    OPENFOAM_MANAGE_VERSIONS = "openfoam.manage_versions"

    # 系统权限
    USER_MANAGE = "user.manage"
    USER_READ = "user.read"
    SETTINGS_MANAGE = "settings.manage"
    LOGS_READ = "logs.read"
    METRICS_READ = "metrics.read"

    # 高级权限
    ADMIN_ALL = "admin.all"


class ResourceType(Enum):
    """资源类型"""
    PROJECT = "project"
    CASE = "case"
    ARTIFACT = "artifact"
    USER = "user"
    SETTINGS = "settings"
    OPENFOAM = "openfoam"


class Role(Enum):
    """角色定义"""
    # 系统角色
    ADMIN = "admin"
    MODERATOR = "moderator"
    USER = "user"
    GUEST = "guest"

    # 项目角色
    PROJECT_OWNER = "project.owner"
    PROJECT_EDITOR = "project.editor"
    PROJECT_VIEWER = "project.viewer"


# 角色权限映射
ROLE_PERMISSIONS: Dict[Role, Set[Permission]] = {
    # 管理员 - 所有权限
    Role.ADMIN: {p for p in Permission},

    # 版主 - 除用户管理外的所有权限
    Role.MODERATOR: {
        Permission.PROJECT_CREATE,
        Permission.PROJECT_READ,
        Permission.PROJECT_UPDATE,
        Permission.PROJECT_SHARE,
        Permission.CASE_CREATE,
        Permission.CASE_READ,
        Permission.CASE_UPDATE,
        Permission.CASE_RUN,
        Permission.CASE_CLONE,
        Permission.ARTIFACT_READ,
        Permission.ARTIFACT_DOWNLOAD,
        Permission.OPENFOAM_USE,
        Permission.USER_READ,
        Permission.SETTINGS_MANAGE,
        Permission.LOGS_READ,
        Permission.METRICS_READ,
    },

    # 普通用户 - 基本权限
    Role.USER: {
        Permission.PROJECT_CREATE,
        Permission.PROJECT_READ,
        Permission.PROJECT_UPDATE,
        Permission.PROJECT_SHARE,
        Permission.CASE_CREATE,
        Permission.CASE_READ,
        Permission.CASE_UPDATE,
        Permission.CASE_RUN,
        Permission.CASE_CLONE,
        Permission.ARTIFACT_READ,
        Permission.ARTIFACT_DOWNLOAD,
        Permission.OPENFOAM_USE,
        Permission.USER_READ,
    },

    # 访客 - 只读权限
    Role.GUEST: {
        Permission.PROJECT_READ,
        Permission.CASE_READ,
        Permission.ARTIFACT_READ,
    },

    # 项目所有者 - 项目内所有权限
    Role.PROJECT_OWNER: {
        Permission.PROJECT_READ,
        Permission.PROJECT_UPDATE,
        Permission.PROJECT_DELETE,
        Permission.PROJECT_SHARE,
        Permission.CASE_CREATE,
        Permission.CASE_READ,
        Permission.CASE_UPDATE,
        Permission.CASE_DELETE,
        Permission.CASE_RUN,
        Permission.CASE_CLONE,
        Permission.ARTIFACT_READ,
        Permission.ARTIFACT_DOWNLOAD,
        Permission.ARTIFACT_DELETE,
    },

    # 项目编辑者
    Role.PROJECT_EDITOR: {
        Permission.PROJECT_READ,
        Permission.PROJECT_UPDATE,
        Permission.CASE_CREATE,
        Permission.CASE_READ,
        Permission.CASE_UPDATE,
        Permission.CASE_RUN,
        Permission.CASE_CLONE,
        Permission.ARTIFACT_READ,
        Permission.ARTIFACT_DOWNLOAD,
    },

    # 项目查看者
    Role.PROJECT_VIEWER: {
        Permission.PROJECT_READ,
        Permission.CASE_READ,
        Permission.ARTIFACT_READ,
    },
}


@dataclass
class ResourcePermission:
    """资源权限"""
    resource_type: ResourceType
    resource_id: str
    permissions: Set[Permission]
    inherit_from: Optional[str] = None  # 继承自父资源


@dataclass
class User:
    """用户"""
    id: str
    username: str
    email: str
    roles: Set[Role] = field(default_factory=lambda: {Role.USER})
    project_roles: Dict[str, Role] = field(default_factory=dict)  # project_id -> role
    created_at: datetime = field(default_factory=datetime.utcnow)
    is_active: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    def has_role(self, role: Role) -> bool:
        """检查是否有指定角色"""
        return role in self.roles

    def add_role(self, role: Role) -> None:
        """添加角色"""
        self.roles.add(role)

    def remove_role(self, role: Role) -> None:
        """移除角色"""
        self.roles.discard(role)

    def set_project_role(self, project_id: str, role: Role) -> None:
        """设置项目角色"""
        self.project_roles[project_id] = role

    def get_project_role(self, project_id: str) -> Optional[Role]:
        """获取项目角色"""
        return self.project_roles.get(project_id)

    def get_all_permissions(self, resource: Optional[str] = None) -> Set[Permission]:
        """获取所有权限"""
        permissions = set()

        # 系统角色权限
        for role in self.roles:
            permissions.update(ROLE_PERMISSIONS.get(role, set()))

        # 项目特定权限
        if resource:
            project_role = self.get_project_role(resource)
            if project_role:
                permissions.update(ROLE_PERMISSIONS.get(project_role, set()))

        return permissions


@dataclass
class AccessContext:
    """访问上下文"""
    user: User
    resource_type: ResourceType
    resource_id: str
    parent_resource_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class AccessDecision(Enum):
    """访问决策"""
    ALLOW = "allow"
    DENY = "deny"
    ABSTAIN = "abstain"  # 需要更多检查


@dataclass
class AccessResult:
    """访问检查结果"""
    decision: AccessDecision
    permission: Permission
    reason: str = ""
    checked_at: datetime = field(default_factory=datetime.utcnow)

    @property
    def allowed(self) -> bool:
        return self.decision == AccessDecision.ALLOW


class PermissionChecker:
    """
    权限检查器

    提供权限验证的核心逻辑。
    """

    def __init__(self):
        self._custom_handlers: Dict[Permission, Callable] = {}

    def register_handler(
        self,
        permission: Permission,
        handler: Callable[[AccessContext], AccessResult],
    ) -> None:
        """注册自定义权限处理器"""
        self._custom_handlers[permission] = handler

    def check(
        self,
        context: AccessContext,
        permission: Permission,
    ) -> AccessResult:
        """
        检查权限

        Args:
            context: 访问上下文
            permission: 要检查的权限

        Returns:
            访问结果
        """
        # 使用自定义处理器
        if permission in self._custom_handlers:
            return self._custom_handlers[permission](context)

        # 管理员拥有所有权限
        if context.user.has_role(Role.ADMIN):
            return AccessResult(AccessDecision.ALLOW, permission)

        # 获取用户所有相关权限
        user_permissions = context.user.get_all_permissions(
            context.resource_id if context.resource_type == ResourceType.PROJECT else None
        )

        # 直接权限检查
        if permission in user_permissions:
            return AccessResult(AccessDecision.ALLOW, permission)

        # 资源继承检查
        if context.parent_resource_id:
            parent_permissions = context.user.get_all_permissions(context.parent_resource_id)
            if permission in parent_permissions:
                return AccessResult(AccessDecision.ALLOW, permission)

        # 检查通配符权限
        wildcard_permission = self._get_wildcard_permission(permission)
        if wildcard_permission in user_permissions:
            return AccessResult(AccessDecision.ALLOW, permission)

        # 默认拒绝
        return AccessResult(
            AccessDecision.DENY,
            permission,
            f"User lacks required permission: {permission.value}"
        )

    def check_any(
        self,
        context: AccessContext,
        permissions: List[Permission],
    ) -> AccessResult:
        """
        检查是否有任意一个权限

        Args:
            context: 访问上下文
            permissions: 权限列表

        Returns:
            访问结果
        """
        for permission in permissions:
            result = self.check(context, permission)
            if result.allowed:
                return result

        return AccessResult(
            AccessDecision.DENY,
            permissions[0],
            f"User lacks any of required permissions: {[p.value for p in permissions]}"
        )

    def check_all(
        self,
        context: AccessContext,
        permissions: List[Permission],
    ) -> AccessResult:
        """
        检查是否拥有所有权限

        Args:
            context: 访问上下文
            permissions: 权限列表

        Returns:
            访问结果
        """
        for permission in permissions:
            result = self.check(context, permission)
            if not result.allowed:
                return result

        return AccessResult(AccessDecision.ALLOW, permissions[-1])

    def _get_wildcard_permission(self, permission: Permission) -> Optional[str]:
        """获取通配符权限"""
        parts = permission.value.split(".")
        if len(parts) > 1:
            return f"{parts[0]}.*"
        return None


class PermissionCache:
    """权限缓存（避免重复检查）"""

    def __init__(self, ttl: int = 300):
        self._cache: Dict[str, tuple[AccessResult, datetime]] = {}
        self._ttl = ttl

    def _make_key(self, user_id: str, permission: Permission, resource_id: str) -> str:
        """生成缓存键"""
        key_str = f"{user_id}:{permission.value}:{resource_id}"
        return hashlib.md5(key_str.encode()).hexdigest()

    def get(
        self,
        user_id: str,
        permission: Permission,
        resource_id: str,
    ) -> Optional[AccessResult]:
        """获取缓存的权限结果"""
        key = self._make_key(user_id, permission, resource_id)

        if key in self._cache:
            result, timestamp = self._cache[key]
            age = (datetime.utcnow() - timestamp).total_seconds()

            if age < self._ttl:
                return result
            else:
                del self._cache[key]

        return None

    def set(
        self,
        user_id: str,
        permission: Permission,
        resource_id: str,
        result: AccessResult,
    ) -> None:
        """缓存权限结果"""
        key = self._make_key(user_id, permission, resource_id)
        self._cache[key] = (result, datetime.utcnow())

    def invalidate(self, user_id: Optional[str] = None) -> None:
        """使缓存失效"""
        if user_id:
            keys_to_remove = [
                k for k in self._cache
                if k.startswith(hashlib.md5(user_id.encode()).hexdigest()[:8])
            ]
            for key in keys_to_remove:
                del self._cache[key]
        else:
            self._cache.clear()


# 全局权限检查器
_permission_checker: Optional[PermissionChecker] = None
_permission_cache: Optional[PermissionCache] = None


def get_permission_checker() -> PermissionChecker:
    """获取全局权限检查器"""
    global _permission_checker
    if _permission_checker is None:
        _permission_checker = PermissionChecker()
    return _permission_checker


def get_permission_cache() -> PermissionCache:
    """获取全局权限缓存"""
    global _permission_cache
    if _permission_cache is None:
        _permission_cache = PermissionCache()
    return _permission_cache


def require_permission(permission: Permission):
    """
    权限装饰器

    Usage:
        @require_permission(Permission.CASE_READ)
        async def get_case(case_id: str, user: User):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # 获取用户（假设在 kwargs 中）
            user = kwargs.get("user")
            if not user:
                raise PermissionError("User context required")

            # 获取资源信息
            resource_id = kwargs.get("project_id") or kwargs.get("case_id", "")

            # 创建上下文
            context = AccessContext(
                user=user,
                resource_type=ResourceType.CASE,
                resource_id=resource_id,
            )

            # 检查权限
            checker = get_permission_checker()
            result = checker.check(context, permission)

            if not result.allowed:
                raise PermissionError(result.reason)

            return await func(*args, **kwargs)

        return wrapper
    return decorator


def require_any_permission(*permissions: Permission):
    """需要任意一个权限的装饰器"""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            user = kwargs.get("user")
            if not user:
                raise PermissionError("User context required")

            resource_id = kwargs.get("project_id") or kwargs.get("case_id", "")

            context = AccessContext(
                user=user,
                resource_type=ResourceType.CASE,
                resource_id=resource_id,
            )

            checker = get_permission_checker()
            result = checker.check_any(context, list(permissions))

            if not result.allowed:
                raise PermissionError(result.reason)

            return await func(*args, **kwargs)

        return wrapper
    return decorator


def require_role(role: Role):
    """
    角色装饰器

    Usage:
        @require_role(Role.ADMIN)
        async def admin_function(user: User):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            user = kwargs.get("user")
            if not user or not user.has_role(role):
                raise PermissionError(f"Role {role.value} required")
            return await func(*args, **kwargs)
        return wrapper
    return decorator


class PermissionError(Exception):
    """权限错误"""
    pass
