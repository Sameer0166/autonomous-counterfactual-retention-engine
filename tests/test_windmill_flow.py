"""The Windmill script against the real scoring API, without a network."""
import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.automation import windmill_retention_flow as flow

API_KEY = "windmill-test-key-0123456789abcdef"
EVENT = {
    "customer_id": "CUST_1",
    "tenure_months": 16,
    "monthly_spend": 150.0,
    "usage_drop_pct": 45.0,
    "support_tickets": 0,
    "days_since_login": 10,
    "is_annual_plan": 0,
    "offer_cost": 10.0,
    "retention_value_multiplier": 3.0,
}


@pytest.fixture
def wired(monkeypatch, tmp_path):
    client = TestClient(app)
    monkeypatch.setattr(
        flow.requests, "post", lambda url, json, headers, **_: client.post("/score", json=json, headers=headers)
    )
    monkeypatch.setattr(flow, "DECISION_LOG_PATH", str(tmp_path / "decisions.csv"))
    monkeypatch.setattr(flow, "DLQ_PATH", str(tmp_path / "dlq.jsonl"))
    monkeypatch.setenv("SCORING_API_KEY", API_KEY)
    return monkeypatch


def test_matching_key_is_accepted(wired):
    summary = flow.main([EVENT])
    assert summary["processed_count"] == 1 and summary["dlq_count"] == 0


def test_wrong_key_goes_to_the_dead_letter_queue(wired):
    wired.setattr("src.api.main.get_setting", lambda key, default="": "a-different-key-0123456789abcdef")
    summary = flow.main([EVENT])
    assert summary["dlq_count"] == 1 and "401" in summary["results"][0]["reason"]


def test_missing_key_fails_with_a_clear_message(wired):
    wired.delenv("SCORING_API_KEY")
    with pytest.raises(RuntimeError, match="WHITELIST_ENVS"):
        flow.main([EVENT])


def test_key_is_never_sent_over_plain_http_to_another_machine(wired):
    with pytest.raises(ValueError, match="https"):
        flow.main([EVENT], api_url="http://scoring.example.com")
