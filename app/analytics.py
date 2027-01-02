"""Campaign economics, cohorts and targeting. Pure pandas/numpy, so it is easy to test."""
import math

import numpy as np
import pandas as pd

PERSUADABLE = "Persuadable (Target)"
SLEEPING_DOG = "Sleeping Dog (Suppress)"
SURE_THING = "Sure Thing (Skip)"
LOST_CAUSE = "Lost Cause / Low Lift (Skip)"
COHORTS = (PERSUADABLE, SURE_THING, LOST_CAUSE, SLEEPING_DOG)
# One colour per cohort, used by every chart.
COHORT_COLORS = {PERSUADABLE: "#34D399", SURE_THING: "#FBBF24", LOST_CAUSE: "#94A3B8", SLEEPING_DOG: "#F87171"}
PAGE_SIZES = (25, 50, 100)


def enrich(data: pd.DataFrame, multiplier: float, offer_cost: float) -> pd.DataFrame:
    """Add the money columns and each customer's cohort. The input is not modified."""
    df = data.copy()
    value = df["monthly_spend"] * multiplier
    df["expected_retained_val"] = df["pred_cate_cf"] * value
    df["expected_net_val"] = df["expected_retained_val"] - offer_cost
    df["true_net_val"] = df["true_cate"] * value - offer_cost
    cate = df["pred_cate_cf"]
    df["assigned_cohort"] = np.select(
        [
            cate < -0.05,
            (cate >= 0.08) & (df["expected_net_val"] > 0),
            (df["baseline_y_prob"] >= 0.70) & (cate < 0.05),
        ],
        [SLEEPING_DOG, PERSUADABLE, SURE_THING],
        default=LOST_CAUSE,
    )
    return df


def _causal_order(df: pd.DataFrame) -> pd.DataFrame:
    return df.sort_values(by="expected_net_val", ascending=False)


def _churn_order(df: pd.DataFrame) -> pd.DataFrame:
    return df.sort_values(by="baseline_y_prob", ascending=True)  # least likely to stay first


def plan_campaign(df: pd.DataFrame, budget_cap: float, offer_cost: float) -> dict:
    """Who to contact within the budget, compared with simply contacting the highest churn risks."""
    max_targets = int(budget_cap // offer_cost)
    candidates = _causal_order(df[(df["assigned_cohort"] == PERSUADABLE) & (df["expected_net_val"] > 0)])
    targeted = candidates.head(max_targets)
    naive = _churn_order(df).head(max_targets)
    return {
        "targeted": len(targeted),
        "spend": len(targeted) * offer_cost,
        "estimated": float(targeted["expected_net_val"].sum()),
        "estimated_naive": float(naive["expected_net_val"].sum()),
        "truth": float(targeted["true_net_val"].sum()),
        "truth_naive": float(naive["true_net_val"].sum()),
        "sleeping_dogs": int((df["assigned_cohort"] == SLEEPING_DOG).sum()),
    }


def gain_curve(df: pd.DataFrame, value_column: str) -> pd.DataFrame:
    """Cumulative net value as 5%, 10% ... 100% of customers are contacted."""
    shares = np.linspace(0.05, 1.0, 20)
    counts = np.array([max(1, int(len(df) * share)) for share in shares])
    causal = _causal_order(df)[value_column].to_numpy().cumsum()
    churn = _churn_order(df)[value_column].to_numpy().cumsum()
    return pd.DataFrame(
        {
            "Targeted_Pct": np.rint(shares * 100).astype(int),
            "Causal_Uplift_ROI": causal[counts - 1].round(2),
            "Naive_Churn_ROI": churn[counts - 1].round(2),
        }
    )


def cohort_summary(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.groupby("assigned_cohort", as_index=False)
        .agg(
            Customers=("pred_cate_cf", "count"),
            Mean_CATE=("pred_cate_cf", "mean"),
            Mean_Net_ROI=("expected_net_val", "mean"),
        )
        .sort_values(by="Mean_Net_ROI", ascending=False)
    )


def model_truth_correlation(df: pd.DataFrame) -> float | None:
    if len(df) < 3 or df["pred_cate_cf"].std() == 0 or df["true_cate"].std() == 0:
        return None
    return float(np.corrcoef(df["pred_cate_cf"], df["true_cate"])[0, 1])


def page_count(rows: int, size: int) -> int:
    return max(1, math.ceil(rows / size))


def page_of(df: pd.DataFrame, page: int, size: int) -> pd.DataFrame:
    page = min(max(1, page), page_count(len(df), size))
    return df.iloc[(page - 1) * size: page * size]


def classify_cohort_and_action(pred_cate: float, expected_net_value: float) -> tuple[str, str]:
    """Single-event routing, shared by the scoring API and the dashboard's offline scorer."""
    if pred_cate < -0.05:
        return "Sleeping Dog", "SUPPRESS_OUTREACH"
    if pred_cate >= 0.08 and expected_net_value > 0:
        return "Persuadable", "TRIGGER_RETENTION_OFFER"
    if pred_cate >= 0.08 and expected_net_value <= 0:
        return "Persuadable", "HOLD_LOW_NET_ROI"
    if pred_cate < 0.02 and abs(pred_cate) <= 0.05:
        return "Sure Thing / Low Lift", "SKIP_NO_OFFER"
    return "Lost Cause / Marginal", "SKIP_NO_OFFER"
