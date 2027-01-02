"""
Windmill-compatible Python orchestration script for the Autonomous Counterfactual
Customer Retention Engine.

- In Windmill: Import this script into a Windmill Flow or Schedule (e.g., every 5 mins)
  and pass `events` or `api_url` as input parameters.
- Standalone CLI: Run `python src/automation/windmill_retention_flow.py` to execute
  an automated batch of live CRM events immediately.
"""

import json
import os
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit
import pandas as pd
import requests

DEFAULT_API_URL = os.getenv("SCORING_API_URL", "http://127.0.0.1:8000")
DECISION_LOG_PATH = "data/processed/decision_logs.csv"
DLQ_PATH = "data/processed/dlq_events.jsonl"


def _write_dlq(event: dict[str, Any], reason: str, attempts: int) -> None:
    os.makedirs(os.path.dirname(DLQ_PATH), exist_ok=True)
    record = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "orchestrator": "windmill",
        "reason": reason,
        "attempts": attempts,
        "event": event,
    }
    with open(DLQ_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def _append_log(entry: dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(DECISION_LOG_PATH), exist_ok=True)
    df_row = pd.DataFrame([entry])
    header = not os.path.exists(DECISION_LOG_PATH)
    df_row.to_csv(DECISION_LOG_PATH, mode="a", index=False, header=header)


def score_and_route_single(
    event: dict[str, Any],
    api_url: str = DEFAULT_API_URL,
    max_retries: int = 3,
    base_backoff: float = 0.5,
) -> dict[str, Any]:
    last_error = ""
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.post(
                f"{api_url}/score", json=event, timeout=5, allow_redirects=False,
                headers={"X-API-Key": os.getenv("SCORING_API_KEY", "")},
            )
            if resp.status_code == 200:
                scored = resp.json()
                decision = {
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "orchestrator": "windmill",
                    "customer_id": scored["customer_id"],
                    "predicted_cate": scored["predicted_cate"],
                    "expected_net_value": scored["expected_net_value"],
                    "cohort": scored["cohort"],
                    "recommended_action": scored["recommended_action"],
                    "status": "PROCESSED",
                }
                _append_log(decision)
                return decision

            if 400 <= resp.status_code < 500 and resp.status_code != 429:
                last_error = f"HTTP {resp.status_code}: {resp.text}"
                break

            last_error = f"Transient HTTP {resp.status_code}"
        except requests.RequestException as exc:
            last_error = f"Network error: {exc}"

        if attempt < max_retries:
            time.sleep(base_backoff * (2 ** (attempt - 1)))

    _write_dlq(event=event, reason=last_error, attempts=max_retries)
    return {
        "customer_id": event.get("customer_id", "UNKNOWN"),
        "orchestrator": "windmill",
        "status": "DLQ",
        "reason": last_error,
    }


def main(
    events: list[dict[str, Any]] | None = None,
    api_url: str = DEFAULT_API_URL,
) -> dict[str, Any]:
    """Windmill entry point: processes a batch of customer events and returns summary metrics."""
    if not os.getenv("SCORING_API_KEY"):
        raise RuntimeError(
            "SCORING_API_KEY is not set for this job. Use the same value as the scoring API; "
            "on a Windmill worker it must also be listed in WHITELIST_ENVS."
        )
    target = urlsplit(api_url)
    if target.scheme != "https" and target.hostname not in ("localhost", "127.0.0.1", "host.docker.internal"):
        raise ValueError("SCORING_API_URL must use https; plain http is only for an API on this machine.")
    if not events:
        # Default sample batch from processed CRM records when triggered without custom payload
        crm_path = "data/processed/synthetic_crm.csv"
        if os.path.exists(crm_path):
            sample_df = pd.read_csv(crm_path).head(5)
            events = [
                {
                    "customer_id": str(r["customer_id"]),
                    "tenure_months": int(r["tenure_months"]),
                    "monthly_spend": float(r["monthly_spend"]),
                    "usage_drop_pct": float(r["usage_drop_pct"]),
                    "support_tickets": int(r["support_tickets"]),
                    "days_since_login": int(r["days_since_login"]),
                    "is_annual_plan": int(r["is_annual_plan"]),
                    "offer_cost": 10.0,
                    "retention_value_multiplier": 3.0,
                }
                for _, r in sample_df.iterrows()
            ]
        else:
            events = []

    results = [score_and_route_single(evt, api_url=api_url) for evt in events]
    processed = [r for r in results if r["status"] == "PROCESSED"]
    dlq = [r for r in results if r["status"] == "DLQ"]
    triggered = [r for r in processed if r["recommended_action"] == "TRIGGER_RETENTION_OFFER"]
    suppressed = [r for r in processed if r["recommended_action"] == "SUPPRESS_OUTREACH"]

    return {
        "total_events": len(events),
        "processed_count": len(processed),
        "dlq_count": len(dlq),
        "offers_triggered": len(triggered),
        "sleeping_dogs_suppressed": len(suppressed),
        "total_expected_net_value": round(sum(r["expected_net_value"] for r in triggered), 2),
        "results": results,
    }


if __name__ == "__main__":
    summary = main()
    print(json.dumps(summary, indent=2))
