import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from app.security import is_allowed_api_url, sanitize_for_export

_ROOT = Path(__file__).resolve().parents[2]
API_URL = os.getenv("SCORING_API_URL", "http://127.0.0.1:8000")
DECISION_LOG_PATH = str(_ROOT / "data" / "processed" / "decision_logs.csv")
DLQ_PATH = str(_ROOT / "data" / "processed" / "dlq_events.jsonl")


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
    df_row = sanitize_for_export(pd.DataFrame([row]))
    header = not os.path.exists(DECISION_LOG_PATH)
    df_row.to_csv(DECISION_LOG_PATH, mode="a", index=False, header=header)


def process_event(event: dict, max_retries: int = 3, base_backoff: float = 0.5, dead_letter: bool = True) -> dict:
    """Score a customer event with retry on transient failures and DLQ fallback on failure."""
    if not is_allowed_api_url(API_URL):
        raise ValueError("SCORING_API_URL must use https (plain http is allowed for localhost only).")
    headers = {"X-API-Key": os.getenv("SCORING_API_KEY", "")}
    last_error = ""
    attempt = 0
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.post(
                f"{API_URL}/score", json=event, headers=headers, timeout=5, allow_redirects=False
            )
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

    if dead_letter:
        write_dlq(event=event, reason=last_error, attempts=attempt)
    return {
        "customer_id": event.get("customer_id", "UNKNOWN"),
        "status": "DLQ",
        "reason": last_error,
    }


def _dlq_lines() -> list[str]:
    if not os.path.exists(DLQ_PATH):
        return []
    with open(DLQ_PATH, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def dlq_size() -> int:
    return len(_dlq_lines())


def replay_dlq() -> dict:
    """Retry any events currently sitting in the Dead-Letter Queue."""
    lines = _dlq_lines()
    if not lines:
        return {"replayed": 0, "remaining": 0}

    remaining = []
    replayed_ok = 0
    for line in lines:
        try:
            event = json.loads(line)["event"]
        except (ValueError, KeyError, TypeError):
            remaining.append(line)  # keep unreadable records for inspection
            continue
        if process_event(event, dead_letter=False).get("status") == "PROCESSED":
            replayed_ok += 1
        else:
            remaining.append(line)

    temp = DLQ_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as f:
        f.writelines(r + "\n" for r in remaining)
    os.replace(temp, DLQ_PATH)
    return {"replayed": replayed_ok, "remaining": len(remaining)}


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
    if not os.getenv("SCORING_API_KEY"):
        raise SystemExit("Set SCORING_API_KEY (the same value the API uses) before sending events.")
    for evt in sample_events:
        print(process_event(evt))
