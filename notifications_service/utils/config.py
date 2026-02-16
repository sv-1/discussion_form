"""
Shared utility helpers, decorators, and context managers.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class NotificationSettings(BaseSettings):
    """
    NotificationSettings.

    This class encapsulates related behavior for its module layer.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    service_name: str = Field(
        default="Notifications Service",
        validation_alias=AliasChoices("NOTIFY_SERVICE_NAME", "SERVICE_NAME"),
    )
    app_env: str = Field(default="dev", validation_alias=AliasChoices("APP_ENV"))
    log_level: str = Field(
        default="INFO", validation_alias=AliasChoices("NOTIFY_LOG_LEVEL", "LOG_LEVEL")
    )
    jwt_secret: str = Field(
        default="change-me", validation_alias=AliasChoices("JWT_SECRET")
    )
    jwt_algorithm: str = Field(
        default="HS256", validation_alias=AliasChoices("JWT_ALGORITHM")
    )
    jwt_issuer: str = Field(
        default="discussion-form", validation_alias=AliasChoices("JWT_ISSUER")
    )
    cors_allow_origins: str = Field(
        default="http://localhost:3000,http://localhost:5173",
        validation_alias=AliasChoices("CORS_ALLOW_ORIGINS"),
    )
    cors_allow_credentials: bool = Field(
        default=True,
        validation_alias=AliasChoices("CORS_ALLOW_CREDENTIALS"),
    )
    cors_allow_methods: str = Field(
        default="*",
        validation_alias=AliasChoices("CORS_ALLOW_METHODS"),
    )
    cors_allow_headers: str = Field(
        default="*",
        validation_alias=AliasChoices("CORS_ALLOW_HEADERS"),
    )

    database_url: str = Field(
        default="postgresql+psycopg://discussion_user:discussion_pass@postgres:5432/discussion_db",
        validation_alias=AliasChoices("NOTIFICATIONS_DATABASE_URL", "DATABASE_URL"),
    )

    queue_backend: Literal["redis", "rabbitmq"] = Field(
        default="redis",
        validation_alias=AliasChoices("NOTIFY_QUEUE_BACKEND", "QUEUE_BACKEND"),
    )
    redis_url: str = Field(
        default="redis://redis-queue:6379/1",
        validation_alias=AliasChoices(
            "NOTIFY_REDIS_URL", "REDIS_QUEUE_URL", "REDIS_URL"
        ),
    )
    redis_queue_key: str = Field(
        default="notifications:events",
        validation_alias=AliasChoices("NOTIFY_REDIS_QUEUE_KEY"),
    )
    redis_dead_letter_key: str = Field(
        default="notifications:events:dead_letter",
        validation_alias=AliasChoices("NOTIFY_REDIS_DEAD_LETTER_KEY"),
    )
    redis_processing_key: str = Field(
        default="notifications:events:processing",
        validation_alias=AliasChoices("NOTIFY_REDIS_PROCESSING_KEY"),
    )
    redis_processed_key_prefix: str = Field(
        default="notifications:events:processed:",
        validation_alias=AliasChoices("NOTIFY_REDIS_PROCESSED_KEY_PREFIX"),
    )
    redis_processed_ttl_seconds: int = Field(
        default=60 * 60 * 24,
        validation_alias=AliasChoices("NOTIFY_REDIS_PROCESSED_TTL_SECONDS"),
    )
    subscribed_topics: str = Field(
        default="thread.created,comment.created,comment.replied,user.mentioned,like.toggled",
        validation_alias=AliasChoices("NOTIFY_SUBSCRIBED_TOPICS"),
    )

    rabbitmq_url: str = Field(
        default="amqp://guest:guest@rabbitmq:5672/",
        validation_alias=AliasChoices("NOTIFY_RABBITMQ_URL", "RABBITMQ_URL"),
    )
    rabbitmq_queue: str = Field(
        default="notifications.events",
        validation_alias=AliasChoices("NOTIFY_RABBITMQ_QUEUE"),
    )

    websocket_redis_url: str = Field(
        default="redis://redis:6379/0",
        validation_alias=AliasChoices("NOTIFY_WS_REDIS_URL", "REDIS_URL"),
    )
    websocket_broadcast_channel: str = Field(
        default="ws:broadcast",
        validation_alias=AliasChoices("NOTIFY_WS_CHANNEL"),
    )
    handler_retry_attempts: int = Field(
        default=3,
        validation_alias=AliasChoices("NOTIFY_HANDLER_RETRY_ATTEMPTS"),
    )
    handler_retry_backoff_seconds: float = Field(
        default=0.5,
        validation_alias=AliasChoices("NOTIFY_HANDLER_RETRY_BACKOFF_SECONDS"),
    )
    consumer_retry_attempts: int = Field(
        default=3,
        validation_alias=AliasChoices("NOTIFY_CONSUMER_RETRY_ATTEMPTS"),
    )

    # Email / SMTP settings
    smtp_host: str = Field(
        default="", validation_alias=AliasChoices("SMTP_HOST")
    )
    smtp_port: int = Field(
        default=587, validation_alias=AliasChoices("SMTP_PORT")
    )
    smtp_username: str = Field(
        default="", validation_alias=AliasChoices("SMTP_USERNAME")
    )
    smtp_password: str = Field(
        default="", validation_alias=AliasChoices("SMTP_PASSWORD")
    )
    smtp_use_tls: bool = Field(
        default=True, validation_alias=AliasChoices("SMTP_USE_TLS")
    )
    smtp_from_address: str = Field(
        default="noreply@discussionforum.com",
        validation_alias=AliasChoices("SMTP_FROM_ADDRESS"),
    )
    smtp_from_name: str = Field(
        default="Discussion Forum",
        validation_alias=AliasChoices("SMTP_FROM_NAME"),
    )
    email_notifications_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices("EMAIL_NOTIFICATIONS_ENABLED"),
    )
    frontend_base_url: str = Field(
        default="http://localhost:3000",
        validation_alias=AliasChoices("FRONTEND_BASE_URL"),
    )

    @property
    def subscribed_topic_list(self) -> list[str]:
        """
        Subscribed topic list.

        Returns:
            list[str]: Result of the operation.

        Example:
            >>> subscribed_topic_list(...)
        """
        return [
            topic.strip()
            for topic in str(self.subscribed_topics).split(",")
            if topic.strip()
        ]

    @property
    def cors_allow_origins_list(self) -> list[str]:
        """
        Cors allow origins list.

        Returns:
            list[str]: Result of the operation.

        Example:
            >>> cors_allow_origins_list(...)
        """
        return [
            origin.strip()
            for origin in str(self.cors_allow_origins).split(",")
            if origin.strip()
        ]

    @property
    def cors_allow_methods_list(self) -> list[str]:
        """
        Cors allow methods list.

        Returns:
            list[str]: Result of the operation.

        Example:
            >>> cors_allow_methods_list(...)
        """
        return [
            item.strip() for item in str(self.cors_allow_methods).split(",") if item.strip()
        ] or ["*"]

    @property
    def cors_allow_headers_list(self) -> list[str]:
        """
        Cors allow headers list.

        Returns:
            list[str]: Result of the operation.

        Example:
            >>> cors_allow_headers_list(...)
        """
        return [
            item.strip() for item in str(self.cors_allow_headers).split(",") if item.strip()
        ] or ["*"]


@lru_cache(maxsize=1)
def get_settings() -> NotificationSettings:
    """
    Get settings.

    Returns:
        NotificationSettings: Result of the operation.

    Example:
        >>> get_settings(...)
    """
    return NotificationSettings()
