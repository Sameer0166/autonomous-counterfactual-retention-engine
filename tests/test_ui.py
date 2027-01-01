"""Drives the real dashboard script headlessly."""
from streamlit.testing.v1 import AppTest

from app import auth, db_store
from conftest import PASSWORD, ROOT


def _app():
    return AppTest.from_file(str(ROOT / "app" / "dashboard.py"), default_timeout=90)


def _widget(elements, label):
    return next(e for e in elements if e.label == label)


def _sign_in(username, password=PASSWORD):
    at = _app().run()
    _widget(at.text_input, "Username").input(username)
    _widget(at.text_input, "Password").input(password)
    _widget(at.button, "Sign In").click().run()
    assert not at.exception, [e.message for e in at.exception]
    return at


def _register(username, role=None):
    ok, message = auth.register_user(username, username.title(), f"{username}@example.com", PASSWORD)
    assert ok, message
    if role:
        with db_store.connect() as db:
            db.execute("UPDATE users SET role = ? WHERE username = ?", (role, username))


def _labels(at):
    return [b.label for b in at.button]


def test_signed_out_visitor_only_gets_the_sign_in_page():
    at = _app().run()
    assert not at.exception
    assert "Sign In" in _labels(at) and not at.tabs


def test_analyst_can_score_and_save_then_sign_out():
    _register("ann")
    at = _sign_in("ann")
    assert [t.label for t in at.tabs] == ["Analytics & ROI", "Live Event Scorer",
                                          "Saved Scenarios & Events", "Account & Data"]
    _widget(at.button, "Save Scenario").click().run()
    _widget(at.button, "Score & Save Event").click().run()
    assert not at.exception and not at.error, [e.value for e in at.error]
    user = auth.attempt_login("ann", PASSWORD).user
    events, scenarios = db_store.load_workspace(user)
    assert len(events) == 1 and len(scenarios) == 1
    _widget(at.button, "Sign Out").click().run()
    assert "Sign In" in _labels(at) and not at.tabs


def test_viewer_write_controls_are_disabled():
    _register("vic", role="viewer")
    at = _sign_in("vic")
    assert _widget(at.button, "Save Scenario").disabled
    assert _widget(at.button, "Score & Save Event").disabled


def test_admin_gets_the_admin_tab():
    _register("root", role="admin")
    at = _sign_in("root")
    assert at.tabs[-1].label == "Admin"
    assert not at.error, [e.value for e in at.error]


def test_wrong_password_shows_attempts_left():
    _register("ann")
    at = _sign_in("ann", "not-the-password")
    assert any("4 attempt(s) left" in w.value for w in at.warning)
