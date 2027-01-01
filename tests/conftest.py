import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_SCRATCH = tempfile.mkdtemp(prefix="retention-tests-")
os.environ["LOG_PATH"] = os.path.join(_SCRATCH, "app.log")
os.environ["SQLITE_PATH"] = os.path.join(_SCRATCH, "default.db")
# Tests must never touch a real database, mail server or webhook.
for _name in ("DATABASE_URL", "SMTP_HOST", "SMTP_USER", "SMTP_PASS", "WINDMILL_WEBHOOK_URL",
              "BACKUP_ENCRYPTION_KEY", "ADMIN_USERNAMES", "SCORING_API_KEY"):
    os.environ.pop(_name, None)

from app import auth, db_store, mailer  # noqa: E402

PASSWORD = "correct-horse-9"


def reset_db_state():
    db_store._schema_ready.clear()
    db_store._pg_down_until = 0.0
    db_store._last_backend = "sqlite"


@pytest.fixture(autouse=True)
def isolated_app(tmp_path, monkeypatch):
    """A fresh database per test, with outgoing mail captured instead of sent."""
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "backups"))
    reset_db_state()
    sent = []
    monkeypatch.setattr(mailer, "notify", lambda **message: sent.append(message))
    monkeypatch.setattr(mailer, "is_configured", lambda: True)
    yield sent
    reset_db_state()


@pytest.fixture
def outbox(isolated_app):
    return isolated_app


@pytest.fixture
def make_user():
    def _make(username="alice", password=PASSWORD, role=None):
        ok, message = auth.register_user(username, username.title(), f"{username}@example.com", password)
        assert ok, message
        if role:
            with db_store.connect() as db:
                db.execute("UPDATE users SET role = ? WHERE username = ?", (role, username))
        result = auth.attempt_login(username, password)
        assert result.user, result.message
        return result.user

    return _make
