import hashlib
import html
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path

_ROOT = str(Path(__file__).resolve().parent.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import joblib
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st


from app import admin, analytics, auth, backup, db_store, ui
from app.config import get_setting
from app.data_prep import (
    MAX_UPLOAD_MB, REQUIRED_FEATURES, UploadError, prepare_dataset_safely, read_upload,
)
from app.logging_utils import log_exception
from app.security import (
    CUSTOMER_ID_RE, ROLES, BackendChanged, PermissionDenied, clean_text, is_allowed_api_url, is_public_ip,
    sanitize_for_export,
)

CROWN_FAVICON_SVG = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
    "%3Crect width='64' height='64' rx='12' fill='%23090C10'/%3E"
    "%3Cpath d='M11 43 L16 21 L27 31 L32 16 L37 31 L48 21 L53 43 Z' "
    "fill='%23E5A93C' stroke='%23C68B24' stroke-width='2' stroke-linejoin='round'/%3E"
    "%3Crect x='12' y='47' width='40' height='5' rx='2' fill='%23E6EDF3'/%3E"
    "%3C/svg%3E"
)

st.set_page_config(
    page_title="Causal Retention Workbench",
    page_icon=CROWN_FAVICON_SVG,
    layout="wide",
    initial_sidebar_state="expanded",
)

API_URL = get_setting("SCORING_API_URL", "http://127.0.0.1:8000")
SCORED_PATH = os.path.join(_ROOT, "data", "processed", "scored_crm_test.csv")
MODEL_PATH = os.path.join(_ROOT, "models", "causal_forest_crm.joblib")


def client_ip() -> str | None:
    """Only a public address is used for rate limiting; a shared proxy address would lock everyone out."""
    try:
        address = st.context.ip_address
    except Exception:  # not available in every hosting setup
        return None
    return address if is_public_ip(address) else None


@contextmanager
def guarded(action: str):
    """Turn failures into a short message; the detail goes to the server log only."""
    try:
        yield
    except PermissionDenied:
        st.error("Your role doesn't allow that.")
    except BackendChanged:
        st.warning("The database connection changed. Please sign out and sign in again.")
    except Exception:
        log_exception("ui.action_failed", action=action)
        st.error(f"Could not {action}. Please try again.")


@st.cache_data(ttl=3600, show_spinner=False)
def run_daily_backup() -> None:
    try:
        backup.backup_if_due()
    except Exception:
        log_exception("backup.scheduled_failed")


ui.inject_theme()

CROWN_SVG = """
<svg width="34" height="34" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg">
  <path d="M11 43 L16 21 L27 31 L32 16 L37 31 L48 21 L53 43 Z"
        fill="#E5A93C" stroke="#C68B24" stroke-width="2" stroke-linejoin="round"/>
  <rect x="12" y="47" width="40" height="5" rx="2" fill="#E6EDF3"/>
</svg>
"""

st.session_state.setdefault("session", None)
st.session_state.setdefault("auth_mode", "login")
st.session_state.setdefault("last_auth_notice", None)
st.session_state.setdefault("locked_until", 0.0)


def sign_out(notice: str | None = None) -> None:
    st.session_state.clear()  # also drops uploaded files and widget values belonging to this user
    st.session_state.last_auth_notice = notice
    st.rerun()


@st.fragment(run_every=1)
def lockout_countdown() -> None:
    remaining = int(st.session_state.get("locked_until", 0) - time.time())
    if remaining > 0:
        st.error(f"Too many failed attempts. Try again in {remaining // 60}m {remaining % 60:02d}s.")
    else:
        st.info("You can try signing in again.")


def render_auth_pages() -> None:
    st.markdown(
        f"""
        <div class="top-bar">
            <div class="brand-cluster">
                <div class="crown-box">{CROWN_SVG}</div>
                <div>
                    <div class="hero-title">Causal Retention Workbench</div>
                    <div class="hero-sub">Counterfactual Uplift &bull; Autonomous Customer Retention Intelligence</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if db_store.backend_status() == "fallback":
        st.warning(
            "The cloud database is unreachable, so the app is using a temporary local one. "
            "Cloud accounts can't sign in until it reconnects, and anything saved now is not synced."
        )

    _, center_col, _ = st.columns([1.0, 1.35, 1.0])
    with center_col:
        if st.session_state.auth_mode == "login":
            st.markdown("## Sign In")
            st.caption("5 wrong attempts lock sign-in for 15 minutes.")

            with st.form("login_form"):
                u_in = st.text_input("Username", placeholder="Enter username", max_chars=64)
                p_in = st.text_input("Password", type="password", placeholder="Enter password", max_chars=128)
                if st.form_submit_button("Sign In", type="primary", width="stretch"):
                    signed_in = False
                    with guarded("sign in"):
                        result = auth.attempt_login(u_in, p_in, client_ip())
                        if result.user is not None:
                            st.session_state.session = auth.new_ui_session(result.user)
                            signed_in = True
                        st.session_state.last_auth_notice = (
                            None if signed_in or result.retry_after else result.message
                        )
                        st.session_state.locked_until = (
                            time.time() + result.retry_after if result.retry_after else 0.0
                        )
                    if signed_in:
                        st.rerun()

            if st.session_state.locked_until:
                lockout_countdown()
            elif st.session_state.last_auth_notice:
                st.warning(st.session_state.last_auth_notice)

            b1, b2 = st.columns(2)
            with b1:
                if st.button("New user? Sign Up", width="stretch"):
                    st.session_state.auth_mode = "signup"
                    st.rerun()
            with b2:
                if st.button("Forgot Password?", width="stretch"):
                    st.session_state.auth_mode = "forgot"
                    st.rerun()

        elif st.session_state.auth_mode == "signup":
            st.markdown("## Sign Up")
            st.caption("Create an account to save your scenarios and scored events.")

            with st.form("signup_form"):
                d_reg = st.text_input("Full Name", placeholder="Your full name", max_chars=60)
                u_reg = st.text_input("Username", placeholder="Choose username", max_chars=32)
                e_reg = st.text_input("Email Address", placeholder="name@example.com", max_chars=254)
                p_reg = st.text_input(
                    "Password (min 8 chars)", type="password", placeholder="Create password", max_chars=128
                )
                if st.form_submit_button("Create Account", type="primary", width="stretch"):
                    with guarded("create the account"):
                        ok, msg = auth.register_user(u_reg, d_reg, e_reg, p_reg, client_ip())
                        (st.success if ok else st.error)(msg)

            if st.button("Back to Sign In", width="stretch"):
                st.session_state.auth_mode = "login"
                st.rerun()

        else:
            st.markdown("## Forgot Password")
            st.caption("Step 1: send a code to your registered email. Step 2: enter the code and a new password.")

            with st.form("send_code_form"):
                f_user = st.text_input("Username", placeholder="Enter username", max_chars=32)
                f_email = st.text_input("Registered Email", placeholder="name@example.com", max_chars=254)
                if st.form_submit_button("Send Reset Code", type="primary", width="stretch"):
                    with guarded("send the code"):
                        ok, msg = auth.request_password_reset(f_user, f_email, client_ip())
                        (st.success if ok else st.error)(msg)

            with st.form("confirm_reset_form"):
                c_user = st.text_input("Username", key="c_u", placeholder="Enter username", max_chars=32)
                c_email = st.text_input("Registered Email", key="c_e", placeholder="name@example.com", max_chars=254)
                c_code = st.text_input("6-Digit Reset Code", placeholder="Enter 6-digit code", max_chars=6)
                c_new_pw = st.text_input(
                    "New Password (min 8 chars)", type="password", placeholder="Enter new password", max_chars=128
                )
                if st.form_submit_button("Confirm New Password", type="primary", width="stretch"):
                    with guarded("reset the password"):
                        ok, msg = auth.complete_password_reset(c_user, c_email, c_code, c_new_pw, client_ip())
                        (st.success if ok else st.error)(msg)
                        if ok:
                            st.session_state.last_auth_notice = None
                            st.session_state.locked_until = 0.0

            if st.button("Back to Sign In", width="stretch"):
                st.session_state.auth_mode = "login"
                st.rerun()


active_user = None
if st.session_state.session is not None:
    try:
        active_user, why = auth.validate_ui_session(st.session_state.session)
    except Exception:
        log_exception("ui.session_check_failed")
        active_user, why = None, "Could not verify your session. Please sign in again."
    if active_user is None:
        sign_out(why)

if active_user is None:
    render_auth_pages()
    st.stop()

run_daily_backup()


@st.cache_data(show_spinner=False)
def load_default_scored_data() -> pd.DataFrame:
    return pd.read_csv(SCORED_PATH)


@st.cache_resource(show_spinner=False)
def load_model_artifact():
    if os.path.exists(MODEL_PATH):
        try:
            return joblib.load(MODEL_PATH)
        except Exception:
            log_exception("model.load_failed")
            st.warning("The causal model could not be loaded; showing the pre-scored dataset.")
            return None
    return None


# Shared between users, so only for the bundled sample. Uploads are cached per session (score_upload).
@st.cache_data(show_spinner="Scoring the sample customers...")
def load_sample_dataset() -> tuple[pd.DataFrame, dict]:
    return prepare_dataset_safely(load_default_scored_data(), load_model_artifact())


@st.cache_data(show_spinner=False)
def sample_csv_bytes() -> bytes:
    return load_default_scored_data()[REQUIRED_FEATURES].head(100).to_csv(index=False).encode("utf-8")


@st.cache_data(show_spinner=False)
def feature_importances() -> pd.DataFrame | None:
    artifact = load_model_artifact()
    if artifact is None:
        return None
    return pd.DataFrame(
        {"Feature": artifact["feature_cols"], "Importance": np.round(artifact["model"].feature_importances_, 4)}
    ).sort_values(by="Importance", ascending=True)


def require_live_session() -> None:
    """Partial reruns skip the top of the script, so each panel checks the session itself."""
    try:
        why = auth.keep_session_alive(st.session_state.get("session"))
    except Exception:
        log_exception("ui.session_check_failed")
        why = "Could not verify your session. Please sign in again."
    if why:
        sign_out(why)


def score_upload(content: bytes, slot) -> tuple[pd.DataFrame, dict]:
    """Score a file once and keep the result in this user's session only."""
    digest = hashlib.sha256(content).hexdigest()
    cached = st.session_state.get("upload_cache")
    if cached and cached[0] == digest:
        return cached[1], cached[2]
    try:
        with slot.container():
            bar = st.progress(0.0, text="Reading your file...")
            ui.skeleton()
            data, report = prepare_dataset_safely(
                read_upload(content),
                load_model_artifact(),
                progress=lambda done: bar.progress(done, text=f"Scoring customers... {done:.0%}"),
            )
    finally:
        slot.empty()
    st.session_state.upload_cache = (digest, data, report)
    return data, report


def use_sample() -> None:
    st.session_state.use_sample = True


def money(value: float, places: int = 0) -> str:
    return f"{'-' if value < 0 else ''}${abs(value):,.{places}f}"


CUSTOMER_COLUMNS = {
    "customer_id": "Customer",
    "assigned_cohort": "Cohort",
    "pred_cate_cf": st.column_config.NumberColumn("Predicted CATE", format="%.4f"),
    "expected_net_val": st.column_config.NumberColumn("Expected net ($)", format="%.2f"),
    "tenure_months": "Tenure (months)",
    "monthly_spend": st.column_config.NumberColumn("Monthly spend ($)", format="%.2f"),
    "usage_drop_pct": "Usage drop (%)",
    "support_tickets": "Tickets",
    "days_since_login": "Days since login",
    "is_annual_plan": "Annual plan",
}


def kpi_cards(df: pd.DataFrame, plan: dict, budget: float, report: dict, source: str) -> list:
    has_truth, has_churn = report["has_true_cate"], report["has_churn_score"]
    roi_notes = ["Model's own estimate, not a measured result"]
    if has_truth:
        label = "Simulated ground truth" if source == "sample" else "Using your true_cate column"
        roi_notes.append(f"{label}: {money(plan['truth'])}")
        if has_churn:
            roi_notes.append(f"{plan['truth'] - plan['truth_naive']:+,.0f} vs. naive churn targeting")
    elif has_churn:
        roi_notes.append(f"{plan['estimated'] - plan['estimated_naive']:+,.0f} vs. naive churn targeting (estimated)")

    if load_model_artifact() is None:
        model_note = "Model not loaded: using stored scores"
    else:
        r = analytics.model_truth_correlation(df) if has_truth else None
        model_note = "Scored by CausalForestDML" if r is None else f"CausalForestDML, r = {r:.4f} vs. ground truth"

    return [
        ("Estimated Net ROI", money(plan["estimated"]), roi_notes, "emerald"),
        ("Persuadables Targeted", f"{plan['targeted']:,}",
         [f"{money(plan['spend'])} spent of {money(budget)} cap"], "cyan"),
        ("Sleeping Dogs Suppressed", f"{plan['sleeping_dogs']:,}", ["Outreach blocked where CATE < -0.05"], "violet"),
        ("Scored Population", f"{len(df):,}", [model_note], "cyan"),
    ]


def gain_chart(df: pd.DataFrame, report: dict, source: str) -> None:
    has_truth, has_churn = report["has_true_cate"], report["has_churn_score"]
    curve = analytics.gain_curve(df, "true_net_val" if has_truth else "expected_net_val")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=curve["Targeted_Pct"], y=curve["Causal_Uplift_ROI"], mode="lines+markers",
                             name="Causal uplift ranking", line=dict(color="#34D399", width=2.5)))
    if has_churn:
        fig.add_trace(go.Scatter(x=curve["Targeted_Pct"], y=curve["Naive_Churn_ROI"], mode="lines+markers",
                                 name="Churn risk ranking", line=dict(color="#94A3B8", width=2, dash="dash")))
    ui.style_figure(fig, 360)
    fig.update_layout(xaxis_title="Share of customers targeted (%)", yaxis_title="Cumulative net ROI ($)",
                      hovermode="x unified", showlegend=True, legend=dict(orientation="h", yanchor="bottom", y=1.02))
    st.plotly_chart(fig, width="stretch")
    if has_truth:
        basis = "the simulated ground truth" if source == "sample" else "the true_cate column in your file"
        text = f"Net value as more customers are contacted, measured against {basis}."
    else:
        text = ("Net value by the model's own estimate, so the causal ranking leads by construction. "
                "It is a plan, not a measured result.")
    if not has_churn:
        text += " Your file has no baseline_y_prob column, so there is no churn-risk comparison."
    ui.caption(text)


def cohort_charts(view: pd.DataFrame, summary: pd.DataFrame) -> None:
    left, right = st.columns([1.15, 1.0])
    with left:
        st.markdown("#### Predicted CATE vs. 30-Day Usage Drop")
        if not view.empty:
            fig = px.scatter(
                view.sample(min(len(view), 500), random_state=42), x="usage_drop_pct", y="pred_cate_cf",
                color="assigned_cohort", color_discrete_map=analytics.COHORT_COLORS,
                hover_data=["monthly_spend", "support_tickets", "expected_net_val"],
            )
            fig.add_hline(y=0.0, line_dash="dot", line_color="#94A3B8")
            ui.style_figure(fig, 360)
            fig.update_layout(xaxis_title="Usage drop (%)", yaxis_title="Predicted CATE",
                              legend=dict(orientation="h", yanchor="bottom", y=1.02, title_text=""))
            st.plotly_chart(fig, width="stretch")
        ui.caption("Individual uplift across usage drop levels; negative values flag Sleeping Dogs.")
    with right:
        st.markdown("#### Treatment Effect Drivers")
        importance = feature_importances()
        if importance is not None:
            fig = px.bar(importance, x="Importance", y="Feature", orientation="h", text="Importance",
                         color_discrete_sequence=["#22D3EE"])
            fig.update_traces(textposition="outside")
            ui.style_figure(fig, 360)
            fig.update_layout(xaxis_title="Heterogeneity importance", yaxis_title="")
            fig.update_xaxes(range=[0, float(importance["Importance"].max()) * 1.2])  # room for the labels
            st.plotly_chart(fig, width="stretch")
        ui.caption("Customer attributes that drive differences in treatment response.")

    table = summary.copy()
    table["Mean_CATE"] = table["Mean_CATE"].round(4)
    table["Mean_Net_ROI"] = table["Mean_Net_ROI"].map(lambda v: money(v, 2))
    st.dataframe(table, width="stretch", hide_index=True, column_config={
        "assigned_cohort": "Cohort", "Mean_CATE": "Mean CATE", "Mean_Net_ROI": "Mean net ROI",
    })


@st.fragment
def customer_table(view: pd.DataFrame, user_id: int) -> None:
    """Paging reruns only this table."""
    require_live_session()
    st.markdown("#### Customers")
    if view.empty:
        st.info("No customers in the selected cohorts.")
        return
    columns = ["customer_id", "assigned_cohort", "pred_cate_cf", "expected_net_val", *REQUIRED_FEATURES]
    ranked = view.sort_values(by="expected_net_val", ascending=False)[columns]

    size_col, page_col, info_col = st.columns([1.0, 1.0, 2.0], vertical_alignment="bottom")
    size = size_col.selectbox("Rows per page", analytics.PAGE_SIZES, key="page_size")
    pages = analytics.page_count(len(ranked), size)
    if st.session_state.get("page_number", 1) > pages:
        st.session_state.page_number = pages
    page = page_col.number_input("Page", min_value=1, max_value=pages, step=1, key="page_number")
    first = (page - 1) * size + 1
    info_col.caption(f"Rows {first:,} to {min(page * size, len(ranked)):,} of {len(ranked):,} (page {page} of {pages})")
    st.dataframe(
        analytics.page_of(ranked, page, size), width="stretch", hide_index=True, column_config=CUSTOMER_COLUMNS
    )
    st.download_button(
        "Download Customers CSV",
        data=lambda: sanitize_for_export(ranked).to_csv(index=False).encode("utf-8"),
        file_name=f"customers_user_{user_id}.csv",
        mime="text/csv",
        on_click="ignore",
    )


@st.fragment
def analytics_panel(user, data: pd.DataFrame, report: dict, source: str) -> None:
    """Moving a slider reruns only this panel, not the whole page."""
    require_live_session()
    c1, c2, c3 = st.columns(3)
    budget = c1.slider("Budget Cap ($)", 500, 50000, 10000, 500, key="budget_cap")
    cost = c2.slider("Offer Cost / User ($)", 1.0, 50.0, 10.0, 1.0, key="offer_cost")
    mult = c3.slider("LTV Multiplier (x Spend)", 1.0, 12.0, 3.0, 0.5, key="multiplier")

    df = analytics.enrich(data, mult, cost)
    plan = analytics.plan_campaign(df, budget, cost)
    ui.kpi_grid(kpi_cards(df, plan, budget, report, source))

    name_col, save_col = st.columns([3.2, 1.0], vertical_alignment="bottom")
    title = name_col.text_input("Scenario Name", placeholder="e.g. $10k Budget / $10 Offer / 3.0x LTV", max_chars=120)
    if save_col.button("Save Scenario", width="stretch", disabled=not user.can_write):
        saved = False
        with guarded("save the scenario"):
            db_store.save_user_scenario(
                user, clean_text(title, 120), budget, cost, mult, round(plan["estimated"], 2)
            )
            saved = True
        if saved:
            st.session_state.scenario_saved = True
            st.rerun()  # full rerun so the saved list updates
    if st.session_state.pop("scenario_saved", False):
        st.success("Scenario saved.")

    selected = st.multiselect(
        "Cohort Filter (cohort charts and customer list)", analytics.COHORTS, default=analytics.COHORTS,
        key="cohort_filter",
    )
    view = df[df["assigned_cohort"].isin(selected)] if selected else df
    summary = analytics.cohort_summary(view)

    left, right = st.columns([1.2, 1.0])
    with left:
        st.markdown("#### Cumulative Net ROI: Causal Uplift vs. Churn Ranking")
        gain_chart(df, report, source)
    with right:
        st.markdown("#### Mean Expected Net Value by Cohort")
        if not summary.empty:
            fig = px.bar(
                summary, x="assigned_cohort", y="Mean_Net_ROI", color="assigned_cohort",
                color_discrete_map=analytics.COHORT_COLORS,
                text=summary["Mean_Net_ROI"].map(lambda v: money(v, 2)),
            )
            fig.update_traces(textposition="outside")
            ui.style_figure(fig, 360)
            fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Avg net ROI ($ / user)")
            names = list(summary["assigned_cohort"])
            fig.update_xaxes(tickvals=names, ticktext=[name.split(" (")[0].split(" / ")[0] for name in names])
            st.plotly_chart(fig, width="stretch")
        ui.caption("Average expected net profit per user after offer cost across cohorts.")

    cohort_charts(view, summary)
    customer_table(view, user.id)


def show_score(res: dict) -> None:
    o1, o2, o3, o4 = st.columns(4)
    o1.metric("Predicted CATE", f"{res['predicted_cate']:+.4f}")
    o2.metric("Expected Net Value", money(res["expected_net_value"], 2))
    o3.metric("Cohort", res["cohort"])
    style, label = {
        "TRIGGER_RETENTION_OFFER": ("pill-pos", "TRIGGER OFFER"),
        "SUPPRESS_OUTREACH": ("pill-neg", "SUPPRESS OUTREACH"),
    }.get(res["recommended_action"], ("pill-neu", "SKIP NO OFFER"))
    o4.markdown(f'<div class="stat-label">Action</div><div class="{style}">{label}</div>', unsafe_allow_html=True)


def score_event(payload: dict) -> dict:
    """Ask the scoring API; if there is none running, score with the local model."""
    try:
        if not is_allowed_api_url(API_URL):
            raise ValueError("scoring API URL not allowed")
        resp = requests.post(
            f"{API_URL}/score", json=payload, timeout=3, allow_redirects=False,
            headers={"X-API-Key": get_setting("SCORING_API_KEY")},
        )
        if resp.status_code != 200:
            raise ValueError("scoring API unavailable")
        return resp.json()
    except (requests.RequestException, ValueError):
        pass
    artifact = load_model_artifact()
    if artifact is not None and hasattr(artifact.get("model"), "effect"):
        row = pd.DataFrame([{c: payload[c] for c in artifact["feature_cols"]}])
        cate = float(artifact["model"].effect(row).ravel()[0])
    else:
        cate = float(np.clip((payload["usage_drop_pct"] / 100.0) * 0.25 - payload["support_tickets"] * 0.03,
                             -0.15, 0.35))
    retained = cate * payload["monthly_spend"] * payload["retention_value_multiplier"]
    net = retained - payload["offer_cost"]
    cohort, action = analytics.classify_cohort_and_action(cate, net)
    return {
        "customer_id": payload["customer_id"],
        "predicted_cate": round(cate, 4),
        "expected_retained_value": round(retained, 2),
        "expected_net_value": round(net, 2),
        "cohort": cohort,
        "recommended_action": action,
    }


@st.fragment
def scorer_panel(user) -> None:
    require_live_session()
    st.markdown("#### Score Single Customer Event")
    st.caption("Uses the offer cost and LTV multiplier from the Analytics & ROI tab (defaults: $10 and 3x).")
    preset = st.selectbox("Preset Profile", ["Custom", "Persuadable", "Sleeping Dog", "Sure Thing"])
    t_v, s_v, u_v, k_v, l_v, a_v = {
        "Persuadable": (16, 150.0, 45.0, 0, 10, 0),
        "Sleeping Dog": (28, 110.0, 22.0, 5, 6, 1),
        "Sure Thing": (36, 180.0, 5.0, 0, 1, 1),
    }.get(preset, (14, 130.0, 42.0, 1, 12, 0))

    f1, f2, f3 = st.columns(3)
    with f1:
        cid = st.text_input("Customer ID", value="CUST_90001", max_chars=64).strip()
        tenure = st.slider("Tenure (Months)", 1, 48, t_v)
    with f2:
        spend = st.number_input("Monthly Spend ($)", min_value=5.0, max_value=5000.0, value=s_v, step=10.0)
        usage_drop = st.slider("Usage Drop (%)", 0.0, 100.0, u_v, step=1.0)
    with f3:
        tickets = st.slider("Support Tickets", 0, 15, k_v)
        since_login = st.slider("Days Since Login", 0, 60, l_v)
        plan = st.selectbox("Plan", options=[0, 1], index=a_v, format_func=lambda x: "Annual" if x == 1 else "Monthly")

    clicked = st.button("Score & Save Event", type="primary", disabled=not user.can_write)
    if clicked and not CUSTOMER_ID_RE.fullmatch(cid):
        st.error("Customer ID: start with a letter or digit; then letters, digits, _ . @ : - (max 64).")
    elif clicked:
        payload = {
            "customer_id": cid,
            "tenure_months": int(tenure),
            "monthly_spend": float(spend),
            "usage_drop_pct": float(usage_drop),
            "support_tickets": int(tickets),
            "days_since_login": int(since_login),
            "is_annual_plan": int(plan),
            "offer_cost": float(st.session_state.get("offer_cost", 10.0)),
            "retention_value_multiplier": float(st.session_state.get("multiplier", 3.0)),
        }
        with st.spinner("Scoring..."):
            res = score_event(payload)
        saved = False
        with guarded("save the event"):
            db_store.save_user_event(user, payload, res)
            saved = True
        if saved:
            st.session_state.score_result = res
            st.rerun()  # full rerun so the event history updates
        show_score(res)

    result = st.session_state.pop("score_result", None)
    if result:
        st.success("Event scored and saved.")
        show_score(result)


@st.fragment
def admin_panel(user) -> None:
    """Admin clicks rerun only this panel, so the charts are not redrawn each time."""
    require_live_session()
    st.markdown("#### Users")
    with guarded("manage users"):
        users_df = admin.list_users(user)
        st.dataframe(sanitize_for_export(users_df), width="stretch", hide_index=True)
        others = users_df[users_df["id"] != user.id]
        if not others.empty:
            names = dict(zip(others["id"].astype(int), others["username"]))
            a1, a2 = st.columns(2)
            target = a1.selectbox("User", options=list(names), format_func=names.get)
            new_role = a2.selectbox("Role", options=list(ROLES), index=ROLES.index("analyst"))
            b1, b2 = st.columns(2)
            if b1.button("Change role", width="stretch"):
                admin.set_role(user, int(target), new_role)
                st.success(f"{names[target]} is now {new_role}.")
            if b2.button("Unlock sign-in", width="stretch"):
                admin.unlock_user(user, names[target])
                st.success("Unlocked.")

    st.markdown("#### System Logs")
    with guarded("read the logs"):
        if st.checkbox("Show recent log entries"):
            st.code(admin.read_logs(user) or "No entries yet.", language="json")

    st.markdown("#### Dead-Letter Queue")
    with guarded("work with the queue"):
        waiting = admin.dlq_size(user)
        st.caption(f"{waiting} event(s) waiting.")
        if st.button("Replay queue", disabled=not waiting):
            outcome = admin.replay_dlq(user)
            st.success(f"{outcome['replayed']} processed, {outcome['remaining']} still queued.")

    st.markdown("#### Database Backups")
    with guarded("manage backups"):
        if not get_setting("BACKUP_ENCRYPTION_KEY"):
            st.caption("Set BACKUP_ENCRYPTION_KEY to enable encrypted backups.")
        else:
            if st.button("Create backup now"):
                admin.create_backup(user)
                st.success("Backup created.")
            files = admin.list_backups(user)
            if files:
                st.download_button(
                    "Download latest (encrypted)", data=files[0].read_bytes(),
                    file_name=files[0].name, mime="application/octet-stream", on_click="ignore",
                )


artifact_status = load_model_artifact() is not None
db_badge, db_colour = {
    "cloud": ("CLOUD DB", "#34D399"),
    "fallback": ("LOCAL FALLBACK DB", "#FBBF24"),
    "local": ("LOCAL DB", "#94A3B8"),
}[db_store.backend_status()]

top_l, top_r = st.columns([4.4, 1.0], vertical_alignment="center")
with top_l:
    st.markdown(
        f"""
        <div class="top-bar">
            <div class="brand-cluster">
                <div class="crown-box">{CROWN_SVG}</div>
                <div>
                    <div class="hero-title">Causal Retention Workbench</div>
                    <div class="hero-sub">
                        Operator: <span class="mono" style="color:#E5A93C;">@{html.escape(active_user.username)}</span> ({html.escape(active_user.display_name)}) &bull; {html.escape(active_user.role.title())}
                    </div>
                </div>
            </div>
            <div class="mono" style="font-size:12px; text-align:right;">
                <div style="color:{'#34D399' if artifact_status else '#FBBF24'};">{'ENGINE ACTIVE' if artifact_status else 'MODEL OFFLINE'}</div>
                <div style="color:{db_colour};">{db_badge}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with top_r:
    if st.button("Sign Out", width="stretch"):
        sign_out()

st.sidebar.markdown("### Dataset Source (Auto-Cleaner)")
st.sidebar.download_button(
    "Download Sample CSV", data=sample_csv_bytes(), file_name="sample_crm_batch.csv", mime="text/csv",
    width="stretch", on_click="ignore",
)
uploaded_csv = None
if active_user.can_write:
    uploaded_csv = st.sidebar.file_uploader(f"Upload Raw / Custom CSV (max {MAX_UPLOAD_MB} MB)", type=["csv"])
else:
    st.sidebar.caption("Viewers can explore the sample data but cannot upload files.")

status_slot = st.empty()  # always present, so the tabs below keep their place
dataset = None
if uploaded_csv is not None:
    try:
        data, report = score_upload(uploaded_csv.getvalue(), status_slot)
        dataset = (data, report, "upload")
        st.sidebar.success(f"Cleaned & scored {report['rows_final']:,} rows")
    except UploadError as exc:
        st.sidebar.error(str(exc))
    except Exception:
        log_exception("ui.upload_failed")
        st.sidebar.error("Could not process that CSV.")
if dataset is None and st.session_state.get("use_sample"):
    dataset = (*load_sample_dataset(), "sample")

with st.sidebar:  # only after sign-in, so the sign-in page runs no scripts
    st.markdown("---")
    if st.toggle("Animated background", key="animated_background",
                 help="Soft colours that follow your mouse. Stays still if your device asks for reduced motion."):
        ui.liquid_background()

tab_names = ["Analytics & ROI", "Live Event Scorer", "Saved Scenarios & Events", "Account & Data"]
if active_user.role == "admin":
    tab_names.append("Admin")
t_analytics, t_scorer, t_vault, t_settings, *admin_tabs = st.tabs(tab_names)
t_admin = admin_tabs[0] if admin_tabs else None

with t_analytics:
    if dataset is None:
        ui.empty_state(
            "No customer data yet",
            "Upload a CSV from the sidebar, or load the sample CRM dataset to see how the engine works.",
        )
        st.button("Load Sample CRM Dataset", type="primary", on_click=use_sample, width="stretch")
    else:
        analytics_panel(active_user, *dataset)

with t_scorer:
    scorer_panel(active_user)

with t_vault:
    v1, v2 = st.columns([1.3, 1.0])
    ev_df, sc_df = pd.DataFrame(), pd.DataFrame()
    with guarded("load your saved data"):
        ev_df, sc_df = db_store.load_workspace(active_user)
    with v1:
        st.markdown("#### Event History")
        if ev_df.empty:
            st.info("No saved events yet.")
        else:
            st.dataframe(ev_df, width="stretch", hide_index=True)
            st.download_button(
                "Download Events CSV",
                data=sanitize_for_export(ev_df).to_csv(index=False).encode("utf-8"),
                file_name=f"events_user_{active_user.id}.csv",
                mime="text/csv",
                on_click="ignore",
            )
            if active_user.can_write and st.button("Clear Event History"):
                cleared = False
                with guarded("clear the history"):
                    db_store.clear_user_events(active_user)
                    cleared = True
                if cleared:
                    st.rerun()
    with v2:
        st.markdown("#### Saved Scenarios")
        if sc_df.empty:
            st.info("No saved scenarios yet.")
        else:
            st.dataframe(sc_df, width="stretch", hide_index=True)

with t_settings:
    st.markdown("#### Profile")
    st.text(f"Name: {active_user.display_name}")
    st.text(f"Username: {active_user.username}")
    st.text(f"Email: {active_user.email or 'Not set'}")
    st.text(f"Role: {active_user.role.title()}")

    st.markdown("---")
    st.markdown("#### Delete Account & All Data")
    st.caption("Permanently deletes your user record, saved scenarios, and event logs.")
    ack = st.checkbox("Confirm permanent deletion of my account and all associated data.")
    if st.button("Delete Account Permanently", disabled=not ack):
        deleted = False
        with guarded("delete the account"):
            db_store.delete_user_account(active_user)
            deleted = True
        if deleted:
            sign_out("Your account and data were deleted.")

if t_admin is not None:
    with t_admin:
        admin_panel(active_user)
