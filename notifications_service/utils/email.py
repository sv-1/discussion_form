"""
Async email sending utilities using aiosmtplib.
"""

from __future__ import annotations

from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import aiosmtplib

from notifications_service.utils.logging import get_logger

logger = get_logger(__name__)


async def send_email(
    *,
    smtp_host: str,
    smtp_port: int,
    smtp_username: str,
    smtp_password: str,
    use_tls: bool,
    from_address: str,
    from_name: str,
    to_address: str,
    subject: str,
    html_body: str,
    text_body: str,
) -> bool:
    """
    Send a single email. Returns True on success, False on failure (never raises).

    Args:
        smtp_host: SMTP server hostname.
        smtp_port: SMTP server port.
        smtp_username: SMTP authentication username.
        smtp_password: SMTP authentication password.
        use_tls: Whether to use STARTTLS.
        from_address: Sender email address.
        from_name: Sender display name.
        to_address: Recipient email address.
        subject: Email subject.
        html_body: HTML email body.
        text_body: Plain-text fallback body.

    Returns:
        bool: True if sent successfully, False otherwise.

    Example:
        >>> await send_email(...)
    """
    if not smtp_host or not to_address:
        return False

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = f"{from_name} <{from_address}>"
    message["To"] = to_address
    message.attach(MIMEText(text_body, "plain"))
    message.attach(MIMEText(html_body, "html"))

    try:
        await aiosmtplib.send(
            message,
            hostname=smtp_host,
            port=smtp_port,
            username=smtp_username or None,
            password=smtp_password or None,
            use_tls=use_tls,
        )
        logger.info(
            "Email sent",
            extra={"event": "email.sent", "to": to_address, "subject": subject},
        )
        return True
    except Exception:
        logger.exception(
            "Failed to send email",
            extra={"event": "email.send_failed", "to": to_address},
        )
        return False
