"""
Notification microservice implementation components.
"""

from notifications_service.consumers.base import EventConsumer
from notifications_service.consumers.rabbitmq_consumer import RabbitMQEventConsumer
from notifications_service.consumers.redis_consumer import RedisEventConsumer
from notifications_service.utils.config import NotificationSettings


def build_event_consumer(*, settings: NotificationSettings) -> EventConsumer:
    """
    Build event consumer.

    Args:
        settings: Settings.

    Returns:
        EventConsumer: Result of the operation.

    Example:
        >>> build_event_consumer(...)
    """
    if settings.queue_backend == "rabbitmq":
        return RabbitMQEventConsumer(
            rabbitmq_url=settings.rabbitmq_url,
            queue_name=settings.rabbitmq_queue,
        )

    return RedisEventConsumer(
        redis_url=settings.redis_url,
        queue_key=settings.redis_queue_key,
        processing_key=settings.redis_processing_key,
        dead_letter_key=settings.redis_dead_letter_key,
        processed_key_prefix=settings.redis_processed_key_prefix,
        processed_ttl_seconds=settings.redis_processed_ttl_seconds,
        max_attempts=settings.consumer_retry_attempts,
    )


__all__ = [
    "EventConsumer",
    "RabbitMQEventConsumer",
    "RedisEventConsumer",
    "build_event_consumer",
]
