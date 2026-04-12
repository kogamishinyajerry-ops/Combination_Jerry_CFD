"""
权限与访问控制模块

提供基于角色的访问控制 (RBAC)、资源级权限和权限继承。
"""

from .models import (
    Permission,
    ResourceType,
    Role,
    ResourcePermission,
    User,
    AccessContext,
    AccessDecision,
    AccessResult,
    PermissionChecker,
    PermissionCache,
    PermissionError,
    require_permission,
    require_any_permission,
    require_role,
    get_permission_checker,
    get_permission_cache,
    ROLE_PERMISSIONS,
)

__all__ = [
    # Enums
    "Permission",
    "ResourceType",
    "Role",
    "AccessDecision",
    # Models
    "ResourcePermission",
    "User",
    "AccessContext",
    "AccessResult",
    # Core
    "PermissionChecker",
    "PermissionCache",
    "PermissionError",
    # Decorators
    "require_permission",
    "require_any_permission",
    "require_role",
    # Helpers
    "get_permission_checker",
    "get_permission_cache",
    "ROLE_PERMISSIONS",
]
