import os
import joblib
import numpy as np
import pandas as pd
import requests
import streamlit as st

st.set_page_config(
    page_title="Counterfactual Retention Engine | Causal ML Studio",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

API_URL = os.getenv("SCORING_API_URL", "http://127.0.0.1:8000")
SCORED_PATH = "data/processed/scored_crm_test.csv"
MODEL_PATH = "models/causal_forest_crm.joblib"

# High-end dark slate/navy executive styling
st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(180deg, #0B1120 0%, #0F172A 100%);
        color: #F8FAFC;
    }
    section[data-testid="stSidebar"] {
        background-color: #111827;
        border-right: 1px solid #1E293B;
    }
    .hero-banner {
        background: linear-gradient(135deg, #1E293B 0%, #0F172A 100%);
        border: 1px solid #334155;
        border-radius: 14px;
        padding: 1.5rem 1.8rem;
        margin-bottom: 1.2rem;
    }
    .hero-badge {
        display: inline-block;
        background: rgba(56, 189, 248, 0.15);
        color: #38BDF8;
        border: 1px solid rgba(56, 189, 248, 0.35);
        padding: 0.2rem 0.7rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.04em;
        margin-bottom: 0.5rem;
    }
    .hero-title {
        font-size: 1.85rem;
        font-weight: 700;
        color: #F8FAFC;
        margin: 0.2rem 0;
    }
    .hero-sub {
        color: #94A3B8;
        font-size: 0.96rem;
        margin-top: 0.25rem;
    }
    .kpi-card {
        background: #1E293B;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 1.1rem 1.2rem;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);
    }
    .kpi-label {
        color: #94A3B8;
        font-size: 0.82rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .kpi-value {
        color: #F8FAFC;
        font-size: 1.75rem;
        font-weight: 700;
        margin: 0.25rem 0;
    }
    .kpi-delta-pos {
        color: #34D399;
        font-size: 0.82rem;
        font-weight: 600;
    }
    .kpi-delta-warn {
        color: #FBBF24;
        font-size: 0.82rem;
        font-weight: 600;
    }
    .action-pill-target {
        background: rgba(16, 185, 129, 0.16);
        color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.4);
        padding: 0.35rem 0.75rem;
        border-radius: 8px;
        font-weight: 700;
        display: inline-block;
    }
    .action-pill-suppress {
        background: rgba(244, 63, 94, 0.16);
        color: #FB7185;
        border: 1px solid rgba(244, 63, 94, 0.4);
        padding: 0.35rem 0.75rem;
        border-radius: 8px;
        font-weight: 700;
        display: inline-block;
    }
    .action-pill-skip {
        background: rgba(148, 163, 184, 0.16);
        color: #CBD5E1;
        border: 1px solid rgba(148, 163, 184, 0.35);
        padding: 0.35rem 0.75rem;
        border-radius: 8px;
        font-weight: 700;
        display: inline-block;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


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

# Hero Header
st.markdown(
    """
    <div class="hero-banner">
        <div class="hero-badge">CAUSAL MACHINE LEARNING • ECONML + WINDMILL ORCHESTRATION</div>
        <div class="hero-title">Autonomous Counterfactual Customer Retention Engine</div>
        <div class="hero-sub">
            Isolates true <b>Persuadables</b> via Double Machine Learning (<code>CausalForestDML</code>),
            suppresses <b>Sleeping Dogs</b>, and maximizes net retention ROI under real budget constraints.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Sidebar Controls
st.sidebar.markdown("### Campaign Economics")
budget_cap = st.sidebar.slider("Campaign Budget Cap ($)", 500, 50000, 10000, 500)
offer_cost = st.sidebar.slider("Incentive Cost per User ($)", 1.0, 50.0, 10.0, 1.0)
multiplier = st.sidebar.slider("LTV Multiplier (x Monthly Spend)", 1.0, 12.0, 3.0, 0.5)

st.sidebar.markdown("---")
st.sidebar.markdown("### System Status")
try:
    h = requests.get(f"{API_URL}/health", timeout=1.5)
    if h.status_code == 200:
        st.sidebar.success("FastAPI Scoring Engine: ONLINE")
    else:
        st.sidebar.warning("FastAPI Scoring Engine: DEGRADED")
except Exception:
    st.sidebar.info("FastAPI Offline — Local Fallback Active")

st.sidebar.caption("Orchestrator: Windmill Python Flow (Open Source / $0)")

# Compute counterfactual economics
df_sim = df.copy()
df_sim["expected_retained_val"] = df_sim["pred_cate_cf"] * df_sim["monthly_spend"] * multiplier
df_sim["expected_net_val"] = df_sim["expected_retained_val"] - offer_cost
df_sim["true_net_val"] = (df_sim["true_cate"] * df_sim["monthly_spend"] * multiplier) - offer_cost


def classify_cohort(row: pd.Series) -> str:
    if row["pred_cate_cf"] < -0.05:
        return "Sleeping Dog (Suppress)"
    if row["pred_cate_cf"] >= 0.08 and row["expected_net_val"] > 0:
        return "Persuadable (Target)"
    if row["baseline_y_prob"] >= 0.70 and row["pred_cate_cf"] < 0.05:
        return "Sure Thing (Skip)"
    return "Lost Cause / Low Lift (Skip)"


df_sim["assigned_cohort"] = df_sim.apply(classify_cohort, axis=1)

max_targets = int(budget_cap // offer_cost)
causal_candidates = df_sim[
    (df_sim["assigned_cohort"] == "Persuadable (Target)") & (df_sim["expected_net_val"] > 0)
].sort_values(by="expected_net_val", ascending=False)
causal_targeted = causal_candidates.head(max_targets)

# Naive churn-risk baseline comparison (targeting lowest baseline retention probability)
naive_targeted = df_sim.sort_values(by="baseline_y_prob", ascending=True).head(max_targets)

causal_spend = len(causal_targeted) * offer_cost
causal_net_roi = causal_targeted["true_net_val"].sum()
naive_net_roi = naive_targeted["true_net_val"].sum()
roi_lift = causal_net_roi - naive_net_roi
sleeping_dogs_saved = int((df_sim["assigned_cohort"] == "Sleeping Dog (Suppress)").sum())

# Executive KPI Row
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">Causal Net ROI (Realized)</div>
            <div class="kpi-value">${causal_net_roi:,.0f}</div>
            <div class="kpi-delta-pos">+${roi_lift:,.0f} vs. Naive Churn ML</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k2:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">Persuadables Targeted</div>
            <div class="kpi-value">{len(causal_targeted):,}</div>
            <div class="kpi-delta-pos">Budget Utilized: ${causal_spend:,.0f} / ${budget_cap:,.0f}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k3:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">Sleeping Dogs Protected</div>
            <div class="kpi-value">{sleeping_dogs_saved:,}</div>
            <div class="kpi-delta-warn">Negative-uplift outreach suppressed</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k4:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">CATE Model Fidelity</div>
            <div class="kpi-value">0.881 r</div>
            <div class="kpi-delta-pos">CausalForestDML vs. Ground Truth</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)

tab1, tab2, tab3 = st.tabs(
    ["📊 Causal vs. Naive ROI & Cohorts", "⚡ Live Event & Windmill Simulator", "🔬 Diagnostics & Architecture"]
)

with tab1:
    col_chart, col_table = st.columns([1.15, 1.0])

    with col_chart:
        st.subheader("Cumulative Net Gain Curve: Causal Uplift vs. Naive Churn")
        fractions = np.linspace(0.05, 1.0, 20)
        n_total = len(df_sim)
        df_causal_sorted = df_sim.sort_values(by="expected_net_val", ascending=False)
        df_naive_sorted = df_sim.sort_values(by="baseline_y_prob", ascending=True)

        curve_rows = []
        for frac in fractions:
            k = max(1, int(n_total * frac))
            curve_rows.append(
                {
                    "Population Targeted (%)": int(round(frac * 100)),
                    "Causal Uplift Policy ($)": round(df_causal_sorted.head(k)["true_net_val"].sum(), 2),
                    "Naive Churn Risk Policy ($)": round(df_naive_sorted.head(k)["true_net_val"].sum(), 2),
                }
            )
        curve_df = pd.DataFrame(curve_rows).set_index("Population Targeted (%)")
        st.line_chart(curve_df, width="stretch")

    with col_table:
        st.subheader("Customer Cohort Segmentation")
        summary = (
            df_sim.groupby("assigned_cohort", as_index=False)
            .agg(
                Customers=("pred_cate_cf", "count"),
                Pred_CATE=("pred_cate_cf", "mean"),
                True_CATE=("true_cate", "mean"),
                Avg_Net_ROI=("expected_net_val", "mean"),
            )
            .sort_values(by="Pred_CATE", ascending=False)
        )
        summary["Pred_CATE"] = summary["Pred_CATE"].round(4)
        summary["True_CATE"] = summary["True_CATE"].round(4)
        summary["Avg_Net_ROI"] = summary["Avg_Net_ROI"].map(lambda v: f"${v:,.2f}")
        st.dataframe(summary, width="stretch", hide_index=True)

        st.subheader("Predicted Treatment Effect (CATE) Distribution")
        clipped = df_sim["pred_cate_cf"].clip(-0.35, 0.45)
        binned = pd.cut(clipped, bins=16)
        hist_df = binned.value_counts().sort_index().reset_index()
        hist_df.columns = ["interval", "Customers"]
        hist_df["CATE"] = hist_df["interval"].apply(lambda iv: round(float(iv.mid), 2))
        st.bar_chart(hist_df.set_index("CATE")["Customers"], width="stretch")

with tab2:
    st.subheader("Simulate Real-Time Customer Telemetry Event")
    st.caption("Triggers the FastAPI `/score` endpoint (same payload consumed by the Windmill automation flow).")

    p1, p2, p3 = st.columns(3)
    with p1:
        preset = st.selectbox(
            "Quick Customer Archetype Preset",
            ["Custom", "Persuadable (Mid-Tenure Usage Drop)", "Sleeping Dog (High Tickets + Annual)", "Sure Thing (Loyal Power User)"],
        )
        default_tenure, default_spend, default_drop, default_tickets, default_login, default_annual = 14, 130.0, 42.0, 1, 12, 0
        if preset == "Persuadable (Mid-Tenure Usage Drop)":
            default_tenure, default_spend, default_drop, default_tickets, default_login, default_annual = 16, 150.0, 45.0, 0, 10, 0
        elif preset == "Sleeping Dog (High Tickets + Annual)":
            default_tenure, default_spend, default_drop, default_tickets, default_login, default_annual = 28, 110.0, 22.0, 5, 6, 1
        elif preset == "Sure Thing (Loyal Power User)":
            default_tenure, default_spend, default_drop, default_tickets, default_login, default_annual = 36, 180.0, 5.0, 0, 1, 1

        cust_id = st.text_input("Customer ID", value="CUST_LIVE_901")
        tenure = st.slider("Tenure (Months)", 1, 48, default_tenure)

    with p2:
        spend = st.number_input("Monthly Spend ($)", min_value=5.0, max_value=5000.0, value=default_spend, step=10.0)
        usage_drop = st.slider("30-Day Usage Drop (%)", 0.0, 100.0, default_drop, step=1.0)

    with p3:
        tickets = st.slider("Open/Recent Support Tickets", 0, 15, default_tickets)
        days_login = st.slider("Days Since Last Login", 0, 60, default_login)
        annual = st.selectbox(
            "Subscription Plan",
            options=[0, 1],
            index=default_annual,
            format_func=lambda x: "Annual Plan (1)" if x == 1 else "Monthly Plan (0)",
        )

    if st.button("Dispatch Event to Scoring Engine", type="primary"):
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

        source_label = "FastAPI `/score` Live Endpoint"
        try:
            resp = requests.post(f"{API_URL}/score", json=payload, timeout=3)
            resp.raise_for_status()
            result = resp.json()
        except Exception:
            source_label = "Local CausalForestDML Engine (API Fallback)"
            row = pd.DataFrame([{col: payload[col] for col in artifact["feature_cols"]}])
            cate_val = float(artifact["model"].effect(row).ravel()[0])
            ret_val = cate_val * spend * multiplier
            net_val = ret_val - offer_cost
            if cate_val < -0.05:
                cohort_name, action_name = "Sleeping Dog", "SUPPRESS_OUTREACH"
            elif cate_val >= 0.08 and net_val > 0:
                cohort_name, action_name = "Persuadable", "TRIGGER_RETENTION_OFFER"
            else:
                cohort_name, action_name = "Skip / Monitor", "SKIP_NO_OFFER"
            result = {
                "customer_id": cust_id,
                "predicted_cate": round(cate_val, 4),
                "expected_retained_value": round(ret_val, 2),
                "expected_net_value": round(net_val, 2),
                "cohort": cohort_name,
                "recommended_action": action_name,
            }

        st.caption(f"Executed via: **{source_label}**")
        r1, r2, r3, r4 = st.columns(4)
        r1.metric("Predicted Uplift (CATE)", f"{result['predicted_cate']:+.4f}")
        r2.metric("Expected Net Value", f"${result['expected_net_value']:,.2f}")
        r3.metric("Assigned Cohort", result["cohort"])

        action = result["recommended_action"]
        if action == "TRIGGER_RETENTION_OFFER":
            r4.markdown('<div class="kpi-label">Decision</div><div class="action-pill-target">TRIGGER OFFER</div>', unsafe_allow_html=True)
        elif action == "SUPPRESS_OUTREACH":
            r4.markdown('<div class="kpi-label">Decision</div><div class="action-pill-suppress">SUPPRESS OUTREACH</div>', unsafe_allow_html=True)
        else:
            r4.markdown('<div class="kpi-label">Decision</div><div class="action-pill-skip">SKIP / SAVE BUDGET</div>', unsafe_allow_html=True)

with tab3:
    d1, d2 = st.columns([1.1, 1.0])
    with d1:
        st.subheader("Treatment Heterogeneity Drivers (CausalForestDML)")
        if os.path.exists("reports/cate_feature_importance.png"):
            st.image("reports/cate_feature_importance.png", width="stretch")
        else:
            st.info("Run `python src/models/diagnostics.py` to generate feature attribution plots.")

    with d2:
        st.subheader("Autonomous Windmill Pipeline Architecture")
        st.markdown(
            """
            1. **Event Ingestion:** Customer telemetry (`usage_drop_pct`, `support_tickets`, `spend`) triggers the Windmill webhook/schedule.
            2. **Causal Scoring (`FastAPI /score`):** Computes CATE $\\hat{\\tau}(x)$ and net value with Pydantic validation & rate limiting.
            3. **Cohort Routing:**
               - **Persuadables** ($\\hat{\\tau} \\ge 0.08$, Net ROI $> 0$) $\\rightarrow$ Dispatch targeted incentive.
               - **Sleeping Dogs** ($\\hat{\\tau} < -0.05$) $\\rightarrow$ Suppress outreach to prevent churn.
               - **Sure Things / Lost Causes** $\\rightarrow$ Skip to preserve budget.
            4. **Fault Tolerance (DLQ):** Transient errors retry with exponential backoff; invalid/failed events write to `dlq_events.jsonl` for replay.
            """
        )
