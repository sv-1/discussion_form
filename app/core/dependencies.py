"""
Core infrastructure configuration and dependency primitives.
"""

from collections.abc import Generator
from contextlib import contextmanager
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.database import new_session
from app.core.exceptions import AuthenticationException
from app.core.security import (
    ACCESS_TOKEN_TYPE,
    oauth2_scheme,
    optional_oauth2_scheme,
    validate_token,
)
from app.events import DomainEventBroker, get_event_broker
from app.models.user import User
from app.repositories.comment_repository import CommentRepository
from app.repositories.like_repository import LikeRepository
from app.repositories.moderation_queue_repository import ModerationQueueRepository
from app.repositories.role_repository import RoleRepository
from app.repositories.thread_repository import ThreadRepository
from app.repositories.user_repository import UserRepository
from app.services.admin_service import AdminService
from app.services.auth_service import AuthService
from app.services.authorization_service import (
    AuthorizationService,
    Permission,
    RoleName,
)
from app.services.comment_service import CommentService
from app.services.moderator_service import ModeratorService
from app.services.search_service import SearchService
from app.services.thread_service import ThreadService
from app.services.user_service import UserService


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """
    Session scope.

    Returns:
        Generator[Session, None, None]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> session_scope(...)
    """
    session = new_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Generator[Session, None, None]:
    """
    Get db.

    Returns:
        Generator[Session, None, None]: Result of the operation.

    Example:
        >>> get_db(...)
    """
    with session_scope() as session:
        yield session


def get_user_repository(db: Session = Depends(get_db)) -> UserRepository:
    """
    Get user repository.

    Args:
        db: Db.

    Returns:
        UserRepository: Result of the operation.

    Example:
        >>> get_user_repository(...)
    """
    return UserRepository(db)


def get_role_repository(db: Session = Depends(get_db)) -> RoleRepository:
    """
    Get role repository.

    Args:
        db: Db.

    Returns:
        RoleRepository: Result of the operation.

    Example:
        >>> get_role_repository(...)
    """
    return RoleRepository(db)


def get_thread_repository(db: Session = Depends(get_db)) -> ThreadRepository:
    """
    Get thread repository.

    Args:
        db: Db.

    Returns:
        ThreadRepository: Result of the operation.

    Example:
        >>> get_thread_repository(...)
    """
    return ThreadRepository(db)


def get_comment_repository(db: Session = Depends(get_db)) -> CommentRepository:
    """
    Get comment repository.

    Args:
        db: Db.

    Returns:
        CommentRepository: Result of the operation.

    Example:
        >>> get_comment_repository(...)
    """
    return CommentRepository(db)


def get_like_repository(db: Session = Depends(get_db)) -> LikeRepository:
    """
    Get like repository.

    Args:
        db: Db.

    Returns:
        LikeRepository: Result of the operation.

    Example:
        >>> get_like_repository(...)
    """
    return LikeRepository(db)


def get_moderation_queue_repository(
    db: Session = Depends(get_db),
) -> ModerationQueueRepository:
    """
    Get moderation queue repository.

    Args:
        db: Db.

    Returns:
        ModerationQueueRepository: Result of the operation.

    Example:
        >>> get_moderation_queue_repository(...)
    """
    return ModerationQueueRepository(db)


def get_auth_service(db: Session = Depends(get_db)) -> AuthService:
    """
    Get auth service.

    Args:
        db: Db.

    Returns:
        AuthService: Result of the operation.

    Example:
        >>> get_auth_service(...)
    """
    return AuthService(db)


def get_user_service(
    user_repository: UserRepository = Depends(get_user_repository),
    thread_repository: ThreadRepository = Depends(get_thread_repository),
) -> UserService:
    """
    Get user service.

    Args:
        user_repository: User repository.
        thread_repository: Thread repository.

    Returns:
        UserService: Result of the operation.

    Example:
        >>> get_user_service(...)
    """
    return UserService(user_repository=user_repository, thread_repository=thread_repository)


def get_authorization_service() -> AuthorizationService:
    """
    Get authorization service.

    Returns:
        AuthorizationService: Result of the operation.

    Example:
        >>> get_authorization_service(...)
    """
    return AuthorizationService()


def get_domain_event_broker() -> DomainEventBroker:
    """
    Get domain event broker.

    Returns:
        DomainEventBroker: Result of the operation.

    Example:
        >>> get_domain_event_broker(...)
    """
    return get_event_broker()


def get_thread_service(
    thread_repository: ThreadRepository = Depends(get_thread_repository),
    comment_repository: CommentRepository = Depends(get_comment_repository),
    like_repository: LikeRepository = Depends(get_like_repository),
    authorization_service: AuthorizationService = Depends(get_authorization_service),
    event_broker: DomainEventBroker = Depends(get_domain_event_broker),
    queue_repository: ModerationQueueRepository = Depends(
        get_moderation_queue_repository
    ),
    user_repository: UserRepository = Depends(get_user_repository),
) -> ThreadService:
    """
    Get thread service.

    Args:
        thread_repository: Thread repository.
        comment_repository: Comment repository.
        like_repository: Like repository.
        authorization_service: Authorization service.
        event_broker: Event broker.
        queue_repository: Moderation queue repository.
        user_repository: User repository.

    Returns:
        ThreadService: Result of the operation.

    Example:
        >>> get_thread_service(...)
    """
    return ThreadService(
        authorization_service=authorization_service,
        thread_repository=thread_repository,
        comment_repository=comment_repository,
        like_repository=like_repository,
        event_broker=event_broker,
        queue_repository=queue_repository,
        user_repository=user_repository,
    )


def get_comment_service(
    comment_repository: CommentRepository = Depends(get_comment_repository),
    thread_repository: ThreadRepository = Depends(get_thread_repository),
    like_repository: LikeRepository = Depends(get_like_repository),
    authorization_service: AuthorizationService = Depends(get_authorization_service),
    event_broker: DomainEventBroker = Depends(get_domain_event_broker),
) -> CommentService:
    """
    Get comment service.

    Args:
        comment_repository: Comment repository.
        thread_repository: Thread repository.
        like_repository: Like repository.
        authorization_service: Authorization service.
        event_broker: Event broker.

    Returns:
        CommentService: Result of the operation.

    Example:
        >>> get_comment_service(...)
    """
    return CommentService(
        authorization_service=authorization_service,
        comment_repository=comment_repository,
        thread_repository=thread_repository,
        like_repository=like_repository,
        event_broker=event_broker,
    )


def get_search_service(
    thread_repository: ThreadRepository = Depends(get_thread_repository),
) -> SearchService:
    """
    Get search service.

    Args:
        thread_repository: Thread repository.

    Returns:
        SearchService: Result of the operation.

    Example:
        >>> get_search_service(...)
    """
    return SearchService(thread_repository=thread_repository)


def get_admin_service(
    user_repository: UserRepository = Depends(get_user_repository),
    role_repository: RoleRepository = Depends(get_role_repository),
    authorization_service: AuthorizationService = Depends(get_authorization_service),
) -> AdminService:
    """
    Get admin service.

    Args:
        user_repository: User repository.
        role_repository: Role repository.
        authorization_service: Authorization service.

    Returns:
        AdminService: Result of the operation.

    Example:
        >>> get_admin_service(...)
    """
    return AdminService(
        authorization_service=authorization_service,
        user_repository=user_repository,
        role_repository=role_repository,
    )


def get_moderator_service(
    queue_repository: ModerationQueueRepository = Depends(
        get_moderation_queue_repository
    ),
    thread_repository: ThreadRepository = Depends(get_thread_repository),
    authorization_service: AuthorizationService = Depends(get_authorization_service),
) -> ModeratorService:
    """
    Get moderator service.

    Args:
        queue_repository: Moderation queue repository.
        thread_repository: Thread repository.
        authorization_service: Authorization service.

    Returns:
        ModeratorService: Result of the operation.

    Example:
        >>> get_moderator_service(...)
    """
    return ModeratorService(
        authorization_service=authorization_service,
        queue_repository=queue_repository,
        thread_repository=thread_repository,
    )


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    user_repository: UserRepository = Depends(get_user_repository),
) -> User:
    """
    Get current user.

    Args:
        token: Token.
        user_repository: User repository.

    Returns:
        User: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> await get_current_user(...)
    """
    payload = validate_token(token, expected_type=ACCESS_TOKEN_TYPE)
    subject = payload.get("sub")

    try:
        user_id = UUID(str(subject))
    except ValueError as exc:
        raise AuthenticationException(message="Token subject is malformed") from exc

    user = await user_repository.get_by_id(user_id)
    if user is None:
        raise AuthenticationException(message="User not found for token")
    if not user.is_active:
        raise AuthenticationException(message="User is inactive")
    return user


async def get_optional_current_user(
    token: str | None = Depends(optional_oauth2_scheme),
    user_repository: UserRepository = Depends(get_user_repository),
) -> User | None:
    """
    Get optional current user.

    Args:
        token: Token.
        user_repository: User repository.

    Returns:
        User | None: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> await get_optional_current_user(...)
    """
    if not token:
        return None

    payload = validate_token(token, expected_type=ACCESS_TOKEN_TYPE)
    subject = payload.get("sub")

    try:
        user_id = UUID(str(subject))
    except ValueError as exc:
        raise AuthenticationException(message="Token subject is malformed") from exc

    user = await user_repository.get_by_id(user_id)
    if user is None:
        raise AuthenticationException(message="User not found for token")
    if not user.is_active:
        raise AuthenticationException(message="User is inactive")
    return user


def require_role_dependency(required_role: RoleName | str):
    """
    Require role dependency.

    Args:
        required_role: Required role.

    Returns:
        None.

    Example:
        >>> require_role_dependency(...)
    """

    async def dependency(
        current_user: User = Depends(get_current_user),
        authorization_service: AuthorizationService = Depends(
            get_authorization_service
        ),
    ) -> User:
        authorization_service.ensure_role(current_user, required_role)
        return current_user

    return dependency


def require_permission_dependency(
    permission: Permission | str,
    *,
    resource_owner_param: str | None = None,
):
    """
    Require permission dependency.

    Args:
        permission: Permission.
        resource_owner_param: Resource owner param.

    Returns:
        None.

    Example:
        >>> require_permission_dependency(...)
    """

    async def dependency(
        request: Request,
        current_user: User = Depends(get_current_user),
        authorization_service: AuthorizationService = Depends(
            get_authorization_service
        ),
    ) -> User:
        resource_owner_id = None
        if resource_owner_param:
            resource_owner_id = request.path_params.get(resource_owner_param)
            if resource_owner_id is None:
                resource_owner_id = request.query_params.get(resource_owner_param)

        authorization_service.ensure_permission(
            current_user,
            permission,
            resource_owner_id=resource_owner_id,
        )
        return current_user

    return dependency
