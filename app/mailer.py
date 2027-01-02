"""Transactional email: Windmill webhook (allow-listed HTTPS) with verified-TLS SMTP fallback."""
import html as html_lib
import logging
import smtplib
import ssl
import threading
from email.message import EmailMessage
from urllib.parse import urlsplit

import requests

from app.config import get_int, get_list, get_setting
from app.logging_utils import log_event, log_exception
from app.security import is_safe_webhook_url

DEFAULT_APP_URL = "https://autonomous-counterfactual-retention-engine-etisy7ieaouqvlanhs9.streamlit.app"
_LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


def app_url() -> str:
    """The link put in emails. Taken from settings only, never from the visitor's request."""
    url = get_setting("APP_PUBLIC_URL", DEFAULT_APP_URL)
    try:
        parts = urlsplit(url)
    except ValueError:
        return DEFAULT_APP_URL
    usable = parts.scheme in ("http", "https") and parts.netloc and not any(c.isspace() for c in url)
    return url if usable else DEFAULT_APP_URL


def welcome_email(username: str, display_name: str, role: str) -> tuple[str, str, str]:
    """Subject, plain text and HTML for a new account. Never pass it a password or any other secret."""
    url = app_url()
    tips = [
        ("Load Sample CRM Dataset", "One click on the Analytics & ROI tab shows you the engine at work."),
        ("Score Live Events", "Open Live Event Scorer, pick a preset and see who is worth an offer."),
        ("Save Scenarios", "Set your budget and offer cost, then keep the plan with Save Scenario."),
    ]
    note = ""
    if role == "viewer":
        note = ("Your account is view-only for now, so you can explore the sample data. "
                "Scoring and saving need analyst access, which an admin can give you.")
    ignore = "If you didn't create this account, you can safely ignore this email."

    numbered = "\n".join(f"{n}. {title}: {text}" for n, (title, text) in enumerate(tips, 1))
    text = "\n\n".join(part for part in [
        f"Hi {display_name},",
        "Welcome to Causal Retention Workbench, we're glad you're here!\n"
        f"Your account @{username} is ready.",
        f"Sign in: {url}",
        f"Three good first steps:\n{numbered}",
        note,
        f"{ignore}\n\nCausal Retention Workbench",
    ] if part)

    esc = html_lib.escape  # escapes quotes too, so values are safe inside attributes
    items = "".join(f'<li style="margin-bottom:10px;"><b>{esc(t)}</b><br>{esc(d)}</li>' for t, d in tips)
    note_html = f'<p style="background:#FEF3C7;padding:12px;border-radius:8px;">{esc(note)}</p>' if note else ""
    html = f"""<!doctype html>
<html><body style="margin:0;padding:24px;background:#F1F5F9;font-family:Arial,Helvetica,sans-serif;color:#0F172A;">
<div style="max-width:560px;margin:0 auto;background:#FFFFFF;border-radius:12px;overflow:hidden;">
  <div style="background:#0B0F19;color:#F8FAFC;padding:22px 28px;font-size:20px;font-weight:bold;">Causal Retention Workbench</div>
  <div style="padding:24px 28px;line-height:1.6;font-size:15px;">
    <p>Hi {esc(display_name)},</p>
    <p>Welcome, we're glad you're here! Your account <b>@{esc(username)}</b> is ready.</p>
    <p><a href="{esc(url)}" style="display:inline-block;background:#7C3AED;color:#FFFFFF;text-decoration:none;padding:12px 22px;border-radius:8px;font-weight:bold;">Open the Workbench</a></p>
    <p style="margin-bottom:6px;"><b>Three good first steps</b></p>
    <ol style="padding-left:20px;margin-top:0;">{items}</ol>
    {note_html}
    <p style="color:#64748B;font-size:13px;">{esc(ignore)}</p>
  </div>
</div>
</body></html>"""
    return "Welcome to Causal Retention Workbench!", text, html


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


def _send_smtp(recipient: str, subject: str, body: str, html: str | None = None) -> bool:
    host, port, user, password, sender = _smtp_settings()
    if not (host and user and password):
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, sender or user, recipient
    msg.set_content(body)
    if html:
        msg.add_alternative(html, subtype="html")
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


def _post(url: str, payload: dict, token: str) -> bool:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=6, allow_redirects=False)
    except Exception as exc:  # any failure here must still leave SMTP to try
        log_event("mail.webhook_failed", logging.ERROR, error=type(exc).__name__)
        return False
    if not 200 <= resp.status_code < 300:
        log_event("mail.webhook_failed", logging.ERROR, status=resp.status_code)
        return False
    return True


def _allowed_hosts() -> list[str]:
    return get_list("WEBHOOK_ALLOWED_HOSTS", "app.windmill.dev")


def _post_webhook(payload: dict) -> bool:
    url = get_setting("WINDMILL_WEBHOOK_URL")
    if not url:
        return False
    if not is_safe_webhook_url(url, _allowed_hosts()):
        log_event("mail.webhook_blocked", logging.WARNING, reason="url not https/allow-listed/public")
        return False
    return _post(url, payload, get_setting("WINDMILL_TOKEN"))


def _welcome_url_allowed(url: str) -> bool:
    """HTTPS to an allow-listed public host; plain HTTP is accepted for this machine only."""
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
    except ValueError:
        return False
    if host in _LOCAL_HOSTS:
        return parts.scheme in ("http", "https") and not (parts.username or parts.password)
    return is_safe_webhook_url(url, _allowed_hosts())


def _post_welcome_webhook(payload: dict) -> bool:
    url = get_setting("WINDMILL_WELCOME_WEBHOOK_URL")
    if not url:
        return False
    token = get_setting("WINDMILL_TOKEN")
    if not token or not _welcome_url_allowed(url):
        log_event("mail.webhook_blocked", logging.WARNING,
                  reason="welcome webhook needs WINDMILL_TOKEN and an allowed url")
        return False
    return _post(url, payload, token)


def dispatch(event_type: str, username: str, recipient_email: str, subject: str, body: str,
             html: str | None = None) -> bool:
    payload = {
        "event_type": event_type,
        "username": username,
        "recipient_email": recipient_email,
        "subject": subject,
        "body": body,
        "meta": {},
    }
    try:
        sent = event_type == "NEW_USER_SIGNUP" and _post_welcome_webhook({**payload, "html": html})
        # The general webhook keeps its old fields, so scripts already deployed for it still work.
        sent = sent or _post_webhook(payload) or _send_smtp(recipient_email, subject, body, html)
    except Exception:
        log_exception("mail.dispatch_failed", event_type=event_type, username=username)
        return False
    # Message bodies can hold one-time codes, so only the event itself is logged.
    log_event("mail.dispatched" if sent else "mail.not_delivered", event_type=event_type, username=username)
    return sent


def notify(**message) -> None:
    """Send in the background: no UI lag, and timing does not reveal whether an account exists."""
    threading.Thread(target=dispatch, kwargs=message, daemon=True).start()
