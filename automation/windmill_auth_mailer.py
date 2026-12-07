import json
import os
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage


def main(
    event_type: str,
    username: str,
    recipient_email: str,
    subject: str,
    body: str,
    meta: dict | None = None,
) -> dict:
    """
    Windmill script for sending automated auth & security alert emails.
    Set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, SMTP_FROM to deliver real email.
    """
    os.makedirs("data", exist_ok=True)
    ts = datetime.now(timezone.utc).isoformat()
    record = {
        "timestamp_utc": ts,
        "orchestrator": "windmill",
        "event_type": event_type,
        "username": username,
        "recipient_email": recipient_email,
        "subject": subject,
        "meta": meta or {},
    }

    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASS", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_user).strip()

    if smtp_host and smtp_from and recipient_email:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = smtp_from
        msg["To"] = recipient_email
        msg.set_content(body)

        with smtplib.SMTP(smtp_host, smtp_port, timeout=8) as server:
            server.starttls()
            if smtp_user and smtp_pass:
                server.login(smtp_user, smtp_pass)
            server.send_message(msg)

        record["delivery_status"] = "SENT_VIA_SMTP"
    else:
        record["delivery_status"] = "LOGGED_LOCAL_ONLY_NO_SMTP"

    with open("data/windmill_mail_dispatches.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")

    return record


if __name__ == "__main__":
    sample = main(
        event_type="TEST_PING",
        username="sameerpasha0166",
        recipient_email="sameerpasha0166@gmail.com",
        subject="Windmill Auth Mailer Check",
        body="Windmill local runner verified.",
    )
    print(json.dumps(sample, indent=2))
