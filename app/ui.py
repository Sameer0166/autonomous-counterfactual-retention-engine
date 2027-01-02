"""Look and feel: one stylesheet and a few small HTML blocks. Every text value is escaped."""
import html

import streamlit as st

_CSS = """
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');
:root { --bg:#0B0F19; --glass:rgba(17,24,39,0.66); --line:rgba(148,163,184,0.18); --muted:#94A3B8;
        --cyan:#22D3EE; --emerald:#34D399; --violet:#A78BFA; }
html, body, .stApp { font-family:'IBM Plex Sans', -apple-system, BlinkMacSystemFont, sans-serif; color:#E6EDF3; }
.stApp {
  background:
    radial-gradient(1100px 560px at 8% -8%, rgba(34,211,238,0.11), transparent 62%),
    radial-gradient(900px 560px at 100% 0%, rgba(167,139,250,0.13), transparent 58%),
    radial-gradient(900px 640px at 55% 112%, rgba(52,211,153,0.08), transparent 60%),
    var(--bg);
  background-attachment: fixed;
}
[data-testid="stHeader"] { background:transparent; }
[data-testid="stSidebar"] { background:#0D1220; border-right:1px solid var(--line); }
code, pre, .mono { font-family:'JetBrains Mono', monospace; }

.top-bar { display:flex; align-items:center; justify-content:space-between; gap:16px; flex-wrap:wrap;
  background:var(--glass); backdrop-filter:blur(12px); border:1px solid rgba(34,211,238,0.28);
  border-radius:16px; padding:18px 24px; margin-bottom:18px; box-shadow:0 12px 32px rgba(0,0,0,0.30); }
.brand-cluster { display:flex; align-items:center; gap:16px; }
.crown-box { width:54px; height:54px; min-width:54px; border-radius:12px; background:rgba(11,15,25,0.9);
  border:1px solid rgba(229,169,60,0.45); display:flex; align-items:center; justify-content:center; }
.hero-title { font-size:28px; font-weight:800; letter-spacing:-0.02em; line-height:1.15; color:#F8FAFC; }
.hero-sub { font-size:14px; color:#CBD5E1; margin-top:3px; }

.kpi-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:14px; margin:8px 0 18px; }
.kpi { background:var(--glass); backdrop-filter:blur(12px); border:1px solid var(--line); border-radius:16px;
  padding:18px 20px; min-height:148px; box-shadow:0 12px 32px rgba(0,0,0,0.28); }
.kpi.cyan { border-color:rgba(34,211,238,0.42); }
.kpi.emerald { border-color:rgba(52,211,153,0.42); }
.kpi.violet { border-color:rgba(167,139,250,0.46); }
.kpi-label, .stat-label { font-size:11px; font-weight:600; letter-spacing:0.09em; text-transform:uppercase; color:var(--muted); }
.kpi-value { font-family:'JetBrains Mono', monospace; font-size:28px; font-weight:600; color:#F8FAFC; margin:8px 0 6px;
  font-variant-numeric:tabular-nums; }
.kpi-note { font-size:12.5px; color:var(--muted); line-height:1.5; }

.caption-box { background:var(--glass); border-left:2px solid var(--cyan); padding:10px 14px; border-radius:0 8px 8px 0;
  color:#CBD5E1; font-size:13px; margin:8px 0 16px; }
.pill-pos, .pill-neg, .pill-neu { display:inline-block; padding:6px 12px; border-radius:6px; font-size:12px; font-weight:600;
  font-family:'JetBrains Mono', monospace; border:1px solid; }
.pill-pos { background:rgba(52,211,153,0.15); color:#34D399; border-color:rgba(52,211,153,0.4); }
.pill-neg { background:rgba(248,113,113,0.15); color:#F87171; border-color:rgba(248,113,113,0.4); }
.pill-neu { background:rgba(148,163,184,0.15); color:#CBD5E1; border-color:rgba(148,163,184,0.4); }

.empty-card { text-align:center; padding:52px 24px; margin:18px 0 14px; background:var(--glass);
  border:1px dashed rgba(34,211,238,0.42); border-radius:18px; }
.empty-title { font-size:22px; font-weight:700; color:#F8FAFC; margin-bottom:8px; }
.empty-text { color:var(--muted); max-width:520px; margin:0 auto; line-height:1.6; }

.skeleton { height:148px; border-radius:16px; border:1px solid var(--line); background-size:400% 100%;
  background-image:linear-gradient(90deg, rgba(255,255,255,0.03) 25%, rgba(255,255,255,0.10) 50%, rgba(255,255,255,0.03) 75%);
  animation:shimmer 1.4s linear infinite; }
@keyframes shimmer { from { background-position:100% 0; } to { background-position:0 0; } }
@media (prefers-reduced-motion: reduce) { .skeleton { animation:none; } }
"""


def inject_theme() -> None:
    st.markdown(f"<style>{_CSS}</style>", unsafe_allow_html=True)


def kpi_grid(cards: list[tuple[str, str, list[str], str]]) -> None:
    """Each card is (label, value, note lines, accent: cyan | emerald | violet)."""
    parts = []
    for label, value, notes, accent in cards:
        lines = "<br>".join(html.escape(note) for note in notes)
        parts.append(
            f'<div class="kpi {html.escape(accent)}"><div class="kpi-label">{html.escape(label)}</div>'
            f'<div class="kpi-value">{html.escape(value)}</div><div class="kpi-note">{lines}</div></div>'
        )
    st.markdown(f'<div class="kpi-grid">{"".join(parts)}</div>', unsafe_allow_html=True)


def empty_state(title: str, text: str) -> None:
    st.markdown(
        f'<div class="empty-card"><div class="empty-title">{html.escape(title)}</div>'
        f'<div class="empty-text">{html.escape(text)}</div></div>',
        unsafe_allow_html=True,
    )


def skeleton(count: int = 4) -> None:
    st.markdown(f'<div class="kpi-grid">{"<div class=skeleton></div>" * count}</div>', unsafe_allow_html=True)


def caption(text: str) -> None:
    st.markdown(
        f'<div class="caption-box"><b>What this shows:</b> {html.escape(text)}</div>', unsafe_allow_html=True
    )


def style_figure(fig, height: int = 320):
    """Transparent, fixed-height charts so nothing jumps while they load."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(17,24,39,0.66)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin=dict(l=16, r=16, t=24, b=16),
        font=dict(family="IBM Plex Sans, sans-serif", color="#CBD5E1"),
    )
    fig.update_xaxes(gridcolor="rgba(148,163,184,0.12)", zerolinecolor="rgba(148,163,184,0.25)")
    fig.update_yaxes(gridcolor="rgba(148,163,184,0.12)", zerolinecolor="rgba(148,163,184,0.25)")
    return fig
