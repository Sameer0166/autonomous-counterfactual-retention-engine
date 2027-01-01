"""Transactional email: Windmill webhook (allow-listed HTTPS) with verified-TLS SMTP fallback."""
import logging
import smtplib
import ssl
import threading
from email.message import EmailMessage

import requests

from app.config import get_int, get_list, get_setting
from app.logging_utils import log_event
from app.security import is_safe_webhook_url


def _smtp_settings() -> tuple[str, int, str, str, str]:
    user = get_setting("SMTP_USER")
    return (
        get_setting("SMTP_HOST"),
        get_int("SMTP_PORT", 587),
        user,
        get_setting("SMTP_PASS").replace(" ", ""),
        get_setting("SMTP_FROM", user),
    )


def is_configured() -> bool:
    host, _, user, password, _ = _smtp_settings()
    return bool(get_setting("WINDMILL_WEBHOOK_URL") or (host and user and password))


def _send_smtp(recipient: str, subject: str, body: str) -> bool:
    host, port, user, password, sender = _smtp_settings()
    if not (host and user and password):
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, sender or user, recipient
    msg.set_content(body)
    context = ssl.create_default_context()  # verifies the server certificate and hostname
    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=10, context=context) as server:
                server.login(user, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=10) as server:
                server.starttls(context=context)
                server.login(user, password)
                server.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException) as exc:
        log_event("mail.smtp_failed", logging.ERROR, error=type(exc).__name__)
        return False


def _post_webhook(payload: dict) -> bool:
    url = get_setting("WINDMILL_WEBHOOK_URL")
    if not url:
        return False
    allowed = get_list("WEBHOOK_ALLOWED_HOSTS", "app.windmill.dev")
    if not is_safe_webhook_url(url, allowed):
        log_event("mail.webhook_blocked", logging.WARNING, reason="url not https/allow-listed/public")
        return False
    headers = {}
    token = get_setting("WINDMILL_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=6, allow_redirects=False)
    except requests.RequestException as exc:
        log_event("mail.webhook_failed", logging.ERROR, error=type(exc).__name__)
        return False
    return 200 <= resp.status_code < 300


def dispatch(event_type: str, username: str, recipient_email: str, subject: str, body: str) -> bool:
    payload = {
        "event_type": event_type,
        "username": username,
        "recipient_email": recipient_email,
        "subject": subject,
        "body": body,
        "meta": {},
    }
    sent = _post_webhook(payload) or _send_smtp(recipient_email, subject, body)
    # Message bodies can hold one-time codes, so only the event itself is logged.
    log_event("mail.dispatched" if sent else "mail.not_delivered", event_type=event_type, username=username)
    return sent


def notify(**message) -> None:
    """Send in the background: no UI lag, and timing does not reveal whether an account exists."""
    threading.Thread(target=dispatch, kwargs=message, daemon=True).start()
