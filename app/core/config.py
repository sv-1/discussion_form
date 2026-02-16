"""
Core infrastructure configuration and dependency primitives.
"""

from __future__ import annotations

import os
from enum import StrEnum
from threading import Lock
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.logging import build_logging_config


class Environment(StrEnum):
    """
    Environment.

    This class encapsulates related behavior for its module layer.
    """

    DEV = "dev"
    TEST = "test"
    PROD = "prod"


class BaseAppSettings(BaseSettings):
    """
    BaseAppSettings.

    This class encapsulates related behavior for its module layer.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Discussion Form API"
    environment: Environment = Environment.DEV

    database_url: str = "sqlite:///./discussion_form_dev.db"
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_minutes: int = 60 * 24 * 7
    password_reset_token_expire_minutes: int = 30
    email_verification_token_expire_minutes: int = 60 * 24
    jwt_issuer: str = "discussion-form"
    password_min_length: int = 8
    login_rate_limit_attempts: int = 5
    login_rate_limit_window_seconds: int = 300
    comment_max_depth: int = 5

    redis_url: str = "redis://localhost:6379/0"
    redis_queue_url: str = "redis://localhost:6379/1"

    cors_allow_origins: str = "http://localhost:3000"
    cors_allow_credentials: bool = True
    cors_allow_methods: list[str] = Field(default_factory=lambda: ["*"])
    cors_allow_headers: list[str] = Field(default_factory=lambda: ["*"])

    log_level: str = "INFO"
    log_format: str = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"

    @property
    def cors_allow_origins_list(self) -> list[str]:
        """Parse CORS origins from comma-separated string."""
        if isinstance(self.cors_allow_origins, str):
            return [origin.strip() for origin in self.cors_allow_origins.split(",") if origin.strip()]
        return [self.cors_allow_origins]

    @property
    def logging_config(self) -> dict[str, Any]:
        """
        Logging config.

        Returns:
            dict[str, Any]: Result of the operation.

        Example:
            >>> logging_config(...)
        """
        return build_logging_config(self.log_level)


class DevelopmentSettings(BaseAppSettings):
    """
    DevelopmentSettings.

    This class encapsulates related behavior for its module layer.
    """

    environment: Environment = Environment.DEV
    database_url: str = "sqlite:///./discussion_form_dev.db"
    log_level: str = "DEBUG"


class TestSettings(BaseAppSettings):
    """
    TestSettings.

    This class encapsulates related behavior for its module layer.
    """

    environment: Environment = Environment.TEST
    database_url: str = "sqlite:///./discussion_form_test.db"
    redis_url: str = "redis://localhost:6379/1"
    redis_queue_url: str = "redis://localhost:6379/2"
    log_level: str = "WARNING"


class ProductionSettings(BaseAppSettings):
    """
    ProductionSettings.

    This class encapsulates related behavior for its module layer.
    """

    environment: Environment = Environment.PROD
    database_url: str = (
        "postgresql+psycopg://postgres:postgres@postgres:5432/discussion_form"
    )
    redis_url: str = "redis://redis:6379/0"
    redis_queue_url: str = "redis://redis-queue:6379/1"
    log_level: str = "INFO"


class SettingsSingleton:
    """
    SettingsSingleton.

    This class encapsulates related behavior for its module layer.
    """

    _instance: SettingsSingleton | None = None
    _lock: Lock = Lock()
    _settings: BaseAppSettings | None = None

    def __new__(cls) -> SettingsSingleton:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def get_settings(self) -> BaseAppSettings:
        """
        Get settings.

        Returns:
            BaseAppSettings: Result of the operation.

        Example:
            >>> get_settings(...)
        """
        if self._settings is None:
            env = os.getenv("APP_ENV", Environment.DEV.value).lower()
            settings_map: dict[str, type[BaseAppSettings]] = {
                Environment.DEV.value: DevelopmentSettings,
                Environment.TEST.value: TestSettings,
                Environment.PROD.value: ProductionSettings,
            }
            settings_class = settings_map.get(env, DevelopmentSettings)
            self._settings = settings_class()
        return self._settings

    def reset(self) -> None:
        """
        Reset.

        Returns:
            None.

        Example:
            >>> reset(...)
        """
        self._settings = None


def get_settings() -> BaseAppSettings:
    """
    Get settings.

    Returns:
        BaseAppSettings: Result of the operation.

    Example:
        >>> get_settings(...)
    """
    return SettingsSingleton().get_settings()


settings = get_settings()
