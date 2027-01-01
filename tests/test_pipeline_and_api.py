import os

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from conftest import PASSWORD, ROOT
from src.api.main import SESSION_COOKIE, app, limiter

API_KEY = "test-key-0123456789-abcdefghij"
PROCESSED = ROOT / "data" / "processed"
PAYLOAD = {
    "customer_id": "CUST_TEST_01",
    "tenure_months": 14,
    "monthly_spend": 120.0,
    "usage_drop_pct": 38.5,
    "support_tickets": 1,
    "days_since_login": 12,
    "is_annual_plan": 0,
    "offer_cost": 10.0,
    "retention_value_multiplier": 3.0,
}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("SCORING_API_KEY", API_KEY)
    limiter.reset()
    return TestClient(app, base_url="https://testserver")  # the session cookie is Secure


def _score(client, payload=None, **headers):
    return client.post("/score", json=payload or PAYLOAD, headers=headers)


def test_processed_datasets_exist():
    assert os.path.exists(PROCESSED / "scored_crm_test.csv")


@pytest.mark.skipif(not (PROCESSED / "synthetic_crm.csv").exists(),
                    reason="generated files are not committed; run src/data/prepare_data.py first")
def test_generated_datasets():
    assert os.path.exists(PROCESSED / "hillstrom_clean.csv")
    assert len(pd.read_csv(PROCESSED / "synthetic_crm.csv")) == 10000


def test_api_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["model_loaded"] is True


def test_api_score_valid_payload(client):
    resp = _score(client, **{"X-API-Key": API_KEY})
    assert resp.status_code == 200
    data = resp.json()
    assert data["customer_id"] == "CUST_TEST_01"
    assert "predicted_cate" in data
    assert "expected_net_value" in data
    assert data["recommended_action"] in {
        "TRIGGER_RETENTION_OFFER",
        "SUPPRESS_OUTREACH",
        "SKIP_NO_OFFER",
        "HOLD_LOW_NET_ROI",
    }


def test_api_score_invalid_payload_returns_422(client):
    bad = dict(PAYLOAD, customer_id="CUST_BAD", tenure_months=-1)
    assert _score(client, bad, **{"X-API-Key": API_KEY}).status_code == 422


def test_api_requires_authentication(client, monkeypatch):
    assert _score(client).status_code == 401
    assert _score(client, **{"X-API-Key": "wrong"}).status_code == 401
    monkeypatch.setenv("SCORING_API_KEY", "short")  # too weak to be accepted at all
    assert _score(client, **{"X-API-Key": "short"}).status_code == 401


def test_api_rejects_bad_input_without_echoing_it(client):
    headers = {"X-API-Key": API_KEY, "Content-Type": "application/json"}
    resp = _score(client, dict(PAYLOAD, customer_id="=cmd|calc"), **{"X-API-Key": API_KEY})
    assert resp.status_code == 422 and "cmd|calc" not in resp.text
    body = '{"customer_id":"A","tenure_months":5,"monthly_spend":NaN,"usage_drop_pct":1,' \
           '"support_tickets":0,"days_since_login":1,"is_annual_plan":0}'
    assert client.post("/score", content=body, headers=headers).status_code == 422
    assert client.post("/score", content="x" * 20_000, headers=headers).status_code == 413


def test_api_session_cookie_flow(client, make_user):
    make_user("ann")
    assert client.post("/auth/login", json={"username": "ann", "password": "bad-password"}).status_code == 401
    resp = client.post("/auth/login", json={"username": "ann", "password": PASSWORD})
    assert resp.status_code == 200
    cookie = resp.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie
    token = client.cookies[SESSION_COOKIE]

    assert _score(client).status_code == 200
    assert _score(client, Origin="https://evil.test").status_code == 403
    assert client.post("/auth/logout").status_code == 200
    client.cookies.set(SESSION_COOKIE, token)
    assert _score(client).status_code == 401  # revoked on the server, not just deleted in the browser


def test_api_viewer_cannot_score(client, make_user):
    make_user("vic", role="viewer")
    assert client.post("/auth/login", json={"username": "vic", "password": PASSWORD}).status_code == 200
    assert _score(client).status_code == 403


def test_api_login_locks_out(client):
    codes = [client.post("/auth/login", json={"username": "mallory", "password": "guess-guess"}).status_code
             for _ in range(6)]
    assert codes[:4] == [401] * 4 and codes[4:] == [429, 429]


def test_api_docs_are_off_and_security_headers_set(client):
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/health").headers["x-content-type-options"] == "nosniff"
