"""
Shared utility helpers, decorators, and context managers.
"""

from __future__ import annotations

import asyncio
import inspect
from functools import wraps
from threading import Lock
from time import perf_counter, sleep, time
from typing import TYPE_CHECKING, Any, Callable, TypeVar
from uuid import UUID

from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import (
    AuthenticationException,
    AuthorizationException,
    BaseAPIException,
    ValidationException,
)
from app.core.logging import get_logger
from app.core.security import ACCESS_TOKEN_TYPE, validate_token

if TYPE_CHECKING:
    from app.services.authorization_service import RoleName

logger = get_logger(__name__)
F = TypeVar("F", bound=Callable[..., Any])

_login_attempts: dict[str, list[float]] = {}
_rate_limit_lock = Lock()
_generic_rate_limits: dict[str, list[float]] = {}
_cache_lock = Lock()
_cache_store: dict[str, tuple[float, Any]] = {}


def _resolve_argument(
    func: Callable[..., Any],
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
    arg_name: str,
) -> Any | None:
    if arg_name in kwargs:
        return kwargs[arg_name]

    signature = inspect.signature(func)
    parameters = list(signature.parameters.keys())
    if arg_name in parameters:
        idx = parameters.index(arg_name)
        if idx < len(args):
            return args[idx]

    return None


def _resolve_bound_arguments(
    func: Callable[..., Any], args: tuple[Any, ...], kwargs: dict[str, Any]
) -> dict[str, Any]:
    signature = inspect.signature(func)
    bound = signature.bind_partial(*args, **kwargs)
    return dict(bound.arguments)


def _build_call_key(
    func: Callable[..., Any], args: tuple[Any, ...], kwargs: dict[str, Any]
) -> str:
    serializable_args = tuple(repr(arg) for arg in args)
    serializable_kwargs = tuple(
        sorted((str(key), repr(value)) for key, value in kwargs.items())
    )
    return f"{func.__module__}.{func.__qualname__}:{serializable_args}:{serializable_kwargs}"


def _resolve_owner_id(resource: Any, resource_type: str) -> UUID | str | None:
    if resource is None:
        return None
    if isinstance(resource, (UUID, str)):
        return resource
    if isinstance(resource, dict):
        for key in (
            "resource_owner_id",
            "owner_id",
            "author_id",
            "user_id",
            f"{resource_type}_owner_id",
        ):
            value = resource.get(key)
            if value is not None:
                return value
        return None

    for attr in (
        "resource_owner_id",
        "owner_id",
        "author_id",
        "user_id",
        f"{resource_type}_owner_id",
    ):
        if hasattr(resource, attr):
            value = getattr(resource, attr)
            if value is not None:
                return value
    return None


def _normalize_identity(value: UUID | str | None) -> str | None:
    if value is None:
        return None
    try:
        return str(UUID(str(value)))
    except ValueError:
        return str(value).strip()


def _is_awaitable(value: Any) -> bool:
    return inspect.isawaitable(value)


def _run_sync_or_async(coroutine: Any) -> None:
    if not _is_awaitable(coroutine):
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(coroutine)
    else:
        loop.create_task(coroutine)


def require_auth(
    *,
    token_arg: str = "token",
    expected_type: str = ACCESS_TOKEN_TYPE,
    payload_arg: str | None = "auth_payload",
) -> Callable[[F], F]:
    """
    Require auth.

    Args:
        token_arg: Token arg.
        expected_type: Expected type.
        payload_arg: Payload arg.

    Returns:
        Callable[[F], F]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> require_auth(...)
    """

    def decorator(func: F) -> F:
        if inspect.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                token = _resolve_argument(func, args, kwargs, token_arg)
                if not isinstance(token, str) or not token.strip():
                    raise AuthenticationException(
                        message=f"Missing `{token_arg}` for authentication"
                    )

                payload = validate_token(token.strip(), expected_type=expected_type)
                if payload_arg and payload_arg not in kwargs:
                    kwargs[payload_arg] = payload
                return await func(*args, **kwargs)

            return async_wrapper  # type: ignore[return-value]

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            token = _resolve_argument(func, args, kwargs, token_arg)
            if not isinstance(token, str) or not token.strip():
                raise AuthenticationException(
                    message=f"Missing `{token_arg}` for authentication"
                )

            payload = validate_token(token.strip(), expected_type=expected_type)
            if payload_arg and payload_arg not in kwargs:
                kwargs[payload_arg] = payload
            return func(*args, **kwargs)

        return sync_wrapper  # type: ignore[return-value]

    return decorator


def require_role(
    role: "RoleName" | str,
    *,
    current_user_arg: str = "current_user",
) -> Callable[[F], F]:
    """
    Require role.

    Args:
        role: Role.
        current_user_arg: Current user arg.

    Returns:
        Callable[[F], F]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> require_role(...)
    """
    from app.services.authorization_service import AuthorizationService

    authz = AuthorizationService()

    def decorator(func: F) -> F:
        if inspect.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                current_user = _resolve_argument(func, args, kwargs, current_user_arg)
                if current_user is None:
                    raise AuthorizationException(
                        message=f"Missing `{current_user_arg}` for role validation"
                    )
                authz.ensure_role(current_user, role)
                return await func(*args, **kwargs)

            return async_wrapper  # type: ignore[return-value]

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            current_user = _resolve_argument(func, args, kwargs, current_user_arg)
            if current_user is None:
                raise AuthorizationException(
                    message=f"Missing `{current_user_arg}` for role validation"
                )
            authz.ensure_role(current_user, role)
            return func(*args, **kwargs)

        return sync_wrapper  # type: ignore[return-value]

    return decorator


def rate_limit(
    calls: int,
    period: int,
    *,
    key_arg: str | None = None,
    key_builder: Callable[..., str] | None = None,
) -> Callable[[F], F]:
    """
    Rate limit.

    Args:
        calls: Calls.
        period: Period.
        key_arg: Key arg.
        key_builder: Key builder.

    Returns:
        Callable[[F], F]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> rate_limit(...)
    """
    if calls <= 0 or period <= 0:
        raise ValueError("calls and period must be positive integers")

    def decorator(func: F) -> F:
        def _resolve_key(args: tuple[Any, ...], kwargs: dict[str, Any]) -> str:
            if key_builder is not None:
                return str(key_builder(*args, **kwargs))
            if key_arg is not None:
                value = _resolve_argument(func, args, kwargs, key_arg)
                if value is not None:
                    return str(value)
            return _build_call_key(func, args, kwargs)

        def _check_limit(key: str) -> None:
            now = time()
            with _rate_limit_lock:
                timestamps = _generic_rate_limits.get(key, [])
                filtered = [ts for ts in timestamps if now - ts <= period]
                if len(filtered) >= calls:
                    logger.warning(
                        "Rate limit exceeded",
                        extra={
                            "event": "decorator.rate_limit.exceeded",
                            "key": key,
                            "calls": calls,
                            "period": period,
                        },
                    )
                    raise BaseAPIException(
                        message=f"Rate limit exceeded: maximum {calls} calls per {period} seconds",
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        error_code="rate_limit_exceeded",
                    )
                filtered.append(now)
                _generic_rate_limits[key] = filtered

        if inspect.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                _check_limit(_resolve_key(args, kwargs))
                return await func(*args, **kwargs)

            return async_wrapper  # type: ignore[return-value]

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            _check_limit(_resolve_key(args, kwargs))
            return func(*args, **kwargs)

        return sync_wrapper  # type: ignore[return-value]

    return decorator


def cache_result(
    ttl: int,
    *,
    key_builder: Callable[..., str] | None = None,
) -> Callable[[F], F]:
    """
    Cache result.

    Args:
        ttl: Ttl.
        key_builder: Key builder.

    Returns:
        Callable[[F], F]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> cache_result(...)
    """
    if ttl <= 0:
        raise ValueError("ttl must be a positive integer")

    def decorator(func: F) -> F:
        def _resolve_key(args: tuple[Any, ...], kwargs: dict[str, Any]) -> str:
            if key_builder is not None:
                return str(key_builder(*args, **kwargs))
            return _build_call_key(func, args, kwargs)

        def _get_cached(key: str) -> tuple[bool, Any]:
            now = time()
            with _cache_lock:
                cached = _cache_store.get(key)
                if cached is None:
                    return False, None
                expires_at, value = cached
                if expires_at <= now:
                    _cache_store.pop(key, None)
                    return False, None
                return True, value

        def _set_cached(key: str, value: Any) -> None:
            with _cache_lock:
                _cache_store[key] = (time() + ttl, value)

        if inspect.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                key = _resolve_key(args, kwargs)
                hit, value = _get_cached(key)
                if hit:
                    logger.debug(
                        "Cache hit", extra={"event": "decorator.cache.hit", "key": key}
                    )
                    return value
                result = await func(*args, **kwargs)
                _set_cached(key, result)
                logger.debug(
                    "Cache set",
                    extra={"event": "decorator.cache.set", "key": key, "ttl": ttl},
                )
                return result

            return async_wrapper  # type: ignore[return-value]

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            key = _resolve_key(args, kwargs)
            hit, value = _get_cached(key)
            if hit:
                logger.debug(
                    "Cache hit", extra={"event": "decorator.cache.hit", "key": key}
                )
                return value
            result = func(*args, **kwargs)
            _set_cached(key, result)
            logger.debug(
                "Cache set",
                extra={"event": "decorator.cache.set", "key": key, "ttl": ttl},
            )
            return result

        return sync_wrapper  # type: ignore[return-value]

    return decorator


def log_execution(*, event_name: str | None = None) -> Callable[[F], F]:
    """
    Log execution.

    Args:
        event_name: Event name.

    Returns:
        Callable[[F], F]: Result of the operation.

    Example:
        >>> log_execution(...)
    """

    def decorator(func: F) -> F:
        execution_event = event_name or f"{func.__module__}.{func.__qualname__}"

        if inspect.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                start = perf_counter()
                logger.debug(
                    "Execution start",
                    extra={
                        "event": "decorator.execution.start",
                        "target": execution_event,
                    },
                )
                try:
                    result = await func(*args, **kwargs)
                    return result
                finally:
                    duration_ms = round((perf_counter() - start) * 1000.0, 3)
                    logger.info(
                        "Execution finished",
                        extra={
                            "event": "decorator.execution.finish",
                            "target": execution_event,
                            "duration_ms": duration_ms,
                        },
                    )

            return async_wrapper  # type: ignore[return-value]

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            start = perf_counter()
            logger.debug(
                "Execution start",
                extra={"event": "decorator.execution.start", "target": execution_event},
            )
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                duration_ms = round((perf_counter() - start) * 1000.0, 3)
                logger.info(
                    "Execution finished",
                    extra={
                        "event": "decorator.execution.finish",
                        "target": execution_event,
                        "duration_ms": duration_ms,
                    },
                )

        return sync_wrapper  # type: ignore[return-value]

    return decorator


def retry(
    max_attempts: int,
    delay: int,
    *,
    exceptions: tuple[type[Exception], ...] = (Exception,),
) -> Callable[[F], F]:
    """
    Retry.

    Args:
        max_attempts: Max attempts.
        delay: Delay.
        exceptions: Exceptions.

    Returns:
        Callable[[F], F]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> retry(...)
    """
    if max_attempts <= 0:
        raise ValueError("max_attempts must be positive")
    if delay < 0:
        raise ValueError("delay must be non-negative")

    def decorator(func: F) -> F:
        if inspect.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                last_exc: Exception | None = None
                for attempt in range(1, max_attempts + 1):
                    try:
                        return await func(*args, **kwargs)
                    except exceptions as exc:
                        last_exc = exc
                        logger.warning(
                            "Retryable async execution failed",
                            extra={
                                "event": "decorator.retry.failed_attempt",
                                "attempt": attempt,
                                "max_attempts": max_attempts,
                                "error": str(exc),
                            },
                        )
                        if attempt >= max_attempts:
                            raise
                        if delay:
                            await asyncio.sleep(delay)
                if last_exc is not None:
                    raise last_exc
                raise RuntimeError("Retry failed without captured exception")

            return async_wrapper  # type: ignore[return-value]

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exc: Exception | None = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:
                    last_exc = exc
                    logger.warning(
                        "Retryable execution failed",
                        extra={
                            "event": "decorator.retry.failed_attempt",
                            "attempt": attempt,
                            "max_attempts": max_attempts,
                            "error": str(exc),
                        },
                    )
                    if attempt >= max_attempts:
                        raise
                    if delay:
                        sleep(delay)
            if last_exc is not None:
                raise last_exc
            raise RuntimeError("Retry failed without captured exception")

        return sync_wrapper  # type: ignore[return-value]

    return decorator


def publish_event(
    event_type: str,
    *,
    actor_id_getter: Callable[..., str | None] | None = None,
    payload_getter: Callable[..., dict[str, Any] | None] | None = None,
    thread_id_getter: Callable[..., str | None] | None = None,
    broker_getter: Callable[..., Any] | None = None,
) -> Callable[[F], F]:
    """
    Publish event.

    Args:
        event_type: Event type.
        actor_id_getter: Actor id getter.
        payload_getter: Payload getter.
        thread_id_getter: Thread id getter.
        broker_getter: Broker getter.

    Returns:
        Callable[[F], F]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> publish_event(...)
    """
    if not event_type.strip():
        raise ValueError("event_type is required")

    async def _publish(target: Any, event: Any) -> None:
        broker = target
        if hasattr(target, "publish") and callable(getattr(target, "publish")):
            await target.publish(event)
            return
        if hasattr(target, "event_broker") and hasattr(target.event_broker, "publish"):
            await target.event_broker.publish(event)
            return
        from app.events import get_event_broker

        broker = get_event_broker()
        await broker.publish(event)

    def decorator(func: F) -> F:
        def _actor_id(
            result: Any, args: tuple[Any, ...], kwargs: dict[str, Any]
        ) -> str:
            if actor_id_getter is not None:
                resolved = actor_id_getter(result, *args, **kwargs)
                if resolved:
                    return str(resolved)
            bound = _resolve_bound_arguments(func, args, kwargs)
            current_user = bound.get("current_user")
            if (
                current_user is not None
                and getattr(current_user, "id", None) is not None
            ):
                return str(current_user.id)
            if bound.get("actor_id") is not None:
                return str(bound["actor_id"])
            return "system"

        def _payload(
            result: Any, args: tuple[Any, ...], kwargs: dict[str, Any]
        ) -> dict[str, Any]:
            if payload_getter is not None:
                value = payload_getter(result, *args, **kwargs)
                return value or {}
            if isinstance(result, dict):
                return result
            return {"result": str(result)}

        def _thread_id(
            result: Any, args: tuple[Any, ...], kwargs: dict[str, Any]
        ) -> str | None:
            if thread_id_getter is not None:
                value = thread_id_getter(result, *args, **kwargs)
                return str(value) if value else None
            bound = _resolve_bound_arguments(func, args, kwargs)
            thread_id = bound.get("thread_id")
            return str(thread_id) if thread_id is not None else None

        def _publisher_target(args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
            if broker_getter is not None:
                return broker_getter(*args, **kwargs)
            if args:
                return args[0]
            from app.events import get_event_broker

            return get_event_broker()

        if inspect.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                result = await func(*args, **kwargs)
                from app.events import DomainEvent

                event = DomainEvent(
                    name=event_type,
                    actor_id=_actor_id(result, args, kwargs),
                    thread_id=_thread_id(result, args, kwargs),
                    payload=_payload(result, args, kwargs),
                )
                try:
                    await _publish(_publisher_target(args, kwargs), event)
                except Exception:
                    logger.exception(
                        "Decorator publish_event failed",
                        extra={
                            "event": "decorator.publish_event.failed",
                            "event_type": event_type,
                            "domain_event_id": event.id,
                        },
                    )
                return result

            return async_wrapper  # type: ignore[return-value]

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            result = func(*args, **kwargs)
            from app.events import DomainEvent

            event = DomainEvent(
                name=event_type,
                actor_id=_actor_id(result, args, kwargs),
                thread_id=_thread_id(result, args, kwargs),
                payload=_payload(result, args, kwargs),
            )
            try:
                _run_sync_or_async(_publish(_publisher_target(args, kwargs), event))
            except Exception:
                logger.exception(
                    "Decorator publish_event failed",
                    extra={
                        "event": "decorator.publish_event.failed",
                        "event_type": event_type,
                        "domain_event_id": event.id,
                    },
                )
            return result

        return sync_wrapper  # type: ignore[return-value]

    return decorator


def validate_ownership(
    resource_type: str,
    *,
    current_user_arg: str = "current_user",
    resource_arg: str = "resource",
    owner_id_arg: str | None = None,
    owner_id_getter: Callable[[Any], UUID | str | None] | None = None,
) -> Callable[[F], F]:
    """
    Validate ownership.

    Args:
        resource_type: Resource type.
        current_user_arg: Current user arg.
        resource_arg: Resource arg.
        owner_id_arg: Owner id arg.
        owner_id_getter: Owner id getter.

    Returns:
        Callable[[F], F]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> validate_ownership(...)
    """
    resource_label = resource_type.strip() or "resource"

    def decorator(func: F) -> F:
        def _validate(args: tuple[Any, ...], kwargs: dict[str, Any]) -> None:
            current_user = _resolve_argument(func, args, kwargs, current_user_arg)
            if current_user is None or getattr(current_user, "id", None) is None:
                raise AuthorizationException(
                    message=f"Missing `{current_user_arg}` for ownership validation"
                )

            owner_source = None
            if owner_id_arg is not None:
                owner_source = _resolve_argument(func, args, kwargs, owner_id_arg)
            if owner_source is None:
                owner_source = _resolve_argument(func, args, kwargs, resource_arg)

            owner_id = (
                owner_id_getter(owner_source)
                if owner_id_getter and owner_source is not None
                else None
            )
            if owner_id is None:
                owner_id = _resolve_owner_id(owner_source, resource_label)

            if owner_id is None:
                raise ValidationException(
                    message=f"Unable to resolve {resource_label} ownership"
                )

            current_user_id = _normalize_identity(getattr(current_user, "id"))
            owner_identity = _normalize_identity(owner_id)
            if not current_user_id or not owner_identity:
                raise ValidationException(
                    message=f"Unable to resolve {resource_label} ownership"
                )
            if current_user_id != owner_identity:
                raise AuthorizationException(
                    message=f"You do not own this {resource_label}",
                    details={
                        "resource_type": resource_label,
                        "owner_id": owner_identity,
                        "current_user_id": current_user_id,
                    },
                )

        if inspect.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                _validate(args, kwargs)
                return await func(*args, **kwargs)

            return async_wrapper  # type: ignore[return-value]

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            _validate(args, kwargs)
            return func(*args, **kwargs)

        return sync_wrapper  # type: ignore[return-value]

    return decorator


def password_complexity_required(
    password_arg: str = "credential",
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    Password complexity required.

    Args:
        password_arg: Password arg.

    Returns:
        Callable[[Callable[..., Any]], Callable[..., Any]]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> password_complexity_required(...)
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            password = _resolve_argument(func, args, kwargs, password_arg)
            if not isinstance(password, str):
                raise ValidationException(
                    message=f"Missing `{password_arg}` for complexity validation"
                )

            settings = get_settings()
            issues: list[str] = []
            if len(password) < settings.password_min_length:
                issues.append(f"minimum length is {settings.password_min_length}")
            if not any(ch.islower() for ch in password):
                issues.append("must include a lowercase character")
            if not any(ch.isupper() for ch in password):
                issues.append("must include an uppercase character")
            if not any(ch.isdigit() for ch in password):
                issues.append("must include a digit")
            if all(ch.isalnum() for ch in password):
                issues.append("must include a special character")

            if issues:
                logger.warning(
                    "Password complexity validation failed",
                    extra={
                        "event": "security.password_complexity.failed",
                        "reason": issues,
                    },
                )
                raise ValidationException(
                    message="Password does not meet complexity requirements",
                    details=issues,
                )

            return await func(*args, **kwargs)

        return wrapper

    return decorator


def rate_limit_login_attempts(
    identifier_arg: str = "email",
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    Rate limit login attempts.

    Args:
        identifier_arg: Identifier arg.

    Returns:
        Callable[[Callable[..., Any]], Callable[..., Any]]: Result of the operation.

    Raises:
        Exception: Propagates validation, authorization, or infrastructure errors.

    Example:
        >>> rate_limit_login_attempts(...)
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            identifier = _resolve_argument(func, args, kwargs, identifier_arg)
            if not isinstance(identifier, str) or not identifier.strip():
                identifier = "anonymous"
            key = identifier.lower().strip()

            settings = get_settings()
            max_attempts = settings.login_rate_limit_attempts
            window_seconds = settings.login_rate_limit_window_seconds
            now = time()

            with _rate_limit_lock:
                timestamps = _login_attempts.get(key, [])
                timestamps = [ts for ts in timestamps if now - ts <= window_seconds]
                if len(timestamps) >= max_attempts:
                    logger.warning(
                        "Login rate limit exceeded",
                        extra={
                            "event": "security.login.rate_limited",
                            "identifier": key,
                            "attempts": len(timestamps),
                            "window_seconds": window_seconds,
                        },
                    )
                    raise BaseAPIException(
                        message="Too many login attempts. Please try again later.",
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        error_code="rate_limit_exceeded",
                    )
                _login_attempts[key] = timestamps

            try:
                result = await func(*args, **kwargs)
            except Exception as exc:
                should_count_attempt = isinstance(exc, AuthenticationException)
                if (
                    isinstance(exc, BaseAPIException)
                    and exc.status_code == status.HTTP_401_UNAUTHORIZED
                ):
                    should_count_attempt = True

                if should_count_attempt:
                    with _rate_limit_lock:
                        timestamps = _login_attempts.get(key, [])
                        timestamps.append(now)
                        _login_attempts[key] = timestamps
                raise
            else:
                with _rate_limit_lock:
                    _login_attempts.pop(key, None)
                return result

        return wrapper

    return decorator


def trace_call(func: Callable[..., Any]) -> Callable[..., Any]:
    """
    Trace call.

    Args:
        func: Func.

    Returns:
        Callable[..., Any]: Result of the operation.

    Example:
        >>> trace_call(...)
    """

    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        return func(*args, **kwargs)

    return wrapper
