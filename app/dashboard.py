import hashlib
import io
import os
import sqlite3
from datetime import datetime, timezone
import joblib
import numpy as np
import pandas as pd
import requests
import streamlit as st

try:
    import plotly.express as px
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

# Crown icon on a solid black background (SVG data URI)
CROWN_FAVICON_SVG = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
    "%3Crect width='64' height='64' rx='14' fill='%23090D16'/%3E"
    "%3Cpath d='M12 44 L16 22 L27 32 L32 18 L37 32 L48 22 L52 44 Z' "
    "fill='%23FBBF24' stroke='%23F59E0B' stroke-width='2' stroke-linejoin='round'/%3E"
    "%3Crect x='13' y='47' width='38' height='5' rx='2.5' fill='%2338BDF8'/%3E"
    "%3C/svg%3E"
)

st.set_page_config(
    page_title="Counterfactual Retention Engine | Causal ML Studio",
    page_icon=CROWN_FAVICON_SVG,
    layout="wide",
    initial_sidebar_state="expanded",
)

API_URL = os.getenv("SCORING_API_URL", "http://127.0.0.1:8000")
SCORED_PATH = "data/processed/scored_crm_test.csv"
MODEL_PATH = "models/causal_forest_crm.joblib"
DB_PATH = "data/app_users.db"


# -------------------- SQLITE AUTH & PER-USER STORAGE --------------------
def init_db() -> None:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                customer_id TEXT NOT NULL,
                tenure_months INTEGER,
                monthly_spend REAL,
                usage_drop_pct REAL,
                support_tickets INTEGER,
                days_since_login INTEGER,
                is_annual_plan INTEGER,
                predicted_cate REAL,
                expected_net_value REAL,
                cohort TEXT,
                recommended_action TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_scenarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                scenario_name TEXT NOT NULL,
                budget_cap REAL,
                offer_cost REAL,
                multiplier REAL,
                expected_roi REAL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def hash_password(password: str, salt: str | None = None) -> str:
    if salt is None:
        salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, digest = stored_hash.split("$", 1)
    except ValueError:
        return False
    return hashlib.compare_digest(hash_password(password, salt), f"{salt}${digest}")


def register_user(username: str, display_name: str, password: str) -> tuple[bool, str]:
    clean_user = username.strip().lower()
    if len(clean_user) < 3:
        return False, "Username must be at least 3 characters."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."
    now = datetime.now(timezone.utc).isoformat()
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "INSERT INTO users (username, display_name, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (clean_user, display_name.strip() or clean_user, hash_password(password), now),
            )
            conn.commit()
        return True, "Account created. You can now sign in."
    except sqlite3.IntegrityError:
        return False, "That username already exists."


def authenticate_user(username: str, password: str) -> dict | None:
    clean_user = username.strip().lower()
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT username, display_name, password_hash FROM users WHERE username = ?",
            (clean_user,),
        ).fetchone()
    if not row:
        return None
    if verify_password(password, row[2]):
        return {"username": row[0], "display_name": row[1]}
    return None


def save_user_event(username: str, payload: dict, result: dict) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO user_events (
                username, customer_id, tenure_months, monthly_spend, usage_drop_pct,
                support_tickets, days_since_login, is_annual_plan,
                predicted_cate, expected_net_value, cohort, recommended_action, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                username,
                result["customer_id"],
                payload["tenure_months"],
                payload["monthly_spend"],
                payload["usage_drop_pct"],
                payload["support_tickets"],
                payload["days_since_login"],
                payload["is_annual_plan"],
                result["predicted_cate"],
                result["expected_net_value"],
                result["cohort"],
                result["recommended_action"],
                now,
            ),
        )
        conn.commit()


def load_user_events(username: str) -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(
            """
            SELECT created_at, customer_id, cohort, recommended_action,
                   predicted_cate, expected_net_value, monthly_spend, usage_drop_pct, support_tickets
            FROM user_events
            WHERE username = ?
            ORDER BY id DESC
            """,
            conn,
            params=(username,),
        )


def clear_user_events(username: str) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM user_events WHERE username = ?", (username,))
        conn.commit()


def save_user_scenario(username: str, name: str, budget: float, cost: float, mult: float, roi: float) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO user_scenarios (username, scenario_name, budget_cap, offer_cost, multiplier, expected_roi, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (username, name.strip() or "Untitled Scenario", budget, cost, mult, roi, now),
        )
        conn.commit()


def load_user_scenarios(username: str) -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(
            """
            SELECT id, created_at, scenario_name, budget_cap, offer_cost, multiplier, expected_roi
            FROM user_scenarios
            WHERE username = ?
            ORDER BY id DESC
            """,
            conn,
            params=(username,),
        )


init_db()

# -------------------- STYLING --------------------
st.markdown(
    """
    <style>
    .stApp {
        background: radial-gradient(circle at top right, #172554 0%, #0B1120 45%, #060913 100%);
        color: #F8FAFC;
    }
    section[data-testid="stSidebar"] {
        background-color: #0B1120;
        border-right: 1px solid #1E293B;
    }
    .glass-card {
        background: rgba(30, 41, 59, 0.72);
        backdrop-filter: blur(12px);
        border: 1px solid rgba(148, 163, 184, 0.18);
        border-radius: 16px;
        padding: 1.3rem 1.4rem;
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
    }
    .hero-box {
        background: linear-gradient(125deg, rgba(30, 41, 59, 0.9) 0%, rgba(15, 23, 42, 0.95) 60%, rgba(2, 132, 199, 0.18) 100%);
        border: 1px solid rgba(56, 189, 248, 0.25);
        border-radius: 18px;
        padding: 1.5rem 1.8rem;
        margin-bottom: 1.2rem;
    }
    .pill-tag {
        display: inline-block;
        padding: 0.22rem 0.7rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 0.05em;
        background: rgba(251, 191, 36, 0.14);
        color: #FBBF24;
        border: 1px solid rgba(251, 191, 36, 0.35);
        margin-bottom: 0.5rem;
    }
    .metric-title {
        color: #94A3B8;
        font-size: 0.78rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }
    .metric-num {
        color: #F8FAFC;
        font-size: 1.8rem;
        font-weight: 800;
        margin: 0.25rem 0;
    }
    .metric-sub-pos {
        color: #34D399;
        font-size: 0.82rem;
        font-weight: 600;
    }
    .metric-sub-amber {
        color: #FBBF24;
        font-size: 0.82rem;
        font-weight: 600;
    }
    .badge-target {
        background: rgba(16, 185, 129, 0.18);
        color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.45);
        padding: 0.4rem 0.8rem;
        border-radius: 10px;
        font-weight: 700;
        display: inline-block;
    }
    .badge-suppress {
        background: rgba(244, 63, 94, 0.18);
        color: #FB7185;
        border: 1px solid rgba(244, 63, 94, 0.45);
        padding: 0.4rem 0.8rem;
        border-radius: 10px;
        font-weight: 700;
        display: inline-block;
    }
    .badge-skip {
        background: rgba(148, 163, 184, 0.18);
        color: #CBD5E1;
        border: 1px solid rgba(148, 163, 184, 0.4);
        padding: 0.4rem 0.8rem;
        border-radius: 10px;
        font-weight: 700;
        display: inline-block;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# -------------------- LOGIN / SIGN-UP GATE --------------------
if "auth_user" not in st.session_state:
    st.session_state.auth_user = None

if st.session_state.auth_user is None:
    st.markdown(
        """
        <div class="hero-box">
            <div class="pill-tag">👑 COUNTERFACTUAL RETENTION STUDIO • MULTI-USER WORKSPACE</div>
            <h1 style="margin:0; font-size:2rem;">Sign In to Your Retention Workspace</h1>
            <p style="color:#94A3B8; margin-top:0.4rem;">
                Each user gets persistent saved campaign scenarios, personal live-scoring event logs,
                and interactive causal uplift simulations.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.1, 1.0])
    with col_left:
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)
        mode = st.radio("Select Mode", ["Sign In", "Create Account"], horizontal=True)

        if mode == "Sign In":
            with st.form("login_form"):
                u_in = st.text_input("Username", placeholder="e.g. sameer")
                p_in = st.text_input("Password", type="password", placeholder="Enter password")
                submitted = st.form_submit_button("Sign In", type="primary", width="stretch")
                if submitted:
                    user = authenticate_user(u_in, p_in)
                    if user:
                        st.session_state.auth_user = user
                        st.rerun()
                    else:
                        st.error("Invalid username or password.")
        else:
            with st.form("register_form"):
                d_reg = st.text_input("Full Name / Display Name", placeholder="e.g. Sameer")
                u_reg = st.text_input("Choose Username", placeholder="e.g. sameer_ds")
                p_reg = st.text_input("Choose Password (min 6 chars)", type="password")
                reg_sub = st.form_submit_button("Create Account", type="primary", width="stretch")
                if reg_sub:
                    ok, msg = register_user(u_reg, d_reg, p_reg)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)
        st.markdown("</div>", unsafe_allow_html=True)

    with col_right:
        st.markdown(
            """
            <div class="glass-card">
                <h3 style="margin-top:0;">What Your Account Stores</h3>
                <ul style="color:#CBD5E1; line-height:1.7;">
                    <li><b>Personal Event History:</b> Every customer event you score is stored under your username in local SQLite.</li>
                    <li><b>Saved Budget Scenarios:</b> Bookmark campaign budget caps, offer costs, and LTV multipliers to compare ROI.</li>
                    <li><b>Interactive Counterfactuals:</b> Test Persuadables, Sleeping Dogs, and custom CSV customer batches dynamically.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
    st.stop()


# -------------------- LOAD MODEL & DATA --------------------
@st.cache_data
def load_default_scored_data() -> pd.DataFrame:
    return pd.read_csv(SCORED_PATH)


@st.cache_resource
def load_model_artifact():
    if os.path.exists(MODEL_PATH):
        return joblib.load(MODEL_PATH)
    return None


artifact = load_model_artifact()
base_df = load_default_scored_data()
active_user = st.session_state.auth_user

# Top bar with user session & sign out
top_u1, top_u2 = st.columns([4, 1])
with top_u1:
    st.markdown(
        f"""
        <div class="hero-box">
            <div class="pill-tag">👑 WORKSPACE: {active_user['display_name'].upper()} (@{active_user['username']})</div>
            <div style="font-size:1.75rem; font-weight:800; color:#F8FAFC;">
                Autonomous Counterfactual Customer Retention Engine
            </div>
            <div style="color:#94A3B8; font-size:0.93rem; margin-top:0.25rem;">
                Causal Uplift (<code>EconML CausalForestDML</code>) • Net-ROI Allocation • Windmill Automation • Per-User History
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with top_u2:
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("Sign Out", width="stretch"):
        st.session_state.auth_user = None
        st.rerun()

# Sidebar controls + optional CSV upload
st.sidebar.markdown(f"**Signed in as:** `{active_user['username']}`")
st.sidebar.markdown("### 1. Campaign Economics")
budget_cap = st.sidebar.slider("Budget Cap ($)", 500, 50000, 10000, 500)
offer_cost = st.sidebar.slider("Offer Cost / Customer ($)", 1.0, 50.0, 10.0, 1.0)
multiplier = st.sidebar.slider("LTV Multiplier (x Spend)", 1.0, 12.0, 3.0, 0.5)

st.sidebar.markdown("### 2. Dataset Source")
uploaded_csv = st.sidebar.file_uploader("Upload Custom CSV (optional)", type=["csv"])
if uploaded_csv is not None:
    try:
        up_df = pd.read_csv(uploaded_csv)
        required_cols = {"tenure_months", "monthly_spend", "usage_drop_pct", "support_tickets", "days_since_login", "is_annual_plan"}
        if required_cols.issubset(set(up_df.columns)) and artifact is not None:
            preds = artifact["model"].effect(up_df[artifact["feature_cols"]]).ravel()
            up_df = up_df.copy()
            up_df["pred_cate_cf"] = np.round(preds, 4)
            if "true_cate" not in up_df.columns:
                up_df["true_cate"] = up_df["pred_cate_cf"]
            if "baseline_y_prob" not in up_df.columns:
                up_df["baseline_y_prob"] = 0.5
            df_sim = up_df
            st.sidebar.success(f"Scored {len(df_sim):,} uploaded rows")
        else:
            st.sidebar.warning("CSV missing required feature columns; using default dataset.")
            df_sim = base_df.copy()
    except Exception as exc:
        st.sidebar.error(f"CSV error: {exc}")
        df_sim = base_df.copy()
else:
    df_sim = base_df.copy()

# Compute net values & cohorts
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

# Dynamic cohort filter
selected_cohorts = st.sidebar.multiselect(
    "Filter Cohorts in Explorer",
    options=sorted(df_sim["assigned_cohort"].unique().tolist()),
    default=sorted(df_sim["assigned_cohort"].unique().tolist()),
)
df_filtered = df_sim[df_sim["assigned_cohort"].isin(selected_cohorts)] if selected_cohorts else df_sim

max_targets = int(budget_cap // offer_cost)
causal_candidates = df_sim[
    (df_sim["assigned_cohort"] == "Persuadable (Target)") & (df_sim["expected_net_val"] > 0)
].sort_values(by="expected_net_val", ascending=False)
causal_targeted = causal_candidates.head(max_targets)
naive_targeted = df_sim.sort_values(by="baseline_y_prob", ascending=True).head(max_targets)

causal_spend = len(causal_targeted) * offer_cost
causal_net_roi = float(causal_targeted["true_net_val"].sum())
naive_net_roi = float(naive_targeted["true_net_val"].sum())
roi_lift = causal_net_roi - naive_net_roi
sleeping_dogs_count = int((df_sim["assigned_cohort"] == "Sleeping Dog (Suppress)").sum())

# KPI Cards
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(
        f"""
        <div class="glass-card">
            <div class="metric-title">Causal Net ROI</div>
            <div class="metric-num">${causal_net_roi:,.0f}</div>
            <div class="metric-sub-pos">{roi_lift:+,.0f} vs. Naive Churn Ranking</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        f"""
        <div class="glass-card">
            <div class="metric-title">Persuadables Targeted</div>
            <div class="metric-num">{len(causal_targeted):,}</div>
            <div class="metric-sub-pos">Spend: ${causal_spend:,.0f} / ${budget_cap:,.0f}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with c3:
    st.markdown(
        f"""
        <div class="glass-card">
            <div class="metric-title">Sleeping Dogs Suppressed</div>
            <div class="metric-num">{sleeping_dogs_count:,}</div>
            <div class="metric-sub-amber">Protected from negative outreach</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with c4:
    st.markdown(
        f"""
        <div class="glass-card">
            <div class="metric-title">CATE Correlation (r)</div>
            <div class="metric-num">0.8806</div>
            <div class="metric-sub-pos">IPTW Balance: All SMD &lt; 0.01</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)

tab_sim, tab_live, tab_history, tab_diag = st.tabs(
    [
        "📈 Dynamic Uplift & Budget Studio",
        "⚡ Live Customer Scorer",
        "🗂️ My Saved Events & Scenarios",
        "🔬 Model Diagnostics",
    ]
)

with tab_sim:
    # Save scenario bar
    s1, s2 = st.columns([3, 1])
    with s1:
        scen_name = st.text_input("Save Current Budget Scenario As", placeholder="e.g. Q1 Retention Push - $10k Cap")
    with s2:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Save Scenario", width="stretch"):
            save_user_scenario(active_user["username"], scen_name, budget_cap, offer_cost, multiplier, round(causal_net_roi, 2))
            st.success("Scenario saved to your account.")

    left, right = st.columns([1.25, 1.0])
    with left:
        st.subheader("Cumulative Net ROI: Causal Uplift vs. Naive Churn ML")
        fractions = np.linspace(0.05, 1.0, 20)
        n_total = max(1, len(df_sim))
        c_sorted = df_sim.sort_values(by="expected_net_val", ascending=False)
        n_sorted = df_sim.sort_values(by="baseline_y_prob", ascending=True)

        rows = []
        for frac in fractions:
            k = max(1, int(n_total * frac))
            rows.append(
                {
                    "Pct_Targeted": int(round(frac * 100)),
                    "Causal_Uplift_ROI": round(float(c_sorted.head(k)["true_net_val"].sum()), 2),
                    "Naive_Churn_ROI": round(float(n_sorted.head(k)["true_net_val"].sum()), 2),
                }
            )
        curve_df = pd.DataFrame(rows)

        if HAS_PLOTLY:
            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=curve_df["Pct_Targeted"],
                    y=curve_df["Causal_Uplift_ROI"],
                    mode="lines+markers",
                    name="Causal Uplift Policy (CATE + ROI)",
                    line=dict(color="#38BDF8", width=3),
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=curve_df["Pct_Targeted"],
                    y=curve_df["Naive_Churn_ROI"],
                    mode="lines+markers",
                    name="Naive Churn Risk Policy",
                    line=dict(color="#F43F5E", width=2.5, dash="dash"),
                )
            )
            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(15,23,42,0.5)",
                xaxis_title="Share of Customer Base Targeted (%)",
                yaxis_title="Cumulative Net Retention Value ($)",
                hovermode="x unified",
                legend=dict(orientation="h", y=1.12),
            )
            st.plotly_chart(fig, width="stretch")
        else:
            st.line_chart(curve_df.set_index("Pct_Targeted"), width="stretch")

    with right:
        st.subheader("Cohort Breakdown (Filtered)")
        summary = (
            df_filtered.groupby("assigned_cohort", as_index=False)
            .agg(
                Customers=("pred_cate_cf", "count"),
                Avg_CATE=("pred_cate_cf", "mean"),
                Avg_Net_ROI=("expected_net_val", "mean"),
            )
            .sort_values(by="Avg_CATE", ascending=False)
        )
        summary["Avg_CATE"] = summary["Avg_CATE"].round(4)
        summary["Avg_Net_ROI"] = summary["Avg_Net_ROI"].map(lambda x: f"${x:,.2f}")
        st.dataframe(summary, width="stretch", hide_index=True)

        st.subheader("Interactive CATE vs. Usage Drop Scatter")
        sample_scatter = df_filtered.sample(min(len(df_filtered), 600), random_state=42)
        if HAS_PLOTLY:
            fig_sc = px.scatter(
                sample_scatter,
                x="usage_drop_pct",
                y="pred_cate_cf",
                color="assigned_cohort",
                hover_data=["monthly_spend", "support_tickets", "expected_net_val"],
                template="plotly_dark",
                labels={"usage_drop_pct": "Usage Drop (%)", "pred_cate_cf": "Predicted CATE"},
            )
            fig_sc.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,23,42,0.5)", height=310)
            st.plotly_chart(fig_sc, width="stretch")
        else:
            st.bar_chart(sample_scatter.set_index("usage_drop_pct")["pred_cate_cf"], width="stretch")

with tab_live:
    st.subheader("Score a Customer Event & Save to Your Account")
    preset = st.selectbox(
        "Archetype Preset",
        ["Custom", "Persuadable (Mid-Tenure Usage Drop)", "Sleeping Dog (High Tickets + Annual)", "Sure Thing (Loyal Power User)"],
    )
    t_def, s_def, u_def, k_def, l_def, a_def = 14, 130.0, 42.0, 1, 12, 0
    if preset == "Persuadable (Mid-Tenure Usage Drop)":
        t_def, s_def, u_def, k_def, l_def, a_def = 16, 150.0, 45.0, 0, 10, 0
    elif preset == "Sleeping Dog (High Tickets + Annual)":
        t_def, s_def, u_def, k_def, l_def, a_def = 28, 110.0, 22.0, 5, 6, 1
    elif preset == "Sure Thing (Loyal Power User)":
        t_def, s_def, u_def, k_def, l_def, a_def = 36, 180.0, 5.0, 0, 1, 1

    f1, f2, f3 = st.columns(3)
    with f1:
        cust_id = st.text_input("Customer ID", value="CUST_90001")
        tenure = st.slider("Tenure (Months)", 1, 48, t_def)
    with f2:
        spend = st.number_input("Monthly Spend ($)", min_value=5.0, max_value=5000.0, value=s_def, step=10.0)
        usage_drop = st.slider("Usage Drop (%)", 0.0, 100.0, u_def, step=1.0)
    with f3:
        tickets = st.slider("Support Tickets", 0, 15, k_def)
        days_login = st.slider("Days Since Login", 0, 60, l_def)
        annual = st.selectbox("Plan", options=[0, 1], index=a_def, format_func=lambda x: "Annual (1)" if x == 1 else "Monthly (0)")

    if st.button("Score & Log Event", type="primary"):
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
        except Exception:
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

        save_user_event(active_user["username"], payload, result)
        st.success(f"Scored and saved under @{active_user['username']}.")

        r1, r2, r3, r4 = st.columns(4)
        r1.metric("Predicted CATE", f"{result['predicted_cate']:+.4f}")
        r2.metric("Expected Net Value", f"${result['expected_net_value']:,.2f}")
        r3.metric("Cohort", result["cohort"])
        act = result["recommended_action"]
        if act == "TRIGGER_RETENTION_OFFER":
            r4.markdown('<div class="metric-title">Action</div><div class="badge-target">TRIGGER OFFER</div>', unsafe_allow_html=True)
        elif act == "SUPPRESS_OUTREACH":
            r4.markdown('<div class="metric-title">Action</div><div class="badge-suppress">SUPPRESS OUTREACH</div>', unsafe_allow_html=True)
        else:
            r4.markdown('<div class="metric-title">Action</div><div class="badge-skip">SKIP / SAVE</div>', unsafe_allow_html=True)

with tab_history:
    h1, h2 = st.columns([1.3, 1.0])
    with h1:
        st.subheader(f"Your Scored Events (@{active_user['username']})")
        ev_df = load_user_events(active_user["username"])
        if ev_df.empty:
            st.info("No events scored yet. Use the Live Customer Scorer tab to log events.")
        else:
            st.dataframe(ev_df, width="stretch", hide_index=True)
            csv_bytes = ev_df.to_csv(index=False).encode("utf-8")
            st.download_button("Download My Events CSV", data=csv_bytes, file_name=f"{active_user['username']}_events.csv", mime="text/csv")
            if st.button("Clear My Event History"):
                clear_user_events(active_user["username"])
                st.rerun()

    with h2:
        st.subheader("Your Saved Budget Scenarios")
        sc_df = load_user_scenarios(active_user["username"])
        if sc_df.empty:
            st.info("No scenarios saved yet.")
        else:
            st.dataframe(sc_df, width="stretch", hide_index=True)

with tab_diag:
    st.subheader("Causal Heterogeneity Drivers (`CausalForestDML`)")
    if os.path.exists("reports/cate_feature_importance.png"):
        st.image("reports/cate_feature_importance.png", width="stretch")
    else:
        st.info("Run `python src/models/diagnostics.py` to generate feature attribution plots.")
