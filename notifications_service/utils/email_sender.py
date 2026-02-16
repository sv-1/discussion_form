"""
Email notification sender. Coordinates DB lookup and email delivery
as a post-persist side effect of notification events.
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.orm import Session

from notifications_service.models.events import NotificationEvent
from notifications_service.models.notification import Notification
from notifications_service.repositories import UserLookupRepository
from notifications_service.utils.db import session_scope
from notifications_service.utils.email import send_email
from notifications_service.utils.logging import get_logger

logger = get_logger(__name__)

_SUBJECT_MAP: dict[str, str] = {
    "comment.created": "New comment on your thread",
    "comment.replied": "Someone replied to your comment",
    "user.mentioned": "You were mentioned in a discussion",
    "like.toggled": "Someone liked your content",
}


class EmailSender:
    """
    Sends email notifications as a fire-and-forget side effect
    after in-app notifications are persisted.
    """

    def __init__(
        self,
        *,
        smtp_host: str,
        smtp_port: int,
        smtp_username: str,
        smtp_password: str,
        smtp_use_tls: bool,
        smtp_from_address: str,
        smtp_from_name: str,
        frontend_base_url: str,
        session_factory: Callable[[], Session],
    ) -> None:
        self._smtp_host = smtp_host
        self._smtp_port = smtp_port
        self._smtp_username = smtp_username
        self._smtp_password = smtp_password
        self._smtp_use_tls = smtp_use_tls
        self._smtp_from_address = smtp_from_address
        self._smtp_from_name = smtp_from_name
        self._frontend_base_url = frontend_base_url
        self._session_factory = session_factory

    async def send_for_notification(
        self,
        *,
        notification: Notification,
        event: NotificationEvent,
    ) -> None:
        """
        Send an email for a single persisted notification.

        Args:
            notification: Persisted notification record.
            event: Source domain event.

        Returns:
            None.

        Example:
            >>> await send_for_notification(...)
        """
        user_email: str | None = None
        try:
            with session_scope(self._session_factory) as db_session:
                user_lookup = UserLookupRepository(db_session)
                user_email = user_lookup.get_user_email(str(notification.user_id))
        except Exception:
            logger.exception(
                "Failed to look up user email for notification",
                extra={"event": "email.lookup_failed", "user_id": str(notification.user_id)},
            )
            return

        if not user_email:
            return

        subject = _SUBJECT_MAP.get(event.name, "New notification")
        link = notification.link or self._frontend_base_url
        text_body = f"{notification.content}\n\nView: {link}"
        html_body = self._render_html(
            content=notification.content,
            link=link,
            subject=subject,
        )

        await send_email(
            smtp_host=self._smtp_host,
            smtp_port=self._smtp_port,
            smtp_username=self._smtp_username,
            smtp_password=self._smtp_password,
            use_tls=self._smtp_use_tls,
            from_address=self._smtp_from_address,
            from_name=self._smtp_from_name,
            to_address=user_email,
            subject=subject,
            html_body=html_body,
            text_body=text_body,
        )

    def _render_html(self, *, content: str, link: str, subject: str) -> str:
        return (
            f"<html><body>"
            f"<h2>{subject}</h2>"
            f"<p>{content}</p>"
            f'<p><a href="{link}">View on Discussion Forum</a></p>'
            f"<hr/>"
            f'<p style="color:#999;font-size:12px;">'
            f"You received this email because you have notifications enabled."
            f"</p>"
            f"</body></html>"
        )
