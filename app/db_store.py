import hashlib
import hmac
import json
import os
import secrets
import smtplib
import sqlite3
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import pandas as pd
import requests

try:
    import psycopg2
    HAS_PG = True
except ImportError:
    HAS_PG = False

try:
    import streamlit as st
    HAS_ST = True
except ImportError:
    HAS_ST = False

try:
    from automation.windmill_auth_mailer import main as run_windmill_mailer_local
    HAS_LOCAL_MAILER = True
except Exception:
    run_windmill_mailer_local = None
    HAS_LOCAL_MAILER = False


def _cfg(key: str, default: str = "") -> str:
    env_val = os.getenv(key)
    if env_val is not None and str(env_val).strip() != "":
        return str(env_val).strip()
    if HAS_ST:
        try:
            if key in st.secrets and st.secrets[key] is not None:
                return str(st.secrets[key]).strip()
        except Exception:
            pass
    return default


def get_database_url() -> str:
    return _cfg("DATABASE_URL", "")


DB_PATH = "data/app_users.db"
ALERT_LOG_PATH = "data/security_alerts.log"


def using_postgres() -> bool:
    return bool(get_database_url()) and HAS_PG


def _ph() -> str:
    return "%s" if using_postgres() else "?"


def _connect():
    db_url = get_database_url()
    if db_url and HAS_PG:
        return psycopg2.connect(db_url)
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db() -> None:
    with _connect() as conn:
        cur = conn.cursor()
        if using_postgres():
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    failed_attempts INTEGER NOT NULL DEFAULT 0,
                    reset_code TEXT,
                    reset_expires_at TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS user_events (
                    id SERIAL PRIMARY KEY,
                    username TEXT NOT NULL,
                    customer_id TEXT NOT NULL,
                    tenure_months INTEGER,
                    monthly_spend DOUBLE PRECISION,
                    usage_drop_pct DOUBLE PRECISION,
                    support_tickets INTEGER,
                    days_since_login INTEGER,
                    is_annual_plan INTEGER,
                    predicted_cate DOUBLE PRECISION,
                    expected_net_value DOUBLE PRECISION,
                    cohort TEXT,
                    recommended_action TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS user_scenarios (
                    id SERIAL PRIMARY KEY,
                    username TEXT NOT NULL,
                    scenario_name TEXT NOT NULL,
                    budget_cap DOUBLE PRECISION,
                    offer_cost DOUBLE PRECISION,
                    multiplier DOUBLE PRECISION,
                    expected_roi DOUBLE PRECISION,
                    created_at TEXT NOT NULL
                )
                """
            )
        else:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    failed_attempts INTEGER NOT NULL DEFAULT 0,
                    reset_code TEXT,
                    reset_expires_at TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS user_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    customer_id TEXT NOT NULL,
                    tenure_months INTEGER,
                    monthly_spend REAL,
                    usage_drop_pct REAL,
                    support_tickets INTEGER,
                    days_since_login INTEGER,
                    is_annual_plan INTEGER,
                    predicted_cate REAL,
                    expected_net_value REAL,
                    cohort TEXT,
                    recommended_action TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS user_scenarios (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    scenario_name TEXT NOT NULL,
                    budget_cap REAL,
                    offer_cost REAL,
                    multiplier REAL,
                    expected_roi REAL,
                    created_at TEXT NOT NULL
                )
                """
            )
        conn.commit()


def hash_password(password: str, salt: str | None = None) -> str:
    if salt is None:
        salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, digest = stored_hash.split("$", 1)
    except ValueError:
        return False
    computed = hash_password(password, salt).split("$", 1)[1]
    return hmac.compare_digest(computed, digest)


def _send_smtp_direct(recipient_email: str, subject: str, body: str) -> tuple[bool, str]:
    smtp_host = _cfg("SMTP_HOST", "")
    smtp_port_raw = _cfg("SMTP_PORT", "587")
    smtp_user = _cfg("SMTP_USER", "")
    smtp_pass = _cfg("SMTP_PASS", "").replace(" ", "")
    smtp_from = _cfg("SMTP_FROM", smtp_user)

    if not (smtp_host and smtp_user and smtp_pass):
        return False, "SMTP credentials not configured"

    try:
        smtp_port = int(smtp_port_raw)
    except ValueError:
        smtp_port = 587

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = smtp_from or smtp_user
    msg["To"] = recipient_email
    msg.set_content(body)

    try:
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=10) as server:
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        return True, f"Email sent to {recipient_email}"
    except Exception as exc:
        return False, f"SMTP error: {exc}"


def dispatch_via_windmill(
    event_type: str,
    username: str,
    recipient_email: str,
    subject: str,
    body: str,
    extra: dict | None = None,
) -> tuple[bool, str]:
    ts = datetime.now(timezone.utc).isoformat()
    payload = {
        "event_type": event_type,
        "username": username,
        "recipient_email": recipient_email,
        "subject": subject,
        "body": body,
        "meta": extra or {},
    }
    try:
        os.makedirs(os.path.dirname(ALERT_LOG_PATH), exist_ok=True)
        with open(ALERT_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps({"timestamp_utc": ts, **payload}) + "\n")
    except Exception:
        pass

    wm_url = _cfg("WINDMILL_WEBHOOK_URL", "")
    wm_tok = _cfg("WINDMILL_TOKEN", "")
    if HAS_ST:
        try:
            wm_url = str(st.session_state.get("windmill_url_override", wm_url) or "").strip()
            wm_tok = str(st.session_state.get("windmill_token_override", wm_tok) or "").strip()
        except Exception:
            pass

    if wm_url and not wm_url.startswith("http://localhost") and not wm_url.startswith("http://127.0.0.1"):
        headers = {"Content-Type": "application/json"}
        if wm_tok:
            headers["Authorization"] = f"Bearer {wm_tok}"
        try:
            resp = requests.post(wm_url, json=payload, headers=headers, timeout=6)
            if 200 <= resp.status_code < 300:
                return True, f"Dispatched to {recipient_email}"
        except Exception:
            pass

    smtp_ok, smtp_msg = _send_smtp_direct(recipient_email, subject, body)
    if smtp_ok:
        return True, smtp_msg

    if HAS_LOCAL_MAILER and callable(run_windmill_mailer_local):
        try:
            res = run_windmill_mailer_local(**payload)
            if isinstance(res, dict) and res.get("delivery_status") == "SENT_VIA_SMTP":
                return True, f"Sent to {recipient_email}"
        except Exception:
            pass

    return False, smtp_msg


def register_user(username: str, display_name: str, email: str, password: str) -> tuple[bool, str]:
    clean_user = username.strip().lower()
    clean_email = email.strip().lower()
    clean_name = display_name.strip() or clean_user
    if len(clean_user) < 3:
        return False, "Username must be at least 3 characters."
    if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        return False, "Please enter a valid email address."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."

    p = _ph()
    now = datetime.now(timezone.utc).isoformat()
    try:
        with _connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"""
                INSERT INTO users (username, display_name, email, password_hash, failed_attempts, created_at)
                VALUES ({p}, {p}, {p}, {p}, 0, {p})
                """,
                (clean_user, clean_name, clean_email, hash_password(password), now),
            )
            conn.commit()

        welcome_subject = "Welcome to Causal Retention Workbench!"
        welcome_body = (
            f"Hello {clean_name},\n\n"
            f"Welcome to Causal Retention Workbench! Your account has been successfully created.\n\n"
            f"Account Details:\n"
            f"- Username: @{clean_user}\n"
            f"- Registered Email: {clean_email}\n\n"
            f"You can now sign in to simulate counterfactual retention uplift, filter customer cohorts, "
            f"score live customer events, and save campaign scenarios.\n\n"
            f"Best regards,\n"
            f"Causal Retention Workbench Team"
        )
        mail_sent, mail_status = dispatch_via_windmill(
            event_type="NEW_USER_SIGNUP",
            username=clean_user,
            recipient_email=clean_email,
            subject=welcome_subject,
            body=welcome_body,
            extra={"display_name": clean_name},
        )
        if mail_sent:
            return True, f"Account created! Welcome email sent to {clean_email}."
        return True, f"Account created! (Note: {mail_status})"
    except Exception as exc:
        if "unique" in str(exc).lower() or "integrity" in str(exc).lower():
            return False, "Username already exists."
        return False, f"Registration error: {exc}"


def attempt_login(username: str, password: str) -> tuple[dict | None, str, bool]:
    clean_user = username.strip().lower()
    p = _ph()
    with _connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"SELECT id, username, display_name, email, password_hash, failed_attempts FROM users WHERE username = {p}",
            (clean_user,),
        )
        row = cur.fetchone()
        if not row:
            return None, "Invalid username or password.", False

        uid, uname, dname, uemail, phash, attempts = row
        if verify_password(password, phash):
            cur.execute(f"UPDATE users SET failed_attempts = 0 WHERE id = {p}", (uid,))
            conn.commit()
            return {"username": uname, "display_name": dname, "email": uemail}, "Signed in.", False

        new_attempts = int(attempts or 0) + 1
        cur.execute(f"UPDATE users SET failed_attempts = {p} WHERE id = {p}", (new_attempts, uid))
        conn.commit()

        if new_attempts >= 3:
            _, mail_status = dispatch_via_windmill(
                event_type="THREE_FAILED_LOGINS",
                username=uname,
                recipient_email=uemail,
                subject="Security Alert: 3 Failed Sign-In Attempts",
                body=(
                    f"Hi {dname},\n\n"
                    f"3 failed password attempts occurred on your account (@{uname}).\n"
                    f"If this wasn't you, reset your password using Forgot Password."
                ),
                extra={"failed_attempts": new_attempts},
            )
            return None, f"3 wrong password attempts! Security alert status: {mail_status}. Reset via Forgot Password.", True

        rem = 3 - new_attempts
        return None, f"Wrong password ({new_attempts}/3 attempts; security alert triggers after {rem} more).", False


def send_forgot_password_code(username: str, email: str) -> tuple[bool, str, str | None]:
    clean_user = username.strip().lower()
    clean_email = email.strip().lower()
    p = _ph()
    with _connect() as conn:
        cur = conn.cursor()
        cur.execute(f"SELECT id, display_name, email FROM users WHERE username = {p}", (clean_user,))
        row = cur.fetchone()
        if not row:
            return False, "No user found with that username.", None
        uid, dname, stored_email = row
        if (stored_email or "").strip().lower() != clean_email:
            return False, "Email does not match the registered email for this username.", None

        code = f"{secrets.randbelow(900000) + 100000}"
        expires = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
        cur.execute(
            f"UPDATE users SET reset_code = {p}, reset_expires_at = {p} WHERE id = {p}",
            (code, expires, uid),
        )
        conn.commit()

    sent_live, mail_status = dispatch_via_windmill(
        event_type="FORGOT_PASSWORD_REQUEST",
        username=clean_user,
        recipient_email=clean_email,
        subject="Password Reset Code: Causal Retention Workbench",
        body=(
            f"Hi {dname},\n\n"
            f"Your 6-digit password reset code for @{clean_user} is: {code}\n"
            f"This code is valid for 15 minutes."
        ),
        extra={"reset_code": code},
    )
    if sent_live:
        return True, f"Reset code sent to {clean_email}.", code
    return True, f"{mail_status}. Local 6-digit reset code: {code}", code


def complete_password_reset(username: str, email: str, code: str, new_password: str) -> tuple[bool, str]:
    clean_user = username.strip().lower()
    clean_email = email.strip().lower()
    if len(new_password) < 6:
        return False, "New password must be at least 6 characters."

    p = _ph()
    with _connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"SELECT id, display_name, email, reset_code, reset_expires_at FROM users WHERE username = {p}",
            (clean_user,),
        )
        row = cur.fetchone()
        if not row:
            return False, "User not found."
        uid, dname, stored_email, stored_code, expires_str = row
        if (stored_email or "").strip().lower() != clean_email:
            return False, "Email does not match this account."
        if not stored_code or code.strip() != stored_code.strip():
            return False, "Invalid or already-used reset code. Click 'Send Reset Code' first to generate a fresh code."
        if expires_str:
            try:
                if datetime.now(timezone.utc) > datetime.fromisoformat(expires_str):
                    return False, "Reset code expired. Request a new code."
            except ValueError:
                pass

        cur.execute(
            f"""
            UPDATE users
            SET password_hash = {p}, failed_attempts = 0, reset_code = NULL, reset_expires_at = NULL
            WHERE id = {p}
            """,
            (hash_password(new_password), uid),
        )
        conn.commit()

    _, mail_status = dispatch_via_windmill(
        event_type="PASSWORD_RESET_COMPLETED",
        username=clean_user,
        recipient_email=clean_email,
        subject="Password Changed: Causal Retention Workbench",
        body=f"Hi {dname},\n\nYour password for @{clean_user} was successfully reset.",
    )
    return True, f"Password updated! Sign in with your new password. ({mail_status})"


def delete_user_account(username: str) -> None:
    clean_user = username.strip().lower()
    p = _ph()
    with _connect() as conn:
        cur = conn.cursor()
        cur.execute(f"DELETE FROM user_events WHERE username = {p}", (clean_user,))
        cur.execute(f"DELETE FROM user_scenarios WHERE username = {p}", (clean_user,))
        cur.execute(f"DELETE FROM users WHERE username = {p}", (clean_user,))
        conn.commit()


def save_user_event(username: str, payload: dict, result: dict) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    p = _ph()
    with _connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"""
            INSERT INTO user_events (
                username, customer_id, tenure_months, monthly_spend, usage_drop_pct,
                support_tickets, days_since_login, is_annual_plan,
                predicted_cate, expected_net_value, cohort, recommended_action, created_at
            ) VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
            """,
            (
                username,
                result["customer_id"],
                payload["tenure_months"],
                payload["monthly_spend"],
                payload["usage_drop_pct"],
                payload["support_tickets"],
                payload["days_since_login"],
                payload["is_annual_plan"],
                result["predicted_cate"],
                result["expected_net_value"],
                result["cohort"],
                result["recommended_action"],
                now,
            ),
        )
        conn.commit()


def load_user_events(username: str) -> pd.DataFrame:
    p = _ph()
    query = f"""
        SELECT created_at, customer_id, cohort, recommended_action,
               predicted_cate, expected_net_value, monthly_spend, usage_drop_pct, support_tickets
        FROM user_events
        WHERE username = {p}
        ORDER BY id DESC
    """
    with _connect() as conn:
        return pd.read_sql_query(query, conn, params=(username,))


def clear_user_events(username: str) -> None:
    clean_user = username.strip().lower()
    p = _ph()
    with _connect() as conn:
        cur = conn.cursor()
        cur.execute(f"DELETE FROM user_events WHERE username = {p}", (clean_user,))
        conn.commit()


def save_user_scenario(username: str, name: str, budget: float, cost: float, mult: float, roi: float) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    p = _ph()
    with _connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"""
            INSERT INTO user_scenarios (username, scenario_name, budget_cap, offer_cost, multiplier, expected_roi, created_at)
            VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p})
            """,
            (username, name.strip() or "Untitled Scenario", budget, cost, mult, roi, now),
        )
        conn.commit()


def load_user_scenarios(username: str) -> pd.DataFrame:
    p = _ph()
    query = f"""
        SELECT id, created_at, scenario_name, budget_cap, offer_cost, multiplier, expected_roi
        FROM user_scenarios
        WHERE username = {p}
        ORDER BY id DESC
    """
    with _connect() as conn:
        return pd.read_sql_query(query, conn, params=(username,))
