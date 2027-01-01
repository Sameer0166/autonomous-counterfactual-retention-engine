"""Admin-only operations. Each one re-checks the caller's role in the database before doing anything."""
import time

import pandas as pd

from app import backup, db_store
from app.auth import LOCK_WINDOW
from app.logging_utils import log_event, tail_log
from app.security import ROLES, User
from src.automation import event_router

_ADMIN = ("admin",)


def _require_admin(actor: User) -> None:
    with db_store.connect() as db:
        db_store.require_role(db, actor, _ADMIN)


def list_users(actor: User) -> pd.DataFrame:
    with db_store.connect() as db:
        db_store.require_role(db, actor, _ADMIN)
        # One grouped query, not one query per user.
        return db.frame(
            """
            SELECT u.id, u.username, u.display_name, u.email, u.role, u.created_at,
                   COUNT(a.id) AS recent_sign_in_attempts
            FROM users u
            LEFT JOIN login_attempts a ON a.kind = 'login' AND a.username = u.username AND a.created_at > ?
            GROUP BY u.id, u.username, u.display_name, u.email, u.role, u.created_at
            ORDER BY u.id
            """,
            (time.time() - LOCK_WINDOW,),
        )


def set_role(actor: User, target_id: int, role: str) -> None:
    if role not in ROLES:
        raise ValueError("Unknown role.")
    if target_id == actor.id:
        raise ValueError("You cannot change your own role.")
    with db_store.connect() as db:
        db_store.require_role(db, actor, _ADMIN)
        db.execute(
            "UPDATE users SET role = ?, session_version = session_version + 1 WHERE id = ?", (role, target_id)
        )
        db.execute("DELETE FROM api_sessions WHERE user_id = ?", (target_id,))
    log_event("admin.role_changed", actor=actor.id, target=target_id, role=role)


def unlock_user(actor: User, username: str) -> None:
    with db_store.connect() as db:
        db_store.require_role(db, actor, _ADMIN)
        db.execute("DELETE FROM login_attempts WHERE username = ? AND kind <> 'signup'", (username,))
    log_event("admin.user_unlocked", actor=actor.id, username=username)


def read_logs(actor: User) -> str:
    _require_admin(actor)
    return tail_log()


def dlq_size(actor: User) -> int:
    _require_admin(actor)
    return event_router.dlq_size()


def replay_dlq(actor: User) -> dict:
    _require_admin(actor)
    result = event_router.replay_dlq()
    log_event("admin.dlq_replayed", actor=actor.id, **result)
    return result


def create_backup(actor: User):
    _require_admin(actor)
    return backup.create_backup()


def list_backups(actor: User):
    _require_admin(actor)
    return backup.list_backups()
