import numpy as np
import pandas as pd

from app import analytics


def _data():
    return pd.DataFrame(
        {
            "pred_cate_cf": [-0.10, 0.20, 0.09, 0.01, 0.01],
            "true_cate": [-0.10, 0.25, 0.05, 0.00, 0.02],
            "monthly_spend": [100.0, 200.0, 20.0, 100.0, 100.0],
            "baseline_y_prob": [0.40, 0.30, 0.50, 0.90, 0.20],
        }
    )


def test_cohorts_and_money_columns():
    df = analytics.enrich(_data(), multiplier=3.0, offer_cost=10.0)
    assert list(df["assigned_cohort"]) == [
        analytics.SLEEPING_DOG,
        analytics.PERSUADABLE,
        analytics.LOST_CAUSE,  # high enough CATE, but the offer costs more than it keeps
        analytics.SURE_THING,
        analytics.LOST_CAUSE,
    ]
    assert df.loc[1, "expected_net_val"] == 0.20 * 200 * 3 - 10


def test_budget_limits_who_is_targeted():
    df = analytics.enrich(_data(), 3.0, 10.0)
    assert analytics.plan_campaign(df, budget_cap=5, offer_cost=10.0)["targeted"] == 0
    plan = analytics.plan_campaign(df, budget_cap=1000, offer_cost=10.0)
    assert plan["targeted"] == 1 and plan["spend"] == 10.0 and plan["sleeping_dogs"] == 1
    assert plan["estimated"] == df.loc[1, "expected_net_val"]
    assert plan["truth"] == df.loc[1, "true_net_val"]


def test_gain_curve_ends_at_the_total_for_both_rankings():
    df = analytics.enrich(_data(), 3.0, 10.0)
    curve = analytics.gain_curve(df, "true_net_val")
    assert len(curve) == 20 and curve["Targeted_Pct"].iloc[-1] == 100
    total = round(df["true_net_val"].sum(), 2)
    assert curve["Causal_Uplift_ROI"].iloc[-1] == total == curve["Naive_Churn_ROI"].iloc[-1]


def test_correlation_is_only_reported_when_it_means_something():
    assert analytics.model_truth_correlation(_data()) > 0.9
    flat = _data().assign(true_cate=0.1)
    assert analytics.model_truth_correlation(flat) is None


def test_pages_cover_every_row_once():
    df = pd.DataFrame({"n": np.arange(61)})
    assert analytics.page_count(61, 25) == 3 and analytics.page_count(0, 25) == 1
    seen = pd.concat(analytics.page_of(df, page, 25) for page in (1, 2, 3))
    assert list(seen["n"]) == list(range(61))
    assert list(analytics.page_of(df, 99, 25)["n"]) == list(range(50, 61))
