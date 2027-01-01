"""Persistence: PostgreSQL with automatic local SQLite fallback. Every data query is scoped by user_id."""
import logging
import queue
import selectors
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd

from app.config import ROOT, get_setting
from app.logging_utils import log_event
from app.security import WRITE_ROLES, BackendChanged, PermissionDenied, User

try:
    import psycopg2
except ImportError:  # local SQLite mode does not need the driver
    psycopg2 = None

PG_RETRY_SECONDS = 60
PG_CONNECT_TIMEOUT = 4
_POOL_SIZE = 5
_idle: "queue.LifoQueue" = queue.LifoQueue()
_schema_lock = threading.Lock()
_schema_ready: set[str] = set()
_pg_down_until = 0.0
_last_backend = "sqlite"


def sqlite_path() -> str:
    return get_setting("SQLITE_PATH") or str(ROOT / "data" / "app_users.db")


def database_url() -> str:
    return get_setting("DATABASE_URL")


def backend_status() -> str:
    """'cloud', 'fallback' (cloud configured but unreachable) or 'local'."""
    if not database_url():
        return "local"
    return "cloud" if _last_backend == "postgres" else "fallback"


class Database:
    """One transaction. SQL is always a static string with '?' placeholders and bound parameters."""

    def __init__(self, raw, backend: str):
        self.raw = raw
        self.backend = backend

    def execute(self, sql: str, params: tuple = ()):
        cursor = self.raw.cursor()
        if self.backend == "postgres":
            cursor.execute(sql.replace("?", "%s"), params or None)
        else:
            cursor.execute(sql, params)
        return cursor

    def one(self, sql: str, params: tuple = ()):
        return self.execute(sql, params).fetchone()

    def all(self, sql: str, params: tuple = ()):
        return self.execute(sql, params).fetchall()

    def frame(self, sql: str, params: tuple = ()) -> pd.DataFrame:
        cursor = self.execute(sql, params)
        return pd.DataFrame(cursor.fetchall(), columns=[col[0] for col in cursor.description])


def _server_hung_up(conn) -> bool:
    """An idle connection has nothing to read unless the server closed it. Local check, no round trip."""
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(conn.fileno(), selectors.EVENT_READ)
            return bool(selector.select(0))
    except (OSError, ValueError):
        return True


def _pg_checkout(url: str):
    while True:
        try:
            conn, last_used = _idle.get_nowait()
        except queue.Empty:
            break
        if conn.closed:
            continue
        if _server_hung_up(conn):
            conn.close()
            continue
        if time.monotonic() - last_used > 30:  # the pooler may have dropped an idle connection
            try:
                conn.cursor().execute("SELECT 1")
                conn.rollback()
            except psycopg2.Error:
                conn.close()
                continue
        return conn
    kwargs = {"connect_timeout": PG_CONNECT_TIMEOUT}
    host = urlsplit(url).hostname or ""
    if host not in {"", "localhost", "127.0.0.1", "::1"} and "sslmode" not in url:
        kwargs["sslmode"] = "require"
    return psycopg2.connect(url, **kwargs)


def _open() -> Database:
    global _pg_down_until
    url = database_url()
    if url and psycopg2 is not None and time.monotonic() >= _pg_down_until:
        try:
            raw = _pg_checkout(url)
        except psycopg2.Error as exc:  # unreachable, asleep, bad password or malformed URL
            # Errors about a malformed URL can quote part of it (password included), so only
            # connection failures are logged with their message.
            detail = str(exc).split("\n")[0][:200] if isinstance(exc, psycopg2.OperationalError) else ""
            log_event("database.unreachable_using_local_fallback", logging.ERROR,
                      error=type(exc).__name__, detail=detail, retry_in_s=PG_RETRY_SECONDS)
            _pg_down_until = time.monotonic() + PG_RETRY_SECONDS
        else:
            return Database(raw, "postgres")
    path = sqlite_path()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    return Database(sqlite3.connect(path, timeout=10), "sqlite")


@contextmanager
def connect():
    """Yield a Database, commit on success, roll back on error, and always release the connection."""
    global _last_backend, _pg_down_until
    db = _open()
    broken = False
    try:
        _ensure_schema(db)
        _last_backend = db.backend
        yield db
        db.raw.commit()
    except BaseException as exc:
        broken = psycopg2 is not None and isinstance(exc, (psycopg2.OperationalError, psycopg2.InterfaceError))
        if broken:
            _pg_down_until = time.monotonic() + PG_RETRY_SECONDS
            log_event("database.connection_lost", logging.ERROR)
        else:
            db.raw.rollback()
        raise
    finally:
        if db.backend == "postgres" and not broken and not db.raw.closed and _idle.qsize() < _POOL_SIZE:
            _idle.put((db.raw, time.monotonic()))
        else:
            db.raw.close()


# --- Schema -------------------------------------------------------------------

_TABLES = {
    "users": """
        CREATE TABLE IF NOT EXISTS users (
            id {pk},
            username TEXT UNIQUE NOT NULL,
            display_name TEXT NOT NULL,
            email TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            failed_attempts INTEGER NOT NULL DEFAULT 0,
            reset_code TEXT,
            reset_expires_at TEXT,
            created_at TEXT NOT NULL
        )""",
    "user_events": """
        CREATE TABLE IF NOT EXISTS user_events (
            id {pk},
            username TEXT NOT NULL,
            customer_id TEXT NOT NULL,
            tenure_months INTEGER,
            monthly_spend {real},
            usage_drop_pct {real},
            support_tickets INTEGER,
            days_since_login INTEGER,
            is_annual_plan INTEGER,
            predicted_cate {real},
            expected_net_value {real},
            cohort TEXT,
            recommended_action TEXT,
            created_at TEXT NOT NULL
        )""",
    "user_scenarios": """
        CREATE TABLE IF NOT EXISTS user_scenarios (
            id {pk},
            username TEXT NOT NULL,
            scenario_name TEXT NOT NULL,
            budget_cap {real},
            offer_cost {real},
            multiplier {real},
            expected_roi {real},
            created_at TEXT NOT NULL
        )""",
    "login_attempts": """
        CREATE TABLE IF NOT EXISTS login_attempts (
            id {pk},
            kind TEXT NOT NULL,
            username TEXT NOT NULL,
            ip TEXT,
            created_at {real} NOT NULL
        )""",
    "api_sessions": """
        CREATE TABLE IF NOT EXISTS api_sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            session_version INTEGER NOT NULL,
            expires_at {real} NOT NULL
        )""",
}

# Additive only, so an older version of the app keeps working against a migrated database.
_NEW_COLUMNS = (
    ("users", "role", "TEXT NOT NULL DEFAULT 'analyst'"),
    ("users", "session_version", "INTEGER NOT NULL DEFAULT 0"),
    ("users", "reset_attempts", "INTEGER NOT NULL DEFAULT 0"),
    ("user_events", "user_id", "INTEGER"),
    ("user_scenarios", "user_id", "INTEGER"),
)

_INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_events_user ON user_events (user_id, id)",
    "CREATE INDEX IF NOT EXISTS idx_scenarios_user ON user_scenarios (user_id, id)",
    "CREATE INDEX IF NOT EXISTS idx_attempts_user ON login_attempts (kind, username, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_attempts_ip ON login_attempts (kind, ip, created_at)",
)

_BACKFILL = (
    "UPDATE user_events SET user_id = (SELECT id FROM users WHERE users.username = user_events.username) "
    "WHERE user_id IS NULL",
    "UPDATE user_scenarios SET user_id = (SELECT id FROM users WHERE users.username = user_scenarios.username) "
    "WHERE user_id IS NULL",
    # Reset codes are now stored hashed; any plaintext code left over is discarded.
    "UPDATE users SET reset_code = NULL, reset_expires_at = NULL "
    "WHERE reset_code IS NOT NULL AND reset_code NOT LIKE '$argon2%'",
)


def _existing_columns(db: Database, table: str) -> set[str]:
    if db.backend == "postgres":
        rows = db.all(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = ?",
            (table,),
        )
        return {row[0] for row in rows}
    # table comes from the constants above, never from user input
    return {row[1] for row in db.all(f"PRAGMA table_info({table})")}


def _ensure_schema(db: Database) -> None:
    key = database_url() if db.backend == "postgres" else sqlite_path()
    if key in _schema_ready:
        return
    with _schema_lock:
        if key in _schema_ready:
            return
        types = (
            {"pk": "SERIAL PRIMARY KEY", "real": "DOUBLE PRECISION"}
            if db.backend == "postgres"
            else {"pk": "INTEGER PRIMARY KEY AUTOINCREMENT", "real": "REAL"}
        )
        for name, ddl in _TABLES.items():
            db.execute(ddl.format(**types))
            if db.backend == "postgres" and name in {"login_attempts", "api_sessions"}:
                # Blocks Supabase's public REST roles; the app connects as the owner and is unaffected.
                db.execute(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
        for table, column, spec in _NEW_COLUMNS:
            if column not in _existing_columns(db, table):
                guard = "IF NOT EXISTS " if db.backend == "postgres" else ""  # two processes may start together
                db.execute(f"ALTER TABLE {table} ADD COLUMN {guard}{column} {spec}")
        for statement in _INDEXES + _BACKFILL:
            db.execute(statement)
        db.raw.commit()
        _schema_ready.add(key)


# --- Authorisation ------------------------------------------------------------

def require_role(db: Database, user: User, roles: tuple[str, ...]) -> None:
    """Server-side check against the database, not against what the browser session claims."""
    if db.backend != user.backend:
        raise BackendChanged()
    row = db.one("SELECT role, session_version FROM users WHERE id = ?", (user.id,))
    if not row or row[1] != user.session_version or row[0] not in roles:
        log_event("authz.denied", logging.WARNING, user_id=user.id, needed=list(roles))
        raise PermissionDenied()


_ANY_ROLE = ("admin", "analyst", "viewer")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


# --- User-owned data ----------------------------------------------------------

def save_user_event(user: User, payload: dict, result: dict) -> None:
    with connect() as db:
        require_role(db, user, WRITE_ROLES)
        db.execute(
            """
            INSERT INTO user_events (
                user_id, username, customer_id, tenure_months, monthly_spend, usage_drop_pct,
                support_tickets, days_since_login, is_annual_plan,
                predicted_cate, expected_net_value, cohort, recommended_action, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user.id, user.username, result["customer_id"], payload["tenure_months"],
                payload["monthly_spend"], payload["usage_drop_pct"], payload["support_tickets"],
                payload["days_since_login"], payload["is_annual_plan"], result["predicted_cate"],
                result["expected_net_value"], result["cohort"], result["recommended_action"], _now(),
            ),
        )


def save_user_scenario(user: User, name: str, budget: float, cost: float, mult: float, roi: float) -> None:
    with connect() as db:
        require_role(db, user, WRITE_ROLES)
        db.execute(
            """
            INSERT INTO user_scenarios
                (user_id, username, scenario_name, budget_cap, offer_cost, multiplier, expected_roi, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user.id, user.username, name[:120] or "Untitled Scenario", budget, cost, mult, roi, _now()),
        )


def load_workspace(user: User) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The signed-in user's events and scenarios over a single connection."""
    with connect() as db:
        require_role(db, user, _ANY_ROLE)
        events = db.frame(
            """
            SELECT created_at, customer_id, cohort, recommended_action,
                   predicted_cate, expected_net_value, monthly_spend, usage_drop_pct, support_tickets
            FROM user_events WHERE user_id = ? ORDER BY id DESC
            """,
            (user.id,),
        )
        scenarios = db.frame(
            """
            SELECT id, created_at, scenario_name, budget_cap, offer_cost, multiplier, expected_roi
            FROM user_scenarios WHERE user_id = ? ORDER BY id DESC
            """,
            (user.id,),
        )
    return events, scenarios


def clear_user_events(user: User) -> None:
    with connect() as db:
        require_role(db, user, WRITE_ROLES)
        db.execute("DELETE FROM user_events WHERE user_id = ?", (user.id,))


def delete_user_account(user: User) -> None:
    with connect() as db:
        require_role(db, user, _ANY_ROLE)
        db.execute("DELETE FROM user_events WHERE user_id = ?", (user.id,))
        db.execute("DELETE FROM user_scenarios WHERE user_id = ?", (user.id,))
        db.execute("DELETE FROM api_sessions WHERE user_id = ?", (user.id,))
        db.execute("DELETE FROM users WHERE id = ?", (user.id,))
    log_event("account.deleted", user_id=user.id)
