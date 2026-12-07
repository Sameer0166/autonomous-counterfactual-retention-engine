import os
import pandas as pd
from fastapi.testclient import TestClient
from src.api.main import app

client = TestClient(app)


def test_processed_datasets_exist():
    assert os.path.exists("data/processed/hillstrom_clean.csv")
    assert os.path.exists("data/processed/synthetic_crm.csv")
    assert os.path.exists("data/processed/scored_crm_test.csv")
    df_crm = pd.read_csv("data/processed/synthetic_crm.csv")
    assert len(df_crm) == 10000


def test_api_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["model_loaded"] is True


def test_api_score_valid_payload():
    payload = {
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
    resp = client.post("/score", json=payload)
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


def test_api_score_invalid_payload_returns_422():
    bad_payload = {
        "customer_id": "CUST_BAD",
        "tenure_months": -1,
        "monthly_spend": 100.0,
        "usage_drop_pct": 20.0,
        "support_tickets": 0,
        "days_since_login": 5,
        "is_annual_plan": 0,
    }
    resp = client.post("/score", json=bad_payload)
    assert resp.status_code == 422
