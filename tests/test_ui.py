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


def _load_sample(at):
    _widget(at.button, "Load Sample CRM Dataset").click().run()
    assert not at.exception, [e.message for e in at.exception]


def _page_table(at):
    return next(d.value for d in at.dataframe if "assigned_cohort" in d.value.columns and "customer_id" in d.value.columns)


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
    _load_sample(at)
    _widget(at.button, "Save Scenario").click().run()
    assert "Scenario saved." in [m.value for m in at.success]
    _widget(at.button, "Score & Save Event").click().run()
    assert "Event scored and saved." in [m.value for m in at.success]
    assert not at.exception and not at.error, [e.value for e in at.error]
    user = auth.attempt_login("ann", PASSWORD).user
    events, scenarios = db_store.load_workspace(user)
    assert len(events) == 1 and len(scenarios) == 1
    _widget(at.button, "Sign Out").click().run()
    assert "Sign In" in _labels(at) and not at.tabs


def test_viewer_write_controls_are_disabled():
    _register("vic", role="viewer")
    at = _sign_in("vic")
    _load_sample(at)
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


def test_new_user_starts_empty_and_can_load_the_sample():
    _register("ann")
    at = _sign_in("ann")
    assert "Load Sample CRM Dataset" in _labels(at)
    assert "Save Scenario" not in _labels(at) and not at.dataframe
    _load_sample(at)
    assert "Load Sample CRM Dataset" not in _labels(at)
    assert len(_page_table(at)) == 25


def test_customer_table_pages_without_repeating_rows():
    _register("ann")
    at = _sign_in("ann")
    _load_sample(at)
    first = list(_page_table(at)["customer_id"])
    _widget(at.number_input, "Page").set_value(2).run()
    assert not set(first) & set(_page_table(at)["customer_id"])
    _widget(at.selectbox, "Rows per page").set_value(100).run()
    assert not at.exception and len(_page_table(at)) == 100


def test_idle_session_is_refused_between_full_reruns():
    _register("ann")
    user = auth.attempt_login("ann", PASSWORD).user
    session = auth.new_ui_session(user)
    assert auth.keep_session_alive(session) == ""
    session["last_seen"] -= 31 * 60
    assert "inactivity" in auth.keep_session_alive(session)


def test_removed_account_is_noticed_within_a_minute():
    _register("ann")
    user = auth.attempt_login("ann", PASSWORD).user
    session = auth.new_ui_session(user)
    with db_store.connect() as db:
        db.execute("DELETE FROM users WHERE username = ?", ("ann",))
    assert auth.keep_session_alive(session) == ""  # still inside the recheck window
    session["checked_at"] -= auth.SESSION_RECHECK_SECONDS
    assert auth.keep_session_alive(session)
    assert auth.keep_session_alive(None)


def _scripts(at):
    return [block.proto for block in at.get("html") if block.proto.unsafe_allow_javascript]


def test_sign_in_page_runs_no_javascript():
    at = _app().run()
    assert not at.exception and not _scripts(at)


def test_animated_background_is_opt_in():
    _register("ann")
    at = _sign_in("ann")
    assert not _scripts(at)
    _widget(at.toggle, "Animated background").set_value(True).run()
    [script] = _scripts(at)
    assert "prefers-reduced-motion" in script.body and "document.hidden" in script.body
    _widget(at.toggle, "Animated background").set_value(False).run()
    assert not at.exception and not _scripts(at)
