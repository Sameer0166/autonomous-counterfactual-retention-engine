"""
Optional Windmill script: sends the welcome email the app has already written.

Deploy it in Windmill and point WINDMILL_WELCOME_WEBHOOK_URL at its webhook. The app posts the
arguments of main() as JSON. The worker needs SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS and
optionally SMTP_FROM (listed in WHITELIST_ENVS on a self-hosted worker).
"""
import os
import smtplib
import ssl
from email.message import EmailMessage


def main(
    recipient_email: str,
    subject: str,
    body: str,
    html: str | None = None,
    username: str = "",
    event_type: str = "NEW_USER_SIGNUP",
    meta: dict | None = None,
) -> dict:
    host = os.getenv("SMTP_HOST", "").strip()
    port = int(os.getenv("SMTP_PORT") or 587)
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASS", "").replace(" ", "")
    if not (host and user and password):
        # Fail loudly, so the job shows as failed instead of quietly sending nothing.
        raise RuntimeError("Set SMTP_HOST, SMTP_USER and SMTP_PASS on the Windmill worker.")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = os.getenv("SMTP_FROM", "").strip() or user
    message["To"] = recipient_email
    message.set_content(body)
    if html:
        message.add_alternative(html, subtype="html")

    context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=10, context=context) as server:
            server.login(user, password)
            server.send_message(message)
    else:
        with smtplib.SMTP(host, port, timeout=10) as server:
            server.starttls(context=context)
            server.login(user, password)
            server.send_message(message)
    # The address and message stay out of the result.
    return {"status": "SENT", "event_type": event_type, "username": username}
