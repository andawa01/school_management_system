"""Transactional email delivery.

When ``RESEND_API_KEY`` is set, mail goes through the Resend HTTP API.
Without a key, password reset links are written to the log in DEBUG so the
flow can be tested on a local machine.
"""

import html
import logging
from urllib.parse import quote

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"
PASSWORD_RESET_SUBJECT = "Reset your Pinecrest Academy password"  # noqa: S105


def build_password_reset_url(raw_token: str) -> str:
    base_url = settings.FRONTEND_URL.rstrip("/")
    return f"{base_url}/auth/reset-password?token={quote(raw_token)}"


def _password_reset_bodies(reset_url: str, expires_minutes: int) -> tuple[str, str]:
    safe_url = html.escape(reset_url, quote=True)
    text = (
        "Hello,\n\n"
        "We received a request to reset your Pinecrest Academy password.\n\n"
        f"Open this link to set a new password:\n{reset_url}\n\n"
        f"This link works once and expires in {expires_minutes} minutes.\n"
        "If you did not ask for this, you can ignore this email.\n\n"
        "Pinecrest Academy\n"
    )
    html_body = "\n".join(
        [
            "<!doctype html>",
            '<html lang="en">',
            '<body style="margin:0;padding:24px;background:#f5f0eb;',
            'font-family:Arial,sans-serif;color:#0c2340;">',
            '<div style="max-width:520px;margin:0 auto;background:#ffffff;',
            'border-radius:12px;padding:32px;border:1px solid #e2e8f0;">',
            '<p style="margin:0 0 8px;font-size:12px;letter-spacing:0.12em;',
            'text-transform:uppercase;color:#1665d8;font-weight:700;">',
            "Pinecrest Academy</p>",
            '<h1 style="margin:0 0 16px;font-size:22px;color:#0c2340;">',
            "Reset your password</h1>",
            '<p style="margin:0 0 20px;font-size:15px;line-height:1.6;',
            'color:#334155;">We received a request to reset your password. ',
            "Click the button below to choose a new password.</p>",
            '<p style="margin:0 0 24px;">',
            f'<a href="{safe_url}" style="display:inline-block;',
            "background:#1665d8;color:#ffffff;text-decoration:none;",
            'font-weight:600;padding:12px 20px;border-radius:8px;">',
            "Reset password</a>",
            "</p>",
            '<p style="margin:0 0 12px;font-size:13px;line-height:1.6;',
            'color:#475569;">If the button does not work, copy this link ',
            "into your browser:<br />",
            f'<a href="{safe_url}" style="color:#1665d8;',
            f'word-break:break-all;">{safe_url}</a></p>',
            '<p style="margin:0;font-size:13px;line-height:1.6;',
            'color:#64748b;">This link works once and expires in ',
            f"{expires_minutes} minutes. If you did not ask for this, you can ",
            "ignore this email.</p>",
            "</div>",
            "</body>",
            "</html>",
        ]
    )
    return text, html_body


async def send_email(
    *,
    to_email: str,
    subject: str,
    text: str,
    html_body: str,
) -> bool:
    """Send one email through Resend. Return True when the API accepts it."""

    if not settings.RESEND_API_KEY:
        logger.info(
            "email_not_sent_no_provider",
            extra={"to_email": to_email, "subject": subject},
        )
        return False

    payload = {
        "from": settings.EMAIL_FROM,
        "to": [to_email],
        "subject": subject,
        "text": text,
        "html": html_body,
    }
    headers = {
        "Authorization": f"Bearer {settings.RESEND_API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=settings.EMAIL_TIMEOUT_SECONDS) as client:
            response = await client.post(
                RESEND_API_URL,
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
    except Exception:
        logger.exception(
            "email_send_failed",
            extra={"to_email": to_email, "subject": subject},
        )
        return False

    logger.info("email_sent", extra={"to_email": to_email, "subject": subject})
    return True


async def send_password_reset_email(
    *,
    to_email: str,
    raw_token: str,
) -> bool:
    """Send the reset link. In DEBUG, log the link when no provider is set."""

    reset_url = build_password_reset_url(raw_token)
    expires_minutes = settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
    text, html_body = _password_reset_bodies(reset_url, expires_minutes)

    sent = await send_email(
        to_email=to_email,
        subject=PASSWORD_RESET_SUBJECT,
        text=text,
        html_body=html_body,
    )

    if not sent and settings.DEBUG:
        logger.info(
            "password_reset_link_created",
            extra={"to_email": to_email, "reset_url": reset_url},
        )

    return sent
