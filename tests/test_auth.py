import hashlib
import re

from app import auth, db_store
from app.security import hash_password, verify_password
from conftest import PASSWORD


def _row(sql, params=()):
    with db_store.connect() as db:
        return db.one(sql, params)


def test_passwords_are_stored_as_argon2id(make_user):
    make_user()
    stored = _row("SELECT password_hash FROM users WHERE username = 'alice'")[0]
    assert stored.startswith("$argon2id$") and PASSWORD not in stored


def test_legacy_pbkdf2_hash_still_signs_in_and_is_upgraded():
    salt = "ab" * 16
    legacy = salt + "$" + hashlib.pbkdf2_hmac("sha256", b"oldpass1", salt.encode(), 100_000).hex()
    with db_store.connect() as db:
        db.execute(
            "INSERT INTO users (username, display_name, email, password_hash, created_at) "
            "VALUES ('old', 'Old', 'old@example.com', ?, '2026-01-01')", (legacy,))
    assert auth.attempt_login("old", "wrong-pass").user is None
    assert auth.attempt_login("old", "oldpass1").user is not None
    assert _row("SELECT password_hash FROM users WHERE username = 'old'")[0].startswith("$argon2id$")
    assert auth.attempt_login("old", "oldpass1").user is not None


def test_sixth_attempt_is_locked_out_even_with_the_right_password(make_user, outbox, monkeypatch):
    make_user()
    outbox.clear()
    for _ in range(4):
        result = auth.attempt_login("alice", "nope-nope")
        assert result.user is None and result.retry_after == 0
    assert auth.attempt_login("alice", "nope-nope").retry_after > 0
    blocked = auth.attempt_login("alice", PASSWORD)
    assert blocked.user is None and 0 < blocked.retry_after <= auth.LOCK_WINDOW + 1
    assert [m["event_type"] for m in outbox] == ["ACCOUNT_LOCKOUT"]  # one alert, not one per guess

    real_time = auth.time.time
    monkeypatch.setattr(auth.time, "time", lambda: real_time() + auth.LOCK_WINDOW + 5)
    assert auth.attempt_login("alice", PASSWORD).user is not None


def test_ip_limit_applies_across_usernames():
    for i in range(20):
        auth.attempt_login(f"guess{i}", "nope-nope", ip="203.0.113.9")
    assert auth.attempt_login("someone", "nope-nope", ip="203.0.113.9").retry_after > 0
    assert auth.attempt_login("someone", "nope-nope", ip="198.51.100.4").retry_after == 0


def test_unknown_and_known_usernames_get_the_same_answer(make_user):
    make_user()
    assert auth.attempt_login("alice", "nope-nope").message == auth.attempt_login("ghost", "nope-nope").message


def test_registration_rules(make_user, monkeypatch):
    make_user()
    monkeypatch.setenv("ADMIN_USERNAMES", "boss")
    attempts = [
        ("bob", "Bob", "bob@example.com", "short"),
        ("b!", "Bob", "bob@example.com", PASSWORD),
        ("bob", "Bob", "not-an-email", PASSWORD),
        ("bob", "Visit http://evil.test", "bob@example.com", PASSWORD),
        ("bob", "<img src=x>", "bob@example.com", PASSWORD),
        ("alice", "Alice", "other@example.com", PASSWORD),
        ("boss", "Boss", "boss@example.com", PASSWORD),
    ]
    for args in attempts:
        assert auth.register_user(*args)[0] is False, args


def test_reset_code_is_emailed_hashed_and_never_returned(make_user, outbox):
    user = make_user()
    session = auth.new_ui_session(user)
    token = auth.create_api_session(user)
    outbox.clear()
    ok, message = auth.request_password_reset("alice", "alice@example.com")
    code = re.search(r"\b\d{6}\b", outbox[-1]["body"]).group()
    assert ok and code not in message
    assert message == auth.request_password_reset("ghost", "ghost@example.com")[1]
    stored = _row("SELECT reset_code FROM users WHERE username = 'alice'")[0]
    assert stored != code and verify_password(code, stored)

    assert auth.complete_password_reset("alice", "alice@example.com", code, "brand-new-pass-1")[0]
    assert auth.attempt_login("alice", PASSWORD).user is None
    assert auth.attempt_login("alice", "brand-new-pass-1").user is not None
    assert auth.validate_ui_session(session)[0] is None
    assert auth.resolve_api_session(token) is None
    assert not auth.complete_password_reset("alice", "alice@example.com", code, "another-pass-22")[0]


def test_reset_code_stops_working_after_five_guesses(make_user, outbox):
    make_user()
    auth.request_password_reset("alice", "alice@example.com")
    code = re.search(r"\b\d{6}\b", outbox[-1]["body"]).group()
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(auth.MAX_CODE_GUESSES):
        assert not auth.complete_password_reset("alice", "alice@example.com", wrong, "brand-new-pass-1")[0]
    assert not auth.complete_password_reset("alice", "alice@example.com", code, "brand-new-pass-1")[0]


def test_reset_is_refused_when_email_is_not_configured(make_user, monkeypatch):
    make_user()
    monkeypatch.setattr(auth.mailer, "is_configured", lambda: False)
    ok, message = auth.request_password_reset("alice", "alice@example.com")
    assert not ok and not re.search(r"\d{6}", message)


def test_reset_requests_are_capped_per_day(make_user, monkeypatch):
    make_user()
    clock = [auth.time.time()]
    monkeypatch.setattr(auth.time, "time", lambda: clock[0])
    results = []
    for _ in range(11):
        results.append(auth.request_password_reset("alice", "alice@example.com")[0])
        clock[0] += 16 * 60  # outside the 15-minute window each time
    assert results == [True] * 10 + [False]


def test_sessions_expire_when_idle_or_too_old(make_user):
    user = make_user()
    session = auth.new_ui_session(user)
    assert auth.validate_ui_session(session)[0] is not None
    session["last_seen"] -= 31 * 60
    assert auth.validate_ui_session(session)[0] is None
    session = auth.new_ui_session(user)
    session["issued_at"] -= 9 * 3600
    assert auth.validate_ui_session(session)[0] is None


def test_admin_usernames_are_promoted_at_sign_in(make_user, monkeypatch):
    make_user("carol")
    monkeypatch.setenv("ADMIN_USERNAMES", "carol")
    assert auth.attempt_login("carol", PASSWORD).user.role == "admin"


def test_hash_password_is_salted():
    assert hash_password(PASSWORD) != hash_password(PASSWORD)
