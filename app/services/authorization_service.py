"""
Service layer orchestration and business logic.
"""

from __future__ import annotations

import inspect
from enum import StrEnum
from functools import wraps
from typing import Any, Callable
from uuid import UUID

from app.core.exceptions import AuthorizationException, ValidationException
from app.core.logging import get_logger
from app.models.user import User


class RoleName(StrEnum):
    """
    RoleName.

    This class encapsulates related behavior for its module layer.
    """

    ADMIN = "admin"
    MODERATOR = "moderator"
    MEMBER = "member"


class Permission(StrEnum):
    """
    Permission.

    This class encapsulates related behavior for its module layer.
    """

    CREATE_THREAD = "CREATE_THREAD"
    EDIT_OWN_THREAD = "EDIT_OWN_THREAD"
    EDIT_ANY_THREAD = "EDIT_ANY_THREAD"
    DELETE_OWN_THREAD = "DELETE_OWN_THREAD"
    DELETE_ANY_THREAD = "DELETE_ANY_THREAD"
    CREATE_COMMENT = "CREATE_COMMENT"
    EDIT_OWN_COMMENT = "EDIT_OWN_COMMENT"
    EDIT_ANY_COMMENT = "EDIT_ANY_COMMENT"
    DELETE_OWN_COMMENT = "DELETE_OWN_COMMENT"
    DELETE_ANY_COMMENT = "DELETE_ANY_COMMENT"
    MANAGE_USERS = "MANAGE_USERS"
    MANAGE_ROLES = "MANAGE_ROLES"


ROLE_HIERARCHY: dict[RoleName, int] = {
    RoleName.MEMBER: 1,
    RoleName.MODERATOR: 2,
    RoleName.ADMIN: 3,
}

ROLE_PERMISSIONS: dict[RoleName, set[Permission]] = {
    RoleName.MEMBER: {
        Permission.CREATE_THREAD,
        Permission.EDIT_OWN_THREAD,
        Permission.DELETE_OWN_THREAD,
        Permission.CREATE_COMMENT,
        Permission.EDIT_OWN_COMMENT,
        Permission.DELETE_OWN_COMMENT,
    },
    RoleName.MODERATOR: {
        Permission.CREATE_THREAD,
        Permission.EDIT_OWN_THREAD,
        Permission.EDIT_ANY_THREAD,
        Permission.DELETE_OWN_THREAD,
        Permission.DELETE_ANY_THREAD,
        Permission.CREATE_COMMENT,
        Permission.EDIT_OWN_COMMENT,
        Permission.EDIT_ANY_COMMENT,
        Permission.DELETE_OWN_COMMENT,
        Permission.DELETE_ANY_COMMENT,
        Permission.MANAGE_USERS,
    },
    RoleName.ADMIN: {
        Permission.CREATE_THREAD,
        Permission.EDIT_OWN_THREAD,
        Permission.EDIT_ANY_THREAD,
        Permission.DELETE_OWN_THREAD,
        Permission.DELETE_ANY_THREAD,
        Permission.CREATE_COMMENT,
        Permission.EDIT_OWN_COMMENT,
        Permission.EDIT_ANY_COMMENT,
        Permission.DELETE_OWN_COMMENT,
        Permission.DELETE_ANY_COMMENT,
        Permission.MANAGE_USERS,
        Permission.MANAGE_ROLES,
    },
}

OWN_PERMISSION_TO_ANY_PERMISSION: dict[Permission, Permission] = {
    Permission.EDIT_OWN_THREAD: Permission.EDIT_ANY_THREAD,
    Permission.DELETE_OWN_THREAD: Permission.DELETE_ANY_THREAD,
    Permission.EDIT_OWN_COMMENT: Permission.EDIT_ANY_COMMENT,
    Permission.DELETE_OWN_COMMENT: Permission.DELETE_ANY_COMMENT,
}

ANY_PERMISSION_TO_OWN_PERMISSION: dict[Permission, Permission] = {
    any_permission: own_permission
    for own_permission, any_permission in OWN_PERMISSION_TO_ANY_PERMISSION.items()
}

OWN_PERMISSIONS: set[Permission] = set(OWN_PERMISSION_TO_ANY_PERMISSION.keys())

logger = get_logger(__name__)


class AuthorizationService:
    """
    AuthorizationService.

    This class encapsulates related behavior for its module layer.
    """

    def get_user_roles(self, user: User) -> set[RoleName]:
        """
        Get user roles.

        Args:
            user: User.

        Returns:
            set[RoleName]: Result of the operation.

        Example:
            >>> get_user_roles(...)
        """
        roles: set[RoleName] = set()
        for role in getattr(user, "roles", []) or []:
            role_name = str(getattr(role, "name", "")).lower()
            if role_name in RoleName._value2member_map_:
                roles.add(RoleName(role_name))

        if not roles:
            roles.add(RoleName.MEMBER)
        return roles

    def get_highest_role(self, user: User) -> RoleName:
        """
        Get highest role.

        Args:
            user: User.

        Returns:
            RoleName: Result of the operation.

        Example:
            >>> get_highest_role(...)
        """
        roles = self.get_user_roles(user)
        return max(roles, key=lambda role: ROLE_HIERARCHY[role])

    def has_role(self, user: User, required_role: RoleName | str) -> bool:
        """
        Has role.

        Args:
            user: User.
            required_role: Required role.

        Returns:
            bool: Result of the operation.

        Example:
            >>> has_role(...)
        """
        role = self._coerce_role(required_role)
        highest_role = self.get_highest_role(user)
        return ROLE_HIERARCHY[highest_role] >= ROLE_HIERARCHY[role]

    def ensure_role(self, user: User, required_role: RoleName | str) -> None:
        """
        Ensure role.

        Args:
            user: User.
            required_role: Required role.

        Returns:
            None.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> ensure_role(...)
        """
        role = self._coerce_role(required_role)
        if not self.has_role(user, role):
            raise AuthorizationException(
                message=f"Role `{role.value}` is required",
                details={"required_role": role.value},
            )

    def get_permissions(self, user: User) -> set[Permission]:
        """
        Get permissions.

        Args:
            user: User.

        Returns:
            set[Permission]: Result of the operation.

        Example:
            >>> get_permissions(...)
        """
        highest_rank = ROLE_HIERARCHY[self.get_highest_role(user)]
        effective_roles = [
            role for role, rank in ROLE_HIERARCHY.items() if rank <= highest_rank
        ]

        permissions: set[Permission] = set()
        for role in effective_roles:
            permissions.update(ROLE_PERMISSIONS.get(role, set()))
        return permissions

    def is_resource_owner(
        self, user: User, resource_owner_id: UUID | str | None
    ) -> bool:
        """
        Is resource owner.

        Args:
            user: User.
            resource_owner_id: Resource owner id.

        Returns:
            bool: Result of the operation.

        Example:
            >>> is_resource_owner(...)
        """
        if resource_owner_id is None:
            return False
        try:
            owner_uuid = UUID(str(resource_owner_id))
        except ValueError:
            return False
        return user.id == owner_uuid

    def has_permission(
        self,
        user: User,
        permission: Permission | str,
        *,
        resource_owner_id: UUID | str | None = None,
    ) -> bool:
        """
        Has permission.

        Args:
            user: User.
            permission: Permission.
            resource_owner_id: Resource owner id.

        Returns:
            bool: Result of the operation.

        Example:
            >>> has_permission(...)
        """
        permission_enum = self._coerce_permission(permission)
        user_permissions = self.get_permissions(user)

        if permission_enum in user_permissions:
            if permission_enum in OWN_PERMISSIONS:
                any_permission = OWN_PERMISSION_TO_ANY_PERMISSION[permission_enum]
                if any_permission in user_permissions:
                    return True
                return self.is_resource_owner(user, resource_owner_id)
            return True

        own_permission = ANY_PERMISSION_TO_OWN_PERMISSION.get(permission_enum)
        if own_permission is not None and own_permission in user_permissions:
            return self.is_resource_owner(user, resource_owner_id)

        any_permission = OWN_PERMISSION_TO_ANY_PERMISSION.get(permission_enum)
        if any_permission is not None and any_permission in user_permissions:
            return True

        return False

    def ensure_permission(
        self,
        user: User,
        permission: Permission | str,
        *,
        resource_owner_id: UUID | str | None = None,
    ) -> None:
        """
        Ensure permission.

        Args:
            user: User.
            permission: Permission.
            resource_owner_id: Resource owner id.

        Returns:
            None.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> ensure_permission(...)
        """
        permission_enum = self._coerce_permission(permission)
        if not self.has_permission(
            user, permission_enum, resource_owner_id=resource_owner_id
        ):
            raise AuthorizationException(
                message=f"Permission `{permission_enum.value}` is required",
                details={
                    "required_permission": permission_enum.value,
                    "resource_owner_id": (
                        str(resource_owner_id)
                        if resource_owner_id is not None
                        else None
                    ),
                },
            )

    def ensure_can_manage_target_roles(self, actor: User, target: User) -> None:
        """
        Ensure can manage target roles.

        Args:
            actor: Actor.
            target: Target.

        Returns:
            None.

        Raises:
            Exception: Propagates validation, authorization, or infrastructure errors.

        Example:
            >>> ensure_can_manage_target_roles(...)
        """
        self.ensure_permission(actor, Permission.MANAGE_ROLES)

        target_is_admin = self.has_role(target, RoleName.ADMIN)
        actor_is_admin = self.has_role(actor, RoleName.ADMIN)
        if target_is_admin and not actor_is_admin:
            raise AuthorizationException(
                message="Only admins can edit roles for another admin",
                details={"rule": "admin_only_edit_admin_roles"},
            )

    def _coerce_role(self, role: RoleName | str) -> RoleName:
        if isinstance(role, RoleName):
            return role
        role_name = role.lower()
        if role_name not in RoleName._value2member_map_:
            raise ValidationException(message=f"Unknown role: {role}")
        return RoleName(role_name)

    def _coerce_permission(self, permission: Permission | str) -> Permission:
        if isinstance(permission, Permission):
            return permission
        try:
            return Permission(permission)
        except ValueError as exc:
            raise ValidationException(
                message=f"Unknown permission: {permission}"
            ) from exc


def _resolve_bound_argument(
    func: Callable[..., Any],
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
    arg_name: str,
) -> Any | None:
    signature = inspect.signature(func)
    bound = signature.bind_partial(*args, **kwargs)
    return bound.arguments.get(arg_name)


def _resolve_resource_owner_id(resource: Any) -> UUID | str | None:
    if resource is None:
        return None
    if isinstance(resource, (UUID, str)):
        return resource
    if isinstance(resource, dict):
        return (
            resource.get("resource_owner_id")
            or resource.get("owner_id")
            or resource.get("author_id")
            or resource.get("user_id")
        )
    for attr in ("resource_owner_id", "owner_id", "author_id", "user_id"):
        if hasattr(resource, attr):
            value = getattr(resource, attr)
            if value is not None:
                return value
    return None


def require_role(
    required_role: RoleName | str,
    *,
    current_user_arg: str = "current_user",
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    Require role.

    Args:
        required_role: Required role.
        current_user_arg: Current user arg.

    Returns:
        Callable[[Callable[..., Any]], Callable[..., Any]]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> require_role(...)
    """
    authz = AuthorizationService()

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                current_user = _resolve_bound_argument(
                    func, args, kwargs, current_user_arg
                )
                if not isinstance(current_user, User):
                    raise AuthorizationException(message="Current user context missing")
                authz.ensure_role(current_user, required_role)
                logger.info(
                    "Role check passed",
                    extra={
                        "event": "security.authorization.role_check_passed",
                        "required_role": str(required_role),
                        "user_id": str(current_user.id),
                    },
                )
                return await func(*args, **kwargs)

            return async_wrapper

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            current_user = _resolve_bound_argument(func, args, kwargs, current_user_arg)
            if not isinstance(current_user, User):
                raise AuthorizationException(message="Current user context missing")
            authz.ensure_role(current_user, required_role)
            logger.info(
                "Role check passed",
                extra={
                    "event": "security.authorization.role_check_passed",
                    "required_role": str(required_role),
                    "user_id": str(current_user.id),
                },
            )
            return func(*args, **kwargs)

        return sync_wrapper

    return decorator


def require_permission(
    permission: Permission | str,
    *,
    current_user_arg: str = "current_user",
    resource_owner_arg: str | None = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    Require permission.

    Args:
        permission: Permission.
        current_user_arg: Current user arg.
        resource_owner_arg: Resource owner arg.

    Returns:
        Callable[[Callable[..., Any]], Callable[..., Any]]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> require_permission(...)
    """
    authz = AuthorizationService()

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                current_user = _resolve_bound_argument(
                    func, args, kwargs, current_user_arg
                )
                if not isinstance(current_user, User):
                    raise AuthorizationException(message="Current user context missing")

                resource_owner_id: UUID | str | None = None
                if resource_owner_arg is not None:
                    owner_resource = _resolve_bound_argument(
                        func, args, kwargs, resource_owner_arg
                    )
                    resource_owner_id = _resolve_resource_owner_id(owner_resource)

                authz.ensure_permission(
                    current_user,
                    permission,
                    resource_owner_id=resource_owner_id,
                )
                logger.info(
                    "Permission check passed",
                    extra={
                        "event": "security.authorization.permission_check_passed",
                        "required_permission": str(permission),
                        "user_id": str(current_user.id),
                        "resource_owner_id": (
                            str(resource_owner_id)
                            if resource_owner_id is not None
                            else None
                        ),
                    },
                )
                return await func(*args, **kwargs)

            return async_wrapper

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            current_user = _resolve_bound_argument(func, args, kwargs, current_user_arg)
            if not isinstance(current_user, User):
                raise AuthorizationException(message="Current user context missing")

            resource_owner_id: UUID | str | None = None
            if resource_owner_arg is not None:
                owner_resource = _resolve_bound_argument(
                    func, args, kwargs, resource_owner_arg
                )
                resource_owner_id = _resolve_resource_owner_id(owner_resource)

            authz.ensure_permission(
                current_user,
                permission,
                resource_owner_id=resource_owner_id,
            )
            logger.info(
                "Permission check passed",
                extra={
                    "event": "security.authorization.permission_check_passed",
                    "required_permission": str(permission),
                    "user_id": str(current_user.id),
                    "resource_owner_id": (
                        str(resource_owner_id)
                        if resource_owner_id is not None
                        else None
                    ),
                },
            )
            return func(*args, **kwargs)

        return sync_wrapper

    return decorator
