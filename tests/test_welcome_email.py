"""Welcome email on sign-up: sent once, never able to break registration, and safely escaped."""
import pytest

from app import auth, mailer, security
from conftest import PASSWORD
from src.automation import windmill_welcome_flow as flow

REAL_NOTIFY = mailer.notify  # captured before the autouse fixture swaps in a recorder
SMTP_ENV = {"SMTP_HOST": "smtp.example.test", "SMTP_USER": "sender@example.test", "SMTP_PASS": "app-pass"}


def _register(username="ann", name="Ann Lee", email="ann@example.com"):
    return auth.register_user(username, name, email, PASSWORD)


def _welcomes(outbox):
    return [m for m in outbox if m["event_type"] == "NEW_USER_SIGNUP"]


class _FakeSMTP:
    sent: list = []

    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def starttls(self, **kwargs):
        pass

    def login(self, user, password):
        pass

    def send_message(self, message):
        _FakeSMTP.sent.append(message)


@pytest.fixture
def smtp(monkeypatch):
    for key, value in SMTP_ENV.items():
        monkeypatch.setenv(key, value)
    for key in ("SMTP_PORT", "SMTP_FROM", "WINDMILL_WEBHOOK_URL", "WINDMILL_WELCOME_WEBHOOK_URL", "WINDMILL_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    _FakeSMTP.sent = []
    monkeypatch.setattr(mailer.smtplib, "SMTP", _FakeSMTP)
    return _FakeSMTP.sent


@pytest.fixture
def posts(monkeypatch, smtp):
    """Records webhook calls; set posts.status or posts.error to make them fail."""
    class Posts(list):
        status, error = 201, None

    calls = Posts()

    def post(url, **kwargs):
        calls.append((url, kwargs))
        if calls.error:
            raise calls.error
        return type("Response", (), {"status_code": calls.status})()

    monkeypatch.setattr(mailer.requests, "post", post)
    monkeypatch.setenv("WINDMILL_TOKEN", "windmill-token")
    monkeypatch.setenv("WINDMILL_WELCOME_WEBHOOK_URL", "http://localhost:8001/api/w/demo/jobs/run/p/u/me/welcome")
    return calls


def _deliver():
    subject, body, html = mailer.welcome_email("ann", "Ann", "analyst")
    return mailer.dispatch("NEW_USER_SIGNUP", "ann", "ann@example.com", subject, body, html)


def test_sent_once_on_sign_up_and_not_on_later_logins(outbox):
    assert _register()[0]
    for _ in range(3):
        assert auth.attempt_login("ann", PASSWORD).user
    assert not _register()[0]  # the name is taken, so no second welcome
    [message] = _welcomes(outbox)
    assert message["recipient_email"] == "ann@example.com"
    everything = message["subject"] + message["body"] + message["html"]
    assert PASSWORD not in everything
    for tip in ("Load Sample CRM Dataset", "Score Live Events", "Save Scenarios", mailer.DEFAULT_APP_URL):
        assert tip in message["body"] and tip in message["html"]


def test_app_url_comes_from_settings_and_bad_values_fall_back(monkeypatch):
    monkeypatch.setenv("APP_PUBLIC_URL", "https://retention.example.org")
    assert "https://retention.example.org" in mailer.welcome_email("ann", "Ann", "analyst")[1]
    for bad in ("javascript:alert(1)", "retention.example.org", "https://a.example/ x", "http://[broken"):
        monkeypatch.setenv("APP_PUBLIC_URL", bad)
        assert mailer.app_url() == mailer.DEFAULT_APP_URL, bad


def test_html_escapes_names_and_the_link(monkeypatch):
    monkeypatch.setenv("APP_PUBLIC_URL", 'https://example.org/?a="><script>')
    _, _, html = mailer.welcome_email("<b>u</b>", '<img src=x onerror="alert(1)">', "analyst")
    assert "<img" not in html and "<script>" not in html and "<b>u</b>" not in html
    assert "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;" in html


def test_sign_up_escapes_allowed_punctuation_and_refuses_markup(outbox):
    assert not _register("eve", "<script>x</script>", "eve@example.com")[0]
    assert _register("tom", 'Tom & "Jerry"', "tom@example.com")[0]
    [message] = _welcomes(outbox)
    assert "Tom &amp; &quot;Jerry&quot;" in message["html"]


def test_viewers_are_told_their_account_is_view_only():
    assert "view-only" in mailer.welcome_email("v", "V", "viewer")[1]
    assert "view-only" not in mailer.welcome_email("a", "A", "analyst")[1]


def test_sign_up_succeeds_with_no_mail_settings(monkeypatch):
    for key in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS", "WINDMILL_WEBHOOK_URL", "WINDMILL_WELCOME_WEBHOOK_URL"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(mailer, "notify", REAL_NOTIFY)
    assert _register()[0] and auth.attempt_login("ann", PASSWORD).user


@pytest.mark.parametrize("broken", ["notify", "welcome_email"])
def test_sign_up_succeeds_when_preparing_the_email_raises(monkeypatch, broken):
    def boom(*args, **kwargs):
        raise RuntimeError("can't start new thread")

    monkeypatch.setattr(mailer, broken, boom)
    assert _register()[0] and auth.attempt_login("ann", PASSWORD).user


def test_unexpected_smtp_error_is_contained(monkeypatch, smtp):
    def boom(*args, **kwargs):
        raise RuntimeError("unexpected")

    monkeypatch.setattr(mailer.smtplib, "SMTP", boom)
    assert _deliver() is False


def test_smtp_sends_text_and_html(smtp):
    assert _deliver()
    [message] = smtp
    assert [part.get_content_type() for part in message.iter_parts()] == ["text/plain", "text/html"]


def test_welcome_webhook_is_authenticated_and_replaces_smtp(posts, smtp):
    assert _deliver()
    [(url, sent)] = posts
    assert url.startswith("http://localhost:8001/") and sent["allow_redirects"] is False
    assert sent["headers"] == {"Authorization": "Bearer windmill-token"}
    assert sent["json"]["html"] and sent["json"]["recipient_email"] == "ann@example.com"
    assert not smtp


@pytest.mark.parametrize("failure", ["status", "error"])
def test_failing_webhook_falls_back_to_smtp(posts, smtp, failure):
    if failure == "status":
        posts.status = 500
    else:
        posts.error = ConnectionError("down")
    assert _deliver() and len(posts) == 1 and len(smtp) == 1


@pytest.mark.parametrize("url", ["http://app.windmill.dev/x", "https://evil.example/x", "ftp://localhost/x",
                                 "http://user:pw@localhost/x", "http://[broken"])
def test_unsafe_webhook_urls_are_never_called(monkeypatch, posts, smtp, url):
    monkeypatch.setenv("WINDMILL_WELCOME_WEBHOOK_URL", url)
    assert _deliver() and not posts and len(smtp) == 1


def test_allow_listed_https_host_is_called(monkeypatch, posts):
    monkeypatch.setattr(security.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 443))])
    monkeypatch.setenv("WINDMILL_WELCOME_WEBHOOK_URL", "https://app.windmill.dev/api/w/demo/jobs/run/p/x")
    assert _deliver() and len(posts) == 1


def test_webhook_without_a_token_is_skipped(monkeypatch, posts, smtp):
    monkeypatch.delenv("WINDMILL_TOKEN")
    assert _deliver() and not posts and len(smtp) == 1


def test_other_emails_never_use_the_welcome_webhook(posts, smtp):
    assert mailer.dispatch("PASSWORD_RESET", "ann", "ann@example.com", "Code", "123456")
    assert not posts and len(smtp) == 1


def test_windmill_script_sends_what_the_app_posts(monkeypatch, posts):
    assert _deliver()
    sent = []

    class Server(_FakeSMTP):
        def send_message(self, message):
            sent.append(message)

    monkeypatch.setattr(flow.smtplib, "SMTP", Server)
    result = flow.main(**posts[0][1]["json"])
    assert result == {"status": "SENT", "event_type": "NEW_USER_SIGNUP", "username": "ann"}
    assert sent[0]["To"] == "ann@example.com" and sent[0].is_multipart()


def test_windmill_script_fails_loudly_without_smtp(monkeypatch):
    for key in SMTP_ENV:
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(RuntimeError, match="SMTP_HOST"):
        flow.main("ann@example.com", "Hi", "Body")
