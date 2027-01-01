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
import requests
import streamlit as st
import streamlit.components.v1 as components

try:
    import plotly.express as px
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

from app import admin, auth, backup, db_store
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


def mount_full_screen_milky_way() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

        html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
            font-family: 'IBM Plex Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            background: transparent !important;
            color: #E6EDF3;
        }
        [data-testid="stSidebar"] {
            background: rgba(9, 12, 18, 0.56) !important;
            backdrop-filter: blur(5px);
        }
        .block-container {
            position: relative;
            z-index: 2;
        }
        code, pre, .mono { font-family: 'JetBrains Mono', monospace; }

        .top-bar {
            display: flex;
            align-items: center;
            justify-content: space-between;
            background: rgba(12, 18, 30, 0.52);
            backdrop-filter: blur(8px);
            border: 1px solid rgba(165, 195, 255, 0.24);
            border-radius: 14px;
            padding: 18px 24px;
            margin-bottom: 18px;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
        }
        .brand-cluster { display: flex; align-items: center; gap: 16px; }
        .crown-box {
            width: 54px;
            height: 54px;
            min-width: 54px;
            border-radius: 12px;
            background: rgba(9, 12, 18, 0.85);
            border: 1px solid rgba(229, 169, 60, 0.45);
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .hero-title {
            font-size: 28px;
            font-weight: 800;
            letter-spacing: -0.02em;
            line-height: 1.15;
            color: #F8FAFC;
        }
        .hero-sub {
            font-size: 14px;
            color: #CBD5E1;
            margin-top: 3px;
        }
        .stat-tile {
            background: rgba(12, 18, 30, 0.54);
            backdrop-filter: blur(8px);
            border: 1px solid rgba(165, 195, 255, 0.22);
            border-radius: 12px;
            padding: 16px 18px;
        }
        .stat-label {
            font-size: 11px;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #94A3B8;
        }
        .stat-num {
            font-family: 'JetBrains Mono', monospace;
            font-size: 26px;
            font-weight: 600;
            color: #F8FAFC;
            margin: 6px 0 4px 0;
        }
        .stat-note-pos { font-size: 12px; color: #3FB950; font-weight: 500; }
        .stat-note-amber { font-size: 12px; color: #E5A93C; font-weight: 500; }
        .caption-box {
            background: rgba(12, 18, 30, 0.58);
            border-left: 2px solid #E5A93C;
            padding: 10px 14px;
            border-radius: 0 8px 8px 0;
            color: #CBD5E1;
            font-size: 13px;
            margin-top: 8px;
            margin-bottom: 16px;
        }
        .pill-pos {
            background: rgba(63, 185, 80, 0.16);
            color: #3FB950;
            border: 1px solid rgba(63, 185, 80, 0.4);
            padding: 6px 12px;
            border-radius: 6px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 12px;
            font-weight: 600;
            display: inline-block;
        }
        .pill-neg {
            background: rgba(248, 81, 73, 0.16);
            color: #F85149;
            border: 1px solid rgba(248, 81, 73, 0.4);
            padding: 6px 12px;
            border-radius: 6px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 12px;
            font-weight: 600;
            display: inline-block;
        }
        .pill-neu {
            background: rgba(148, 163, 184, 0.16);
            color: #CBD5E1;
            border: 1px solid rgba(148, 163, 184, 0.4);
            padding: 6px 12px;
            border-radius: 6px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 12px;
            font-weight: 600;
            display: inline-block;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    galaxy_launcher = """
    <script>
    (function() {
        const targetWin = window.parent || window;
        const targetDoc = targetWin.document || document;
        if (!targetDoc || !targetDoc.body) return;

        let canvas = targetDoc.getElementById('causal-galaxy-bg-canvas');
        if (!canvas) {
            canvas = targetDoc.createElement('canvas');
            canvas.id = 'causal-galaxy-bg-canvas';
            canvas.style.cssText = [
                'position: fixed',
                'inset: 0',
                'width: 100vw',
                'height: 100vh',
                'z-index: 0',
                'pointer-events: none',
                'background: #02040a'
            ].join(';');
            targetDoc.body.prepend(canvas);
        }

        if (targetWin.__causalGalaxyLoopStarted) return;
        targetWin.__causalGalaxyLoopStarted = true;

        const ctx = canvas.getContext('2d');
        let pointerX = 0.0;
        let pointerY = 0.0;
        let smoothX = 0.0;
        let smoothY = 0.0;

        targetWin.addEventListener('mousemove', function(e) {
            const w = targetWin.innerWidth || 1280;
            const h = targetWin.innerHeight || 720;
            pointerX = (e.clientX / Math.max(1, w) - 0.5) * 2.0;
            pointerY = (e.clientY / Math.max(1, h) - 0.5) * 2.0;
        }, { passive: true });

        function resize() {
            const dpr = Math.min(targetWin.devicePixelRatio || 1, 2);
            const w = targetWin.innerWidth || targetDoc.documentElement.clientWidth || 1280;
            const h = targetWin.innerHeight || targetDoc.documentElement.clientHeight || 720;
            canvas.width = Math.floor(w * dpr);
            canvas.height = Math.floor(h * dpr);
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        }
        resize();
        targetWin.addEventListener('resize', resize);

        const fieldStars = Array.from({ length: 900 }, function() {
            return {
                nx: Math.random(),
                ny: Math.random(),
                r: 0.4 + Math.random() * 1.8,
                depth: 0.25 + Math.random() * 1.15,
                alpha: 0.25 + Math.random() * 0.72,
                phase: Math.random() * Math.PI * 2,
                tint: Math.random()
            };
        });

        const spiralParticles = [];
        const arms = 5;
        for (let a = 0; a < arms; a++) {
            const baseAngle = (a / arms) * Math.PI * 2;
            for (let i = 0; i < 520; i++) {
                const u = Math.pow(Math.random(), 0.68);
                const dist = 16 + u * 760;
                const twist = u * 4.4;
                const scatter = (Math.random() - 0.5) * (16 + u * 92);
                spiralParticles.push({
                    dist: dist,
                    angle: baseAngle + twist + scatter / Math.max(32, dist),
                    r: 0.6 + Math.random() * 2.1 * (1.28 - u * 0.35),
                    u: u,
                    alpha: 0.28 + Math.random() * 0.68,
                    phase: Math.random() * Math.PI * 2
                });
            }
        }

        let tick = 0;
        function draw() {
            tick += 0.0085;
            smoothX += (pointerX - smoothX) * 0.055;
            smoothY += (pointerY - smoothY) * 0.055;

            const w = targetWin.innerWidth || targetDoc.documentElement.clientWidth || 1280;
            const h = targetWin.innerHeight || targetDoc.documentElement.clientHeight || 720;
            const maxDim = Math.max(w, h);

            ctx.fillStyle = '#02040b';
            ctx.fillRect(0, 0, w, h);

            for (let i = 0; i < fieldStars.length; i++) {
                const s = fieldStars[i];
                const px = ((s.nx * w + smoothX * 36 * s.depth) % w + w) % w;
                const py = ((s.ny * h + smoothY * 28 * s.depth) % h + h) % h;
                const twinkle = 0.68 + 0.32 * Math.sin(tick * 3.8 + s.phase);
                const rgb = s.tint > 0.72 ? '255, 228, 185' : (s.tint < 0.28 ? '125, 211, 252' : '238, 244, 255');
                ctx.fillStyle = 'rgba(' + rgb + ',' + (s.alpha * twinkle).toFixed(3) + ')';
                ctx.beginPath();
                ctx.arc(px, py, s.r, 0, Math.PI * 2);
                ctx.fill();
            }

            const cx = w * 0.52 + smoothX * 26;
            const cy = h * 0.50 + smoothY * 20;
            const tilt = -0.26 + smoothX * 0.06;

            const nebula = ctx.createRadialGradient(cx, cy, 8, cx, cy, maxDim * 0.58);
            nebula.addColorStop(0.0, 'rgba(255, 238, 196, 0.34)');
            nebula.addColorStop(0.18, 'rgba(192, 132, 252, 0.18)');
            nebula.addColorStop(0.45, 'rgba(56, 189, 248, 0.10)');
            nebula.addColorStop(0.78, 'rgba(30, 58, 138, 0.05)');
            nebula.addColorStop(1.0, 'rgba(2, 4, 11, 0.0)');
            ctx.fillStyle = nebula;
            ctx.fillRect(0, 0, w, h);

            const scaleRadius = maxDim / 1180;
            for (let i = 0; i < spiralParticles.length; i++) {
                const p = spiralParticles[i];
                const ang = p.angle + tick * 0.16 + smoothX * (0.14 + p.u * 0.22);
                const rad = p.dist * scaleRadius;
                const lx = Math.cos(ang) * rad;
                const ly = Math.sin(ang) * rad * (0.46 + smoothY * 0.04);
                const rx = lx * Math.cos(tilt) - ly * Math.sin(tilt);
                const ry = lx * Math.sin(tilt) + ly * Math.cos(tilt);
                const sx = cx + rx;
                const sy = cy + ry;

                const coreMix = Math.max(0, 1 - p.u * 1.2);
                const rCol = Math.round(115 + coreMix * 140);
                const gCol = Math.round(195 + coreMix * 42);
                const bCol = Math.round(255 - coreMix * 75);
                const pulse = 0.78 + 0.22 * Math.sin(tick * 2.6 + p.phase);

                ctx.fillStyle = 'rgba(' + rCol + ',' + gCol + ',' + bCol + ',' + Math.min(1, p.alpha * pulse).toFixed(3) + ')';
                ctx.beginPath();
                ctx.arc(sx, sy, p.r * Math.max(0.85, scaleRadius), 0, Math.PI * 2);
                ctx.fill();
            }

            targetWin.requestAnimationFrame(draw);
        }
        targetWin.requestAnimationFrame(draw);
    })();
    </script>
    """
    components.html(galaxy_launcher, height=0, scrolling=False)


mount_full_screen_milky_way()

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


@st.cache_data
def load_default_scored_data() -> pd.DataFrame:
    return pd.read_csv(SCORED_PATH)


@st.cache_resource
def load_model_artifact():
    if os.path.exists(MODEL_PATH):
        try:
            return joblib.load(MODEL_PATH)
        except Exception:
            log_exception("model.load_failed")
            st.warning("The causal model could not be loaded; showing the pre-scored dataset.")
            return None
    return None


artifact = load_model_artifact()
base_df = load_default_scored_data()
db_badge, db_colour = {
    "cloud": ("CLOUD DB", "#3FB950"),
    "fallback": ("LOCAL FALLBACK DB", "#E5A93C"),
    "local": ("LOCAL DB", "#94A3B8"),
}[db_store.backend_status()]

top_l, top_r = st.columns([4.4, 1.0])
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
                <div style="color:#3FB950;">ENGINE ACTIVE</div>
                <div style="color:{db_colour};">{db_badge}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with top_r:
    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
    if st.button("Sign Out", width="stretch"):
        sign_out()

st.sidebar.markdown("### Campaign Economics")
budget_cap = st.sidebar.slider("Budget Cap ($)", 500, 50000, 10000, 500)
offer_cost = st.sidebar.slider("Offer Cost / User ($)", 1.0, 50.0, 10.0, 1.0)
multiplier = st.sidebar.slider("LTV Multiplier (x Spend)", 1.0, 12.0, 3.0, 0.5)

st.sidebar.markdown("---")
st.sidebar.markdown("### Dataset Source (Auto-Cleaner)")
sample_bytes = base_df[REQUIRED_FEATURES].head(100).to_csv(index=False).encode("utf-8")
st.sidebar.download_button(
    "Download Sample CSV",
    data=sample_bytes,
    file_name="sample_crm_batch.csv",
    mime="text/csv",
    width="stretch",
)

uploaded_csv = None
if active_user.can_write:
    uploaded_csv = st.sidebar.file_uploader(f"Upload Raw / Custom CSV (max {MAX_UPLOAD_MB} MB)", type=["csv"])
else:
    st.sidebar.caption("Viewers can explore the sample data but cannot upload files.")

df_sim = None
if uploaded_csv is not None:
    try:
        df_sim, clean_report = prepare_dataset_safely(read_upload(uploaded_csv.getvalue()), artifact)
        st.sidebar.success(f"Cleaned & scored {clean_report['rows_final']:,} rows")
    except UploadError as exc:
        st.sidebar.error(str(exc))
    except Exception:
        log_exception("ui.upload_failed")
        st.sidebar.error("Could not process that CSV. Showing the sample data instead.")
if df_sim is None:
    df_sim, _ = prepare_dataset_safely(base_df, artifact)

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
cohort_options = sorted(df_sim["assigned_cohort"].unique().tolist())
selected_cohorts = st.sidebar.multiselect("Cohort Filter", options=cohort_options, default=cohort_options)
df_view = df_sim[df_sim["assigned_cohort"].isin(selected_cohorts)] if selected_cohorts else df_sim

max_targets = int(budget_cap // offer_cost)
causal_candidates = df_sim[
    (df_sim["assigned_cohort"] == "Persuadable (Target)") & (df_sim["expected_net_val"] > 0)
].sort_values(by="expected_net_val", ascending=False)
causal_targeted = causal_candidates.head(max_targets)
naive_targeted = df_sim.sort_values(by="baseline_y_prob", ascending=True).head(max_targets)

causal_spend = len(causal_targeted) * offer_cost
causal_roi = float(causal_targeted["true_net_val"].sum())
naive_roi = float(naive_targeted["true_net_val"].sum())
roi_gain = causal_roi - naive_roi
sleeping_dogs = int((df_sim["assigned_cohort"] == "Sleeping Dog (Suppress)").sum())

k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(
        f"""
        <div class="stat-tile">
            <div class="stat-label">Causal Net ROI</div>
            <div class="stat-num">${causal_roi:,.0f}</div>
            <div class="stat-note-pos">{roi_gain:+,.0f} vs. naive churn targeting</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k2:
    st.markdown(
        f"""
        <div class="stat-tile">
            <div class="stat-label">Persuadables Targeted</div>
            <div class="stat-num">{len(causal_targeted):,}</div>
            <div class="stat-note-pos">${causal_spend:,.0f} spent of ${budget_cap:,.0f} cap</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k3:
    st.markdown(
        f"""
        <div class="stat-tile">
            <div class="stat-label">Sleeping Dogs Suppressed</div>
            <div class="stat-num">{sleeping_dogs:,}</div>
            <div class="stat-note-amber">Outreach blocked where CATE &lt; -0.05</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k4:
    st.markdown(
        f"""
        <div class="stat-tile">
            <div class="stat-label">Scored Population</div>
            <div class="stat-num">{len(df_sim):,}</div>
            <div class="stat-note-pos">CausalForestDML // r = 0.8806</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

tab_names = ["Analytics & ROI", "Live Event Scorer", "Saved Scenarios & Events", "Account & Data"]
if active_user.role == "admin":
    tab_names.append("Admin")
t_analytics, t_scorer, t_vault, t_settings, *admin_tabs = st.tabs(tab_names)
t_admin = admin_tabs[0] if admin_tabs else None

with t_analytics:
    sc_l, sc_r = st.columns([3.2, 1.0])
    with sc_l:
        scen_title = st.text_input("Scenario Name", placeholder="e.g. $10k Budget / $10 Offer / 3.0x LTV")
    with sc_r:
        st.markdown("<div style='height:26px;'></div>", unsafe_allow_html=True)
        if st.button("Save Scenario", width="stretch", disabled=not active_user.can_write):
            with guarded("save the scenario"):
                db_store.save_user_scenario(
                    active_user, clean_text(scen_title, 120), budget_cap, offer_cost, multiplier, round(causal_roi, 2)
                )
                st.success("Scenario saved.")

    g1, g2 = st.columns([1.2, 1.0])
    with g1:
        st.markdown("#### Cumulative Net ROI: Causal Uplift vs. Naive Churn Ranking")
        pcts = np.linspace(0.05, 1.0, 20)
        n_rows = max(1, len(df_sim))
        c_ord = df_sim.sort_values(by="expected_net_val", ascending=False)
        n_ord = df_sim.sort_values(by="baseline_y_prob", ascending=True)
        curve_df = pd.DataFrame(
            [
                {
                    "Targeted_Pct": int(round(p * 100)),
                    "Causal_Uplift_ROI": round(float(c_ord.head(max(1, int(n_rows * p)))["true_net_val"].sum()), 2),
                    "Naive_Churn_ROI": round(float(n_ord.head(max(1, int(n_rows * p)))["true_net_val"].sum()), 2),
                }
                for p in pcts
            ]
        )
        if HAS_PLOTLY:
            fig1 = go.Figure()
            fig1.add_trace(
                go.Scatter(
                    x=curve_df["Targeted_Pct"],
                    y=curve_df["Causal_Uplift_ROI"],
                    mode="lines+markers",
                    name="Causal Uplift (CATE + ROI)",
                    line=dict(color="#E5A93C", width=2.5),
                )
            )
            fig1.add_trace(
                go.Scatter(
                    x=curve_df["Targeted_Pct"],
                    y=curve_df["Naive_Churn_ROI"],
                    mode="lines+markers",
                    name="Naive Churn Risk",
                    line=dict(color="#8B949E", width=2, dash="dash"),
                )
            )
            fig1.update_layout(
                template="plotly_dark",
                paper_bgcolor="#161B22",
                plot_bgcolor="#0E1116",
                xaxis_title="Share of Customers Targeted (%)",
                yaxis_title="Cumulative Net ROI ($)",
                hovermode="x unified",
                height=320,
            )
            st.plotly_chart(fig1, width="stretch")
        else:
            st.line_chart(curve_df.set_index("Targeted_Pct"), width="stretch")
        st.markdown(
            '<div class="caption-box"><b>What this shows:</b> Compares net retention value when prioritizing positive-ROI persuadables versus ranking purely by churn risk.</div>',
            unsafe_allow_html=True,
        )

    with g2:
        st.markdown("#### Mean Expected Net Value by Cohort")
        cohort_tbl = (
            df_view.groupby("assigned_cohort", as_index=False)
            .agg(
                Customers=("pred_cate_cf", "count"),
                Mean_CATE=("pred_cate_cf", "mean"),
                Mean_Net_ROI=("expected_net_val", "mean"),
            )
            .sort_values(by="Mean_Net_ROI", ascending=False)
        )
        if HAS_PLOTLY and not cohort_tbl.empty:
            fig2 = px.bar(
                cohort_tbl,
                x="assigned_cohort",
                y="Mean_Net_ROI",
                color="assigned_cohort",
                text=cohort_tbl["Mean_Net_ROI"].map(lambda v: f"${v:,.1f}"),
                template="plotly_dark",
                color_discrete_sequence=["#3FB950", "#8B949E", "#D29922", "#F85149"],
            )
            fig2.update_traces(textposition="outside")
            fig2.update_layout(
                showlegend=False,
                paper_bgcolor="#161B22",
                plot_bgcolor="#0E1116",
                xaxis_title="",
                yaxis_title="Avg Net ROI ($ / user)",
                height=320,
            )
            st.plotly_chart(fig2, width="stretch")
        st.markdown(
            '<div class="caption-box"><b>What this shows:</b> Average expected net profit per user after offer cost across cohorts.</div>',
            unsafe_allow_html=True,
        )

    g3, g4 = st.columns([1.15, 1.0])
    with g3:
        st.markdown("#### Predicted CATE vs. 30-Day Usage Drop (%)")
        sample_pts = df_view.sample(min(len(df_view), 500), random_state=42)
        if HAS_PLOTLY and not sample_pts.empty:
            fig3 = px.scatter(
                sample_pts,
                x="usage_drop_pct",
                y="pred_cate_cf",
                color="assigned_cohort",
                hover_data=["monthly_spend", "support_tickets", "expected_net_val"],
                template="plotly_dark",
                color_discrete_sequence=["#3FB950", "#8B949E", "#D29922", "#F85149"],
            )
            fig3.add_hline(y=0.0, line_dash="dot", line_color="#8B949E")
            fig3.update_layout(
                paper_bgcolor="#161B22",
                plot_bgcolor="#0E1116",
                xaxis_title="Usage Drop (%)",
                yaxis_title="Predicted CATE",
                height=320,
            )
            st.plotly_chart(fig3, width="stretch")
        st.markdown(
            '<div class="caption-box"><b>What this shows:</b> Individual uplift across usage drop levels; negative values flag Sleeping Dogs.</div>',
            unsafe_allow_html=True,
        )

    with g4:
        st.markdown("#### Treatment Effect Drivers (CausalForestDML)")
        if artifact is not None and HAS_PLOTLY:
            imp = pd.DataFrame(
                {
                    "Feature": artifact["feature_cols"],
                    "Importance": np.round(artifact["model"].feature_importances_, 4),
                }
            ).sort_values(by="Importance", ascending=True)
            fig4 = px.bar(
                imp,
                x="Importance",
                y="Feature",
                orientation="h",
                text="Importance",
                template="plotly_dark",
                color_discrete_sequence=["#E5A93C"],
            )
            fig4.update_traces(textposition="outside")
            fig4.update_layout(
                paper_bgcolor="#161B22",
                plot_bgcolor="#0E1116",
                xaxis_title="Heterogeneity Importance",
                yaxis_title="",
                height=320,
            )
            st.plotly_chart(fig4, width="stretch")
        st.markdown(
            '<div class="caption-box"><b>What this shows:</b> Customer attributes that drive differences in treatment response.</div>',
            unsafe_allow_html=True,
        )

    show_tbl = cohort_tbl.copy()
    show_tbl["Mean_CATE"] = show_tbl["Mean_CATE"].round(4)
    show_tbl["Mean_Net_ROI"] = show_tbl["Mean_Net_ROI"].map(lambda v: f"${v:,.2f}")
    st.dataframe(show_tbl, width="stretch", hide_index=True)

with t_scorer:
    st.markdown("#### Score Single Customer Event")
    preset = st.selectbox("Preset Profile", ["Custom", "Persuadable", "Sleeping Dog", "Sure Thing"])
    t_v, s_v, u_v, k_v, l_v, a_v = 14, 130.0, 42.0, 1, 12, 0
    if preset == "Persuadable":
        t_v, s_v, u_v, k_v, l_v, a_v = 16, 150.0, 45.0, 0, 10, 0
    elif preset == "Sleeping Dog":
        t_v, s_v, u_v, k_v, l_v, a_v = 28, 110.0, 22.0, 5, 6, 1
    elif preset == "Sure Thing":
        t_v, s_v, u_v, k_v, l_v, a_v = 36, 180.0, 5.0, 0, 1, 1

    f1, f2, f3 = st.columns(3)
    with f1:
        cid = st.text_input("Customer ID", value="CUST_90001", max_chars=64).strip()
        ten = st.slider("Tenure (Months)", 1, 48, t_v)
    with f2:
        m_spend = st.number_input("Monthly Spend ($)", min_value=5.0, max_value=5000.0, value=s_v, step=10.0)
        u_drop = st.slider("Usage Drop (%)", 0.0, 100.0, u_v, step=1.0)
    with f3:
        tix = st.slider("Support Tickets", 0, 15, k_v)
        d_login = st.slider("Days Since Login", 0, 60, l_v)
        plan = st.selectbox("Plan", options=[0, 1], index=a_v, format_func=lambda x: "Annual" if x == 1 else "Monthly")

    score_clicked = st.button("Score & Save Event", type="primary", disabled=not active_user.can_write)
    if score_clicked and not CUSTOMER_ID_RE.fullmatch(cid):
        st.error("Customer ID: start with a letter or digit; then letters, digits, _ . @ : - (max 64).")
    elif score_clicked:
        payload = {
            "customer_id": cid,
            "tenure_months": int(ten),
            "monthly_spend": float(m_spend),
            "usage_drop_pct": float(u_drop),
            "support_tickets": int(tix),
            "days_since_login": int(d_login),
            "is_annual_plan": int(plan),
            "offer_cost": float(offer_cost),
            "retention_value_multiplier": float(multiplier),
        }
        try:
            if not is_allowed_api_url(API_URL):
                raise ValueError("scoring API URL not allowed")
            resp = requests.post(
                f"{API_URL}/score", json=payload, timeout=3, allow_redirects=False,
                headers={"X-API-Key": get_setting("SCORING_API_KEY")},
            )
            if resp.status_code != 200:
                raise ValueError("scoring API unavailable")
            res = resp.json()
        except (requests.RequestException, ValueError):  # no API running: score with the local model
            if artifact is not None and hasattr(artifact.get("model"), "effect"):
                row_df = pd.DataFrame([{c: payload[c] for c in artifact["feature_cols"]}])
                c_val = float(artifact["model"].effect(row_df).ravel()[0])
            else:
                c_val = float(np.clip((u_drop / 100.0) * 0.25 - (tix * 0.03), -0.15, 0.35))
            r_val = c_val * m_spend * multiplier
            n_val = r_val - offer_cost
            if c_val < -0.05:
                coh, act = "Sleeping Dog", "SUPPRESS_OUTREACH"
            elif c_val >= 0.08 and n_val > 0:
                coh, act = "Persuadable", "TRIGGER_RETENTION_OFFER"
            else:
                coh, act = "Skip / Monitor", "SKIP_NO_OFFER"
            res = {
                "customer_id": cid,
                "predicted_cate": round(c_val, 4),
                "expected_retained_value": round(r_val, 2),
                "expected_net_value": round(n_val, 2),
                "cohort": coh,
                "recommended_action": act,
            }

        with guarded("save the event"):
            db_store.save_user_event(active_user, payload, res)
            st.success("Event scored and saved.")

        o1, o2, o3, o4 = st.columns(4)
        o1.metric("Predicted CATE", f"{res['predicted_cate']:+.4f}")
        o2.metric("Expected Net Value", f"${res['expected_net_value']:,.2f}")
        o3.metric("Cohort", res["cohort"])
        if res["recommended_action"] == "TRIGGER_RETENTION_OFFER":
            o4.markdown('<div class="stat-label">Action</div><div class="pill-pos">TRIGGER OFFER</div>', unsafe_allow_html=True)
        elif res["recommended_action"] == "SUPPRESS_OUTREACH":
            o4.markdown('<div class="stat-label">Action</div><div class="pill-neg">SUPPRESS OUTREACH</div>', unsafe_allow_html=True)
        else:
            o4.markdown('<div class="stat-label">Action</div><div class="pill-neu">SKIP NO OFFER</div>', unsafe_allow_html=True)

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
        st.markdown("#### Users")
        with guarded("manage users"):
            users_df = admin.list_users(active_user)
            st.dataframe(sanitize_for_export(users_df), width="stretch", hide_index=True)
            others = users_df[users_df["id"] != active_user.id]
            if not others.empty:
                names = dict(zip(others["id"].astype(int), others["username"]))
                a1, a2 = st.columns(2)
                target = a1.selectbox("User", options=list(names), format_func=names.get)
                new_role = a2.selectbox("Role", options=list(ROLES), index=ROLES.index("analyst"))
                b1, b2 = st.columns(2)
                if b1.button("Change role", width="stretch"):
                    admin.set_role(active_user, int(target), new_role)
                    st.success(f"{names[target]} is now {new_role}.")
                if b2.button("Unlock sign-in", width="stretch"):
                    admin.unlock_user(active_user, names[target])
                    st.success("Unlocked.")

        st.markdown("#### System Logs")
        with guarded("read the logs"):
            if st.checkbox("Show recent log entries"):
                st.code(admin.read_logs(active_user) or "No entries yet.", language="json")

        st.markdown("#### Dead-Letter Queue")
        with guarded("work with the queue"):
            waiting = admin.dlq_size(active_user)
            st.caption(f"{waiting} event(s) waiting.")
            if st.button("Replay queue", disabled=not waiting):
                outcome = admin.replay_dlq(active_user)
                st.success(f"{outcome['replayed']} processed, {outcome['remaining']} still queued.")

        st.markdown("#### Database Backups")
        with guarded("manage backups"):
            if not get_setting("BACKUP_ENCRYPTION_KEY"):
                st.caption("Set BACKUP_ENCRYPTION_KEY to enable encrypted backups.")
            else:
                if st.button("Create backup now"):
                    admin.create_backup(active_user)
                    st.success("Backup created.")
                files = admin.list_backups(active_user)
                if files:
                    st.download_button(
                        "Download latest (encrypted)", data=files[0].read_bytes(),
                        file_name=files[0].name, mime="application/octet-stream",
                    )
