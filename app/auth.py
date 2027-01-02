"""Registration, sign-in with lockout, password reset and expiring sessions."""
import hashlib
import logging
import secrets
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app import db_store, mailer
from app.config import get_int, get_list, get_setting
from app.logging_utils import log_event, log_exception
from app.security import (
    DUMMY_HASH, EMAIL_RE, PASSWORD_MAX, USERNAME_RE, User, clean_display_name, hash_password,
    needs_rehash, password_problem, verify_password,
)

LOCK_WINDOW = 15 * 60
MAX_USER_FAILURES = 5
RESET_CODE_MINUTES = 15
MAX_CODE_GUESSES = 5
SESSION_RECHECK_SECONDS = 60
GENERIC_RESET_MESSAGE = "If that username and email match an account, a 6-digit code is on its way."
BAD_CODE_MESSAGE = "Invalid or expired code. Request a new one and try again."
_USER_COLUMNS = "SELECT id, username, display_name, email, role, session_version FROM users "


def _max_ip_failures() -> int:
    # Higher than the per-account limit so one shared network (college, office) is not locked out.
    return get_int("MAX_IP_FAILURES", 20)


def admin_usernames() -> list[str]:
    return get_list("ADMIN_USERNAMES")


@dataclass
class LoginResult:
    user: User | None
    message: str
    retry_after: int = 0


def _user(row, backend: str) -> User:
    return User(*row, backend=backend)


# --- Rate limiting ------------------------------------------------------------

def _wait_for(db, kind: str, username: str, ip: str | None, user_limit: int, ip_limit: int,
              window: int = LOCK_WINDOW) -> int:
    """Seconds until another attempt is allowed (0 = allowed now). Sliding window."""
    now = time.time()
    wait = 0.0
    checks = [
        ("SELECT created_at FROM login_attempts WHERE kind = ? AND username = ? AND created_at > ? "
         "ORDER BY created_at DESC LIMIT ?", username, user_limit),
    ]
    if ip:
        checks.append(
            ("SELECT created_at FROM login_attempts WHERE kind = ? AND ip = ? AND created_at > ? "
             "ORDER BY created_at DESC LIMIT ?", ip, ip_limit)
        )
    for sql, value, limit in checks:
        rows = db.all(sql, (kind, value, now - window, limit))
        if len(rows) >= limit:
            wait = max(wait, rows[-1][0] + window - now)
    return int(wait) + 1 if wait > 0 else 0


def _record(db, kind: str, username: str, ip: str | None) -> None:
    now = time.time()
    db.execute("DELETE FROM login_attempts WHERE created_at < ?", (now - 86_400,))
    db.execute(
        "INSERT INTO login_attempts (kind, username, ip, created_at) VALUES (?, ?, ?, ?)",
        (kind, username, ip, now),
    )


def _throttle(kind: str, username: str, ip: str | None, user_limit: int, ip_limit: int,
              window: int = LOCK_WINDOW) -> int:
    """Check and count one attempt. The attempt is committed first so parallel requests cannot overshoot."""
    with db_store.connect() as db:
        wait = _wait_for(db, kind, username, ip, user_limit, ip_limit, window)
        if wait:
            return wait
        _record(db, kind, username, ip)
    with db_store.connect() as db:
        return _wait_for(db, kind, username, ip, user_limit + 1, ip_limit + 1, window)


def _locked(wait: int) -> LoginResult:
    minutes, seconds = divmod(wait, 60)
    return LoginResult(None, f"Too many failed attempts. Try again in {minutes}m {seconds:02d}s.", wait)


# --- Sign up / sign in --------------------------------------------------------

def register_user(username: str, display_name: str, email: str, password: str,
                  ip: str | None = None) -> tuple[bool, str]:
    uname, mail = username.strip().lower(), email.strip().lower()
    if not USERNAME_RE.fullmatch(uname):
        return False, "Username: 3-32 characters using letters, digits, dot, dash or underscore."
    if len(mail) > 254 or not EMAIL_RE.fullmatch(mail):
        return False, "Please enter a valid email address."
    name = clean_display_name(display_name)
    if name is None:
        return False, "Full name cannot contain links or angle brackets."
    problem = password_problem(password)
    if problem:
        return False, problem
    if uname in admin_usernames():
        return False, "That username isn't available."
    # "*" counts sign-ups across everyone, which caps how much welcome email a bot can trigger.
    if _throttle("signup", "*", ip, user_limit=get_int("MAX_SIGNUPS_PER_HOUR", 20), ip_limit=5, window=3600):
        return False, "Too many new accounts right now. Please try again later."

    role = get_setting("DEFAULT_SIGNUP_ROLE", "analyst").lower()
    if role not in ("analyst", "viewer"):
        role = "viewer"
    integrity_errors = [sqlite3.IntegrityError]
    if db_store.psycopg2 is not None:
        integrity_errors.append(db_store.psycopg2.IntegrityError)
    try:
        with db_store.connect() as db:
            db.execute(
                "INSERT INTO users (username, display_name, email, password_hash, failed_attempts, role, created_at) "
                "VALUES (?, ?, ?, ?, 0, ?, ?)",
                (uname, name or uname, mail, hash_password(password), role,
                 datetime.now(timezone.utc).isoformat()),
            )
    except tuple(integrity_errors):
        return False, "That username isn't available."
    log_event("account.created", username=uname, role=role)
    _send_welcome(uname, name or uname, mail, role)
    return True, "Account created. You can sign in now."


def _send_welcome(username: str, display_name: str, email: str, role: str) -> None:
    """Best effort: the account already exists, so nothing here may fail the sign-up."""
    try:
        subject, body, html = mailer.welcome_email(username, display_name, role)
        mailer.notify(event_type="NEW_USER_SIGNUP", username=username, recipient_email=email,
                      subject=subject, body=body, html=html)
    except Exception:
        log_exception("mail.welcome_failed", username=username)


def attempt_login(username: str, password: str, ip: str | None = None) -> LoginResult:
    uname = username.strip().lower()
    if not uname or not password or len(uname) > 64 or len(password) > PASSWORD_MAX:
        return LoginResult(None, "Invalid username or password.")
    wait = _throttle("login", uname, ip, MAX_USER_FAILURES, _max_ip_failures())
    if wait:
        log_event("auth.locked_out", logging.WARNING, username=uname)
        return _locked(wait)

    with db_store.connect() as db:
        row = db.one("SELECT id, password_hash, email, display_name FROM users WHERE username = ?", (uname,))
        stored = row[1] if row else DUMMY_HASH
        if not verify_password(password, stored) or not row:
            used = len(db.all(
                "SELECT 1 FROM login_attempts WHERE kind = 'login' AND username = ? AND created_at > ?",
                (uname, time.time() - LOCK_WINDOW),
            ))
            log_event("auth.failed", logging.WARNING, username=uname)
            if row and used == MAX_USER_FAILURES:  # alert once per lockout, not on every guess
                mailer.notify(
                    event_type="ACCOUNT_LOCKOUT", username=uname, recipient_email=row[2],
                    subject="Security alert: sign-in temporarily locked",
                    body=(f"Hi {row[3]},\n\n{used} failed sign-in attempts were made on @{uname}, so sign-in is "
                          "locked for 15 minutes.\nIf this wasn't you, reset your password with Forgot Password."),
                )
            left = max(0, MAX_USER_FAILURES - used)
            wait = _wait_for(db, "login", uname, ip, MAX_USER_FAILURES, _max_ip_failures())
            if wait:
                return _locked(wait)
            return LoginResult(None, f"Invalid username or password. {left} attempt(s) left before a 15-minute lockout.")

        if needs_rehash(stored):
            db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(password), row[0]))
        if uname in admin_usernames():
            db.execute("UPDATE users SET role = 'admin' WHERE id = ?", (row[0],))
        db.execute("DELETE FROM login_attempts WHERE kind = 'login' AND username = ?", (uname,))
        db.execute("UPDATE users SET failed_attempts = 0 WHERE id = ?", (row[0],))
        user = _user(db.one(_USER_COLUMNS + "WHERE id = ?", (row[0],)), db.backend)
    log_event("auth.signed_in", user_id=user.id)
    return LoginResult(user, "Signed in.")


# --- Password reset -----------------------------------------------------------

def request_password_reset(username: str, email: str, ip: str | None = None) -> tuple[bool, str]:
    if not mailer.is_configured():
        return False, "Password reset by email isn't set up on this server. Please contact the administrator."
    uname, mail = username.strip().lower()[:64], email.strip().lower()[:254]
    # A daily cap too, so repeatedly asking for new codes cannot buy unlimited guesses.
    if (_throttle("reset", uname, ip, user_limit=3, ip_limit=10)
            or _throttle("reset_day", uname, None, user_limit=10, ip_limit=10, window=86_400)):
        return False, "Too many reset requests. Please try again later."
    code = f"{secrets.randbelow(1_000_000):06d}"
    code_hash = hash_password(code)  # computed for every request so timing is the same
    expires = (datetime.now(timezone.utc) + timedelta(minutes=RESET_CODE_MINUTES)).isoformat()
    with db_store.connect() as db:
        row = db.one("SELECT id, display_name, email FROM users WHERE username = ?", (uname,))
        match = bool(row) and (row[2] or "").strip().lower() == mail
        if match:
            db.execute(
                "UPDATE users SET reset_code = ?, reset_expires_at = ?, reset_attempts = 0 WHERE id = ?",
                (code_hash, expires, row[0]),
            )
    if match:
        mailer.notify(
            event_type="FORGOT_PASSWORD_REQUEST", username=uname, recipient_email=mail,
            subject="Password reset code: Causal Retention Workbench",
            body=(f"Hi {row[1]},\n\nYour 6-digit reset code for @{uname} is: {code}\n"
                  f"It expires in {RESET_CODE_MINUTES} minutes."),
        )
    # The code is only ever delivered by email, never returned to the page.
    return True, GENERIC_RESET_MESSAGE


def complete_password_reset(username: str, email: str, code: str, new_password: str,
                            ip: str | None = None) -> tuple[bool, str]:
    uname, mail = username.strip().lower()[:64], email.strip().lower()[:254]
    problem = password_problem(new_password)
    if problem:
        return False, problem
    if _throttle("reset_verify", uname, ip, user_limit=10, ip_limit=20):
        return False, "Too many attempts. Please wait 15 minutes."
    with db_store.connect() as db:
        row = db.one(
            "SELECT id, display_name, email, reset_code, reset_expires_at FROM users WHERE username = ?",
            (uname,),
        )
        if not row or not row[3] or (row[2] or "").strip().lower() != mail:
            verify_password(code, DUMMY_HASH)
            return False, BAD_CODE_MESSAGE
        uid, name, _, code_hash, expires = row
        try:
            expired = datetime.now(timezone.utc) > datetime.fromisoformat(expires)
        except (TypeError, ValueError):
            expired = True
        # Spend one guess atomically before checking it.
        spent = db.execute(
            "UPDATE users SET reset_attempts = reset_attempts + 1 WHERE id = ? AND reset_attempts < ?",
            (uid, MAX_CODE_GUESSES),
        ).rowcount
        if expired or not spent or not verify_password(code.strip(), code_hash):
            return False, BAD_CODE_MESSAGE
        db.execute(
            "UPDATE users SET password_hash = ?, failed_attempts = 0, reset_code = NULL, reset_expires_at = NULL, "
            "session_version = session_version + 1 WHERE id = ?",
            (hash_password(new_password), uid),
        )
        db.execute("DELETE FROM login_attempts WHERE kind = 'login' AND username = ?", (uname,))
        db.execute("DELETE FROM api_sessions WHERE user_id = ?", (uid,))
    log_event("auth.password_reset", user_id=uid)
    mailer.notify(
        event_type="PASSWORD_RESET_COMPLETED", username=uname, recipient_email=mail,
        subject="Password changed: Causal Retention Workbench",
        body=f"Hi {name},\n\nThe password for @{uname} was changed.",
    )
    return True, "Password updated. Sign in with your new password."


# --- Dashboard sessions (held server-side in st.session_state) -----------------

def new_ui_session(user: User) -> dict:
    now = time.time()
    return {"user_id": user.id, "backend": user.backend, "version": user.session_version,
            "issued_at": now, "last_seen": now, "checked_at": now}


def validate_ui_session(session: dict) -> tuple[User | None, str]:
    """Re-checked on every rerun: expiry, deletion, password change and current role."""
    now = time.time()
    expired = _expiry_reason(session, now)
    if expired:
        return None, expired
    with db_store.connect() as db:
        if db.backend != session["backend"]:
            return None, "The database connection changed. Please sign in again."
        row = db.one(_USER_COLUMNS + "WHERE id = ?", (session["user_id"],))
        backend = db.backend
    if not row or row[5] != session["version"]:
        return None, "Your session is no longer valid. Please sign in again."
    session["last_seen"] = session["checked_at"] = now
    return _user(row, backend), ""


def _expiry_reason(session: dict, now: float) -> str:
    if now - session["issued_at"] > get_int("SESSION_MAX_HOURS", 8) * 3600:
        return "Your session expired. Please sign in again."
    if now - session["last_seen"] > get_int("SESSION_IDLE_MINUTES", 30) * 60:
        return "You were signed out after a period of inactivity."
    return ""


def keep_session_alive(session: dict | None) -> str:
    """For partial reruns. Returns why to sign out, or "". The database is asked at most once a minute."""
    if not session:
        return "Please sign in again."
    now = time.time()
    if now - session["checked_at"] >= SESSION_RECHECK_SECONDS:
        return validate_ui_session(session)[1]
    expired = _expiry_reason(session, now)
    if not expired:
        session["last_seen"] = now
    return expired


# --- API sessions (cookie tokens, only hashes stored) --------------------------

def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def api_session_seconds() -> int:
    return get_int("API_SESSION_MINUTES", 60) * 60


def create_api_session(user: User) -> str:
    token = secrets.token_urlsafe(32)
    now = time.time()
    with db_store.connect() as db:
        db.execute("DELETE FROM api_sessions WHERE expires_at < ?", (now,))
        db.execute(
            "INSERT INTO api_sessions (token_hash, user_id, session_version, expires_at) VALUES (?, ?, ?, ?)",
            (_token_hash(token), user.id, user.session_version, now + api_session_seconds()),
        )
    return token


def resolve_api_session(token: str) -> User | None:
    with db_store.connect() as db:
        row = db.one(
            "SELECT u.id, u.username, u.display_name, u.email, u.role, u.session_version "
            "FROM api_sessions s JOIN users u ON u.id = s.user_id AND u.session_version = s.session_version "
            "WHERE s.token_hash = ? AND s.expires_at > ?",
            (_token_hash(token), time.time()),
        )
        backend = db.backend
    return _user(row, backend) if row else None


def revoke_api_session(token: str) -> None:
    with db_store.connect() as db:
        db.execute("DELETE FROM api_sessions WHERE token_hash = ?", (_token_hash(token),))
