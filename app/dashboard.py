import os
import joblib
import numpy as np
import pandas as pd
import requests
import streamlit as st

st.set_page_config(
    page_title="Autonomous Counterfactual Customer Retention Engine",
    layout="wide",
)

API_URL = os.getenv("SCORING_API_URL", "http://127.0.0.1:8000")
SCORED_PATH = "data/processed/scored_crm_test.csv"
MODEL_PATH = "models/causal_forest_crm.joblib"

st.title("Autonomous Counterfactual Customer Retention Engine")
st.caption("Causal Uplift Modeling (EconML CausalForestDML) • Net-ROI Budget Allocation • Live Event Scoring")


@st.cache_data
def load_scored_data() -> pd.DataFrame:
    return pd.read_csv(SCORED_PATH)


@st.cache_resource
def load_local_artifact():
    if os.path.exists(MODEL_PATH):
        return joblib.load(MODEL_PATH)
    return None


df = load_scored_data()
artifact = load_local_artifact()

st.sidebar.header("Campaign & Economics Controls")
budget_cap = st.sidebar.slider("Total Retention Budget ($)", min_value=500, max_value=50000, value=10000, step=500)
offer_cost = st.sidebar.slider("Offer Cost per Targeted User ($)", min_value=1.0, max_value=50.0, value=10.0, step=1.0)
multiplier = st.sidebar.slider("Retained Value Multiplier (x Monthly Spend)", min_value=1.0, max_value=12.0, value=3.0, step=0.5)

df_sim = df.copy()
df_sim["expected_retained_val"] = df_sim["pred_cate_cf"] * df_sim["monthly_spend"] * multiplier
df_sim["expected_net_val"] = df_sim["expected_retained_val"] - offer_cost


def label_cohort(row: pd.Series) -> str:
    if row["pred_cate_cf"] < -0.05:
        return "Sleeping Dog (Suppress)"
    if row["pred_cate_cf"] >= 0.08 and row["expected_net_val"] > 0:
        return "Persuadable (Target)"
    if row["baseline_y_prob"] >= 0.70 and row["pred_cate_cf"] < 0.05:
        return "Sure Thing (Skip)"
    return "Lost Cause / Low Lift (Skip)"


df_sim["assigned_cohort"] = df_sim.apply(label_cohort, axis=1)

candidates = df_sim[
    (df_sim["assigned_cohort"] == "Persuadable (Target)") & (df_sim["expected_net_val"] > 0)
].sort_values(by="expected_net_val", ascending=False)

max_targets = int(budget_cap // offer_cost)
targeted = candidates.head(max_targets)

total_spend = len(targeted) * offer_cost
total_net_roi = targeted["expected_net_val"].sum()
sleeping_dogs_count = int((df_sim["assigned_cohort"] == "Sleeping Dog (Suppress)").sum())

c1, c2, c3, c4 = st.columns(4)
c1.metric("Customers Targeted", f"{len(targeted):,}", f"Max affordable: {max_targets:,}")
c2.metric("Budget Used ($)", f"${total_spend:,.2f}", f"Cap: ${budget_cap:,.2f}")
c3.metric("Expected Net ROI ($)", f"${total_net_roi:,.2f}")
c4.metric("Sleeping Dogs Suppressed", f"{sleeping_dogs_count:,}")

st.divider()

left, right = st.columns([1.2, 1.0])

with left:
    st.subheader("Cohort Breakdown (Test Set)")
    summary = (
        df_sim.groupby("assigned_cohort", as_index=False)
        .agg(
            customers=("pred_cate_cf", "count"),
            avg_pred_cate=("pred_cate_cf", "mean"),
            avg_true_cate=("true_cate", "mean"),
            avg_net_value=("expected_net_val", "mean"),
        )
        .sort_values(by="avg_pred_cate", ascending=False)
    )
    summary["avg_pred_cate"] = summary["avg_pred_cate"].round(4)
    summary["avg_true_cate"] = summary["avg_true_cate"].round(4)
    summary["avg_net_value"] = summary["avg_net_value"].round(2)
    st.dataframe(summary, width="stretch", hide_index=True)

with right:
    st.subheader("Predicted CATE Distribution")
    clipped = df_sim["pred_cate_cf"].clip(-0.35, 0.45)
    binned = pd.cut(clipped, bins=16)
    hist_df = (
        binned.value_counts()
        .sort_index()
        .reset_index()
    )
    hist_df.columns = ["interval", "customers"]
    hist_df["cate_midpoint"] = hist_df["interval"].apply(lambda iv: round(float(iv.mid), 2))
    st.bar_chart(hist_df.set_index("cate_midpoint")["customers"], width="stretch")

st.divider()

st.subheader("Live Customer Event Trigger (API / Local Scorer)")
e1, e2, e3 = st.columns(3)
with e1:
    cust_id = st.text_input("Customer ID", value="CUST_90001")
    tenure = st.slider("Tenure (Months)", 1, 48, 12)
with e2:
    spend = st.number_input("Monthly Spend ($)", min_value=5.0, max_value=5000.0, value=120.0, step=10.0)
    usage_drop = st.slider("Usage Drop (%)", 0.0, 100.0, 42.0, step=1.0)
with e3:
    tickets = st.slider("Support Tickets", 0, 15, 1)
    days_login = st.slider("Days Since Login", 0, 60, 14)
    annual = st.selectbox("Plan Type", options=[0, 1], format_func=lambda x: "Annual (1)" if x == 1 else "Monthly (0)")

if st.button("Score Live Customer Event", type="primary"):
    payload = {
        "customer_id": cust_id,
        "tenure_months": int(tenure),
        "monthly_spend": float(spend),
        "usage_drop_pct": float(usage_drop),
        "support_tickets": int(tickets),
        "days_since_login": int(days_login),
        "is_annual_plan": int(annual),
        "offer_cost": float(offer_cost),
        "retention_value_multiplier": float(multiplier),
    }

    try:
        resp = requests.post(f"{API_URL}/score", json=payload, timeout=3)
        resp.raise_for_status()
        result = resp.json()
        st.success("Scored via FastAPI `/score` endpoint")
    except Exception:
        row = pd.DataFrame([{col: payload[col] for col in artifact["feature_cols"]}])
        cate_val = float(artifact["model"].effect(row).ravel()[0])
        ret_val = cate_val * spend * multiplier
        net_val = ret_val - offer_cost
        cohort_name = "Sleeping Dog" if cate_val < -0.05 else ("Persuadable" if cate_val >= 0.08 and net_val > 0 else "Skip / Monitor")
        action_name = "SUPPRESS_OUTREACH" if cate_val < -0.05 else ("TRIGGER_RETENTION_OFFER" if cate_val >= 0.08 and net_val > 0 else "SKIP_NO_OFFER")
        result = {
            "customer_id": cust_id,
            "predicted_cate": round(cate_val, 4),
            "expected_retained_value": round(ret_val, 2),
            "expected_net_value": round(net_val, 2),
            "cohort": cohort_name,
            "recommended_action": action_name,
        }
        st.info("FastAPI not running on port 8000; scored using local model fallback.")

    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Predicted CATE", result["predicted_cate"])
    r2.metric("Expected Net Value ($)", result["expected_net_value"])
    r3.metric("Cohort", result["cohort"])
    r4.metric("Recommended Action", result["recommended_action"])
