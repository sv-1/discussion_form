"""
Notification microservice implementation components.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Path, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from notifications_service.consumers import build_event_consumer
from notifications_service.consumers.base import EventConsumer
from notifications_service.handlers import (
    NotificationEventProcessor,
    NotificationHandlerFactory,
)
from notifications_service.models.api import (
    MessageResponse,
    NotificationResponse,
    NotificationsListResponse,
)
from notifications_service.models.events import NotificationEvent
from notifications_service.repositories import NotificationRepository
from notifications_service.utils.auth import get_current_user_id
from notifications_service.utils.config import get_settings
from notifications_service.utils.db import NotificationDatabase, session_scope
from notifications_service.utils.email_sender import EmailSender
from notifications_service.utils.logging import configure_logging, get_logger
from notifications_service.utils.websocket import WebSocketNotificationPublisher


class ServiceState:
    """
    ServiceState.

    This class encapsulates related behavior for its module layer.
    """

    def __init__(self) -> None:
        self.database: NotificationDatabase | None = None
        self.consumer: EventConsumer | None = None
        self.websocket_publisher: WebSocketNotificationPublisher | None = None
        self.processor: NotificationEventProcessor | None = None


settings = get_settings()
configure_logging(settings.log_level, service_name=settings.service_name)
logger = get_logger(__name__)
state = ServiceState()


def _map_notification(notification: Any) -> NotificationResponse:
    return NotificationResponse(
        id=str(notification.id),
        type=notification.type,
        content=notification.content,
        link=notification.link,
        is_read=bool(notification.is_read),
        created_at=notification.created_at.isoformat(),
    )


def create_app() -> FastAPI:
    """
    Create app.

    Returns:
        FastAPI: Result of the operation.

    Example:
        >>> create_app(...)
    """
    app = FastAPI(title=settings.service_name, version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins_list,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=settings.cors_allow_methods_list,
        allow_headers=settings.cors_allow_headers_list,
    )

    @app.on_event("startup")
    async def startup() -> None:
        logger.info(
            "Starting notification service",
            extra={
                "event": "notification_service.startup",
                "queue_backend": settings.queue_backend,
            },
        )
        state.database = NotificationDatabase(settings.database_url)
        state.database.create_tables()

        state.websocket_publisher = WebSocketNotificationPublisher(
            redis_url=settings.websocket_redis_url,
            channel=settings.websocket_broadcast_channel,
        )
        await state.websocket_publisher.startup()

        email_sender = (
            EmailSender(
                smtp_host=settings.smtp_host,
                smtp_port=settings.smtp_port,
                smtp_username=settings.smtp_username,
                smtp_password=settings.smtp_password,
                smtp_use_tls=settings.smtp_use_tls,
                smtp_from_address=settings.smtp_from_address,
                smtp_from_name=settings.smtp_from_name,
                frontend_base_url=settings.frontend_base_url,
                session_factory=state.database.session_factory,
            )
            if settings.email_notifications_enabled
            else None
        )

        state.processor = NotificationEventProcessor(
            session_factory=state.database.session_factory,
            repository_type=NotificationRepository,
            handler_factory=NotificationHandlerFactory(),
            websocket_publisher=state.websocket_publisher,
            retry_attempts=settings.handler_retry_attempts,
            retry_base_delay_seconds=settings.handler_retry_backoff_seconds,
            subscribed_topics=settings.subscribed_topic_list,
            email_sender=email_sender,
        )
        state.consumer = build_event_consumer(settings=settings)
        await state.consumer.start(state.processor.process_event)
        logger.info(
            "Notification service started",
            extra={"event": "notification_service.started"},
        )

    @app.on_event("shutdown")
    async def shutdown() -> None:
        logger.info(
            "Stopping notification service",
            extra={"event": "notification_service.shutdown"},
        )
        if state.consumer is not None:
            await state.consumer.stop()
            state.consumer = None
        if state.websocket_publisher is not None:
            await state.websocket_publisher.shutdown()
            state.websocket_publisher = None
        if state.database is not None:
            state.database.dispose()
            state.database = None
        logger.info(
            "Notification service stopped",
            extra={"event": "notification_service.stopped"},
        )

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, Any]:
        db_ok = False
        db_error: str | None = None
        queue_ok = False
        queue_error: str | None = None
        websocket_ok = False
        websocket_error: str | None = None

        if state.database is not None:
            try:
                with state.database.session_scope() as session:
                    session.execute(text("SELECT 1"))
                db_ok = True
            except Exception as exc:  # pragma: no cover - safety guard
                db_error = str(exc)

        if state.consumer is not None:
            try:
                queue_ok = await state.consumer.is_healthy()
            except Exception as exc:  # pragma: no cover - safety guard
                queue_error = str(exc)

        if state.websocket_publisher is not None:
            try:
                websocket_ok = await state.websocket_publisher.is_healthy()
            except Exception as exc:  # pragma: no cover - safety guard
                websocket_error = str(exc)

        status = "ok" if db_ok and queue_ok and websocket_ok else "degraded"
        return {
            "status": status,
            "checks": {
                "database": {"ok": db_ok, "error": db_error},
                "queue": {
                    "ok": queue_ok,
                    "error": queue_error,
                    "backend": settings.queue_backend,
                    "key": (
                        settings.redis_queue_key
                        if settings.queue_backend == "redis"
                        else settings.rabbitmq_queue
                    ),
                },
                "websocket_publish": {"ok": websocket_ok, "error": websocket_error},
            },
        }

    @app.post("/events", status_code=202, tags=["notifications"])
    async def ingest_event(event: NotificationEvent) -> dict[str, str]:
        if state.processor is None:
            return {"status": "service_not_ready"}
        await state.processor.process_event(event.model_dump_json())
        return {"status": "accepted"}

    @app.get(
        "/api/v1/users/me/notifications",
        response_model=NotificationsListResponse,
        status_code=status.HTTP_200_OK,
        tags=["notifications"],
    )
    async def list_my_notifications(
        current_user_id: str = Depends(get_current_user_id),
    ) -> NotificationsListResponse:
        if state.database is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Service not ready",
            )
        with session_scope(state.database.session_factory) as db_session:
            repo = NotificationRepository(db_session)
            notifications = repo.get_all(current_user_id, limit=50)
            unread_count = repo.count_unread(current_user_id)
        return NotificationsListResponse(
            items=[_map_notification(item) for item in notifications],
            unread_count=unread_count,
        )

    @app.put(
        "/api/v1/users/me/notifications/read-all",
        response_model=MessageResponse,
        status_code=status.HTTP_200_OK,
        tags=["notifications"],
    )
    async def mark_all_notifications_read(
        current_user_id: str = Depends(get_current_user_id),
    ) -> MessageResponse:
        if state.database is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Service not ready",
            )
        with session_scope(state.database.session_factory) as db_session:
            repo = NotificationRepository(db_session)
            count = repo.mark_all_read(current_user_id)
        return MessageResponse(message=f"{count} notification(s) marked as read")

    @app.put(
        "/api/v1/users/me/notifications/{notification_id}/read",
        response_model=NotificationResponse,
        status_code=status.HTTP_200_OK,
        tags=["notifications"],
    )
    async def mark_notification_read(
        notification_id: UUID = Path(...),
        current_user_id: str = Depends(get_current_user_id),
    ) -> NotificationResponse:
        if state.database is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Service not ready",
            )
        with session_scope(state.database.session_factory) as db_session:
            repo = NotificationRepository(db_session)
            notification = repo.get_by_id(str(notification_id))
            if notification is None or str(notification.user_id) != current_user_id:
                notification = None
            else:
                notification = repo.mark_read(str(notification_id))
        if notification is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notification not found",
            )
        return _map_notification(notification)

    return app


app = create_app()
