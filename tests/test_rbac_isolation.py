import dataclasses
import hashlib
import sqlite3

import pytest

from app import admin, auth, db_store
from app.security import PermissionDenied

PAYLOAD = {"tenure_months": 14, "monthly_spend": 120.0, "usage_drop_pct": 38.5,
           "support_tickets": 1, "days_since_login": 12, "is_annual_plan": 0}


def _result(customer):
    return {"customer_id": customer, "predicted_cate": 0.2, "expected_net_value": 5.0,
            "cohort": "Persuadable", "recommended_action": "TRIGGER_RETENTION_OFFER"}


def _seed(user, customer):
    db_store.save_user_event(user, PAYLOAD, _result(customer))
    db_store.save_user_scenario(user, f"plan-{customer}", 1000, 10, 3, 42)


def test_users_only_see_and_change_their_own_rows(make_user):
    alice, bob = make_user("alice"), make_user("bob")
    _seed(alice, "A1")
    _seed(bob, "B1")
    events, scenarios = db_store.load_workspace(alice)
    assert list(events["customer_id"]) == ["A1"] and list(scenarios["scenario_name"]) == ["plan-A1"]

    db_store.clear_user_events(alice)
    assert db_store.load_workspace(alice)[0].empty
    assert list(db_store.load_workspace(bob)[0]["customer_id"]) == ["B1"]

    db_store.delete_user_account(alice)
    assert list(db_store.load_workspace(bob)[1]["scenario_name"]) == ["plan-B1"]
    with pytest.raises(PermissionDenied):
        db_store.load_workspace(alice)


def test_viewer_cannot_write(make_user):
    viewer = make_user("vic", role="viewer")
    for call in (lambda: _seed(viewer, "V1"), lambda: db_store.clear_user_events(viewer)):
        with pytest.raises(PermissionDenied):
            call()
    assert db_store.load_workspace(viewer)[0].empty


@pytest.mark.parametrize("call", [
    lambda a: admin.list_users(a),
    lambda a: admin.set_role(a, a.id + 1, "admin"),
    lambda a: admin.unlock_user(a, "alice"),
    lambda a: admin.read_logs(a),
    lambda a: admin.dlq_size(a),
    lambda a: admin.replay_dlq(a),
    lambda a: admin.create_backup(a),
    lambda a: admin.list_backups(a),
])
def test_admin_functions_check_the_role_in_the_database(make_user, call):
    analyst = make_user("ann")
    forged = dataclasses.replace(analyst, role="admin")  # what the browser session claims is ignored
    for actor in (analyst, forged):
        with pytest.raises(PermissionDenied):
            call(actor)


def test_admin_can_manage_roles_and_it_ends_the_old_session(make_user):
    root, bob = make_user("root", role="admin"), make_user("bob")
    session = auth.new_ui_session(bob)
    assert set(admin.list_users(root)["username"]) == {"root", "bob"}
    admin.set_role(root, bob.id, "viewer")
    assert auth.validate_ui_session(session)[0] is None
    with pytest.raises(PermissionDenied):
        db_store.load_workspace(bob)
    with pytest.raises(ValueError):
        admin.set_role(root, root.id, "viewer")
    with pytest.raises(ValueError):
        admin.set_role(root, bob.id, "owner")


def test_existing_database_is_upgraded_without_losing_data():
    """The table layout the previous version created, including username-only ownership."""
    salt = "cd" * 16
    legacy = salt + "$" + hashlib.pbkdf2_hmac("sha256", b"oldpass1", salt.encode(), 100_000).hex()
    conn = sqlite3.connect(db_store.sqlite_path())
    conn.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
            display_name TEXT NOT NULL, email TEXT NOT NULL, password_hash TEXT NOT NULL,
            failed_attempts INTEGER NOT NULL DEFAULT 0, reset_code TEXT, reset_expires_at TEXT,
            created_at TEXT NOT NULL);
        CREATE TABLE user_events (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL,
            customer_id TEXT NOT NULL, tenure_months INTEGER, monthly_spend REAL, usage_drop_pct REAL,
            support_tickets INTEGER, days_since_login INTEGER, is_annual_plan INTEGER, predicted_cate REAL,
            expected_net_value REAL, cohort TEXT, recommended_action TEXT, created_at TEXT NOT NULL);
        CREATE TABLE user_scenarios (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL,
            scenario_name TEXT NOT NULL, budget_cap REAL, offer_cost REAL, multiplier REAL,
            expected_roi REAL, created_at TEXT NOT NULL);
    """)
    for name in ("dana", "eli"):
        conn.execute(
            "INSERT INTO users (username, display_name, email, password_hash, reset_code, created_at) "
            "VALUES (?, ?, ?, ?, '123456', '2026-01-01')", (name, name, f"{name}@example.com", legacy))
        conn.execute("INSERT INTO user_events (username, customer_id, created_at) VALUES (?, ?, 'x')",
                     (name, f"{name}-cust"))
    conn.commit()
    conn.close()

    dana = auth.attempt_login("dana", "oldpass1").user
    assert dana is not None and dana.role == "analyst"
    assert list(db_store.load_workspace(dana)[0]["customer_id"]) == ["dana-cust"]
    with db_store.connect() as db:
        assert db.all("SELECT reset_code FROM users WHERE reset_code IS NOT NULL") == []
