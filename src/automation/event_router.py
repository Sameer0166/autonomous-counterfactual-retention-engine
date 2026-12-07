import json
import os
import time
from datetime import datetime, timezone
import pandas as pd
import requests

API_URL = os.getenv("SCORING_API_URL", "http://127.0.0.1:8000")
DECISION_LOG_PATH = "data/processed/decision_logs.csv"
DLQ_PATH = "data/processed/dlq_events.jsonl"


def write_dlq(event: dict, reason: str, attempts: int) -> None:
    os.makedirs(os.path.dirname(DLQ_PATH), exist_ok=True)
    record = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "reason": reason,
        "attempts": attempts,
        "event": event,
    }
    with open(DLQ_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def append_decision_log(row: dict) -> None:
    os.makedirs(os.path.dirname(DECISION_LOG_PATH), exist_ok=True)
    df_row = pd.DataFrame([row])
    header = not os.path.exists(DECISION_LOG_PATH)
    df_row.to_csv(DECISION_LOG_PATH, mode="a", index=False, header=header)


def process_event(event: dict, max_retries: int = 3, base_backoff: float = 0.5) -> dict:
    """Score a customer event with retry on transient failures and DLQ fallback on failure."""
    last_error = ""
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.post(f"{API_URL}/score", json=event, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                log_entry = {
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "customer_id": data["customer_id"],
                    "predicted_cate": data["predicted_cate"],
                    "expected_net_value": data["expected_net_value"],
                    "cohort": data["cohort"],
                    "recommended_action": data["recommended_action"],
                    "status": "PROCESSED",
                }
                append_decision_log(log_entry)
                return log_entry

            if 400 <= resp.status_code < 500 and resp.status_code != 429:
                last_error = f"HTTP {resp.status_code}: {resp.text}"
                break

            last_error = f"Transient HTTP {resp.status_code}"
        except requests.RequestException as exc:
            last_error = f"Network error: {exc}"

        if attempt < max_retries:
            time.sleep(base_backoff * (2 ** (attempt - 1)))

    write_dlq(event=event, reason=last_error, attempts=max_retries)
    return {
        "customer_id": event.get("customer_id", "UNKNOWN"),
        "status": "DLQ",
        "reason": last_error,
    }


def replay_dlq() -> None:
    """Retry any events currently sitting in the Dead-Letter Queue."""
    if not os.path.exists(DLQ_PATH):
        print("No DLQ file found.")
        return

    with open(DLQ_PATH, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    if not lines:
        print("DLQ is empty.")
        return

    remaining = []
    replayed_ok = 0
    for line in lines:
        item = json.loads(line)
        res = process_event(item["event"])
        if res.get("status") == "PROCESSED":
            replayed_ok += 1
        else:
            remaining.append(line)

    with open(DLQ_PATH, "w", encoding="utf-8") as f:
        for r in remaining:
            f.write(r + "\n")

    print(f"Replay finished: {replayed_ok} processed, {len(remaining)} still in DLQ.")


if __name__ == "__main__":
    sample_events = [
        {
            "customer_id": "CUST_EVT_01",
            "tenure_months": 16,
            "monthly_spend": 140.0,
            "usage_drop_pct": 40.0,
            "support_tickets": 1,
            "days_since_login": 10,
            "is_annual_plan": 0,
            "offer_cost": 10.0,
            "retention_value_multiplier": 3.0,
        },
        {
            "customer_id": "CUST_EVT_02",
            "tenure_months": 24,
            "monthly_spend": 95.0,
            "usage_drop_pct": 25.0,
            "support_tickets": 5,
            "days_since_login": 8,
            "is_annual_plan": 1,
            "offer_cost": 10.0,
            "retention_value_multiplier": 3.0,
        },
        {
            "customer_id": "CUST_BAD_03",
            "tenure_months": -5,
            "monthly_spend": 100.0,
            "usage_drop_pct": 30.0,
            "support_tickets": 0,
            "days_since_login": 5,
            "is_annual_plan": 0,
        },
    ]
    for evt in sample_events:
        print(process_event(evt))
