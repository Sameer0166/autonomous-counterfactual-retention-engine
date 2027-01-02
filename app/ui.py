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


# Runs in the page itself. A fixed string: never format user data into it.
# It is drawn at 1/8 size and stretched by CSS, which keeps it soft and cheap.
_LIQUID_BACKGROUND = """
<div id="liquid-bg-on" hidden></div>
<script>
(() => {
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)');
  if (window.__liquidBg || calm.matches) return;
  const host = document.querySelector('[data-testid="stApp"]') || document.body;
  const canvas = document.createElement('canvas');
  canvas.id = 'liquid-bg';
  canvas.setAttribute('aria-hidden', 'true');
  canvas.style.cssText = 'position:fixed;inset:0;width:100vw;height:100vh;pointer-events:none;z-index:-1';
  host.style.isolation = 'isolate';  // keeps the canvas above the page colour and below all content
  host.prepend(canvas);
  const ctx = canvas.getContext('2d');
  const blobs = ['34,211,238', '124,58,237', '52,211,153', '59,130,246', '167,139,250']
    .map((rgb, i) => ({ rgb, phase: i * 1.7, x: 0.15 + 0.17 * i, y: 0.3 + 0.15 * (i % 3) }));
  const pointer = { x: 0.5, y: 0.5 };
  const state = window.__liquidBg = { frames: 0, running: false };
  let frame = 0, last = 0, missingSince = 0;

  function draw(now) {
    frame = requestAnimationFrame(draw);
    if (now - last < 33) return;  // at most about 30 frames a second
    last = now;
    // Switched off or signed out: Streamlit removes the marker, so clean up shortly after.
    if (document.getElementById('liquid-bg-on')) missingSince = 0;
    else if (!missingSince) missingSince = now;
    else if (now - missingSince > 500) return stop();

    const w = Math.ceil(innerWidth / 8), h = Math.ceil(innerHeight / 8);
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    ctx.clearRect(0, 0, w, h);
    ctx.globalCompositeOperation = 'lighter';
    const t = now / 6000, radius = Math.max(w, h) * 0.26;
    blobs.forEach((b, i) => {
      const pull = 0.12 + 0.12 * i;  // each blob leans towards the pointer by a different amount
      const tx = 0.5 + 0.38 * Math.sin(t * (1 + i * 0.13) + b.phase);
      const ty = 0.5 + 0.38 * Math.cos(t * (0.8 + i * 0.17) + b.phase);
      b.x += (tx * (1 - pull) + pointer.x * pull - b.x) * 0.05;
      b.y += (ty * (1 - pull) + pointer.y * pull - b.y) * 0.05;
      const glow = ctx.createRadialGradient(b.x * w, b.y * h, 0, b.x * w, b.y * h, radius);
      glow.addColorStop(0, `rgba(${b.rgb},0.20)`);
      glow.addColorStop(1, `rgba(${b.rgb},0)`);
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, w, h);
    });
    state.frames++;
  }

  const move = (e) => { pointer.x = e.clientX / innerWidth; pointer.y = e.clientY / innerHeight; };
  const play = () => { if (!state.running && !document.hidden) { state.running = true; frame = requestAnimationFrame(draw); } };
  const pause = () => { state.running = false; cancelAnimationFrame(frame); };
  const onVisibility = () => (document.hidden ? pause() : play());
  const onCalm = () => { if (calm.matches) stop(); };
  function stop() {
    pause();
    canvas.remove();
    removeEventListener('pointermove', move);
    document.removeEventListener('visibilitychange', onVisibility);
    calm.removeEventListener('change', onCalm);
    delete window.__liquidBg;
  }
  addEventListener('pointermove', move, { passive: true });
  document.addEventListener('visibilitychange', onVisibility);
  calm.addEventListener('change', onCalm);
  play();
})();
</script>
"""


def liquid_background() -> None:
    """Opt-in animated background. Stops by itself once this element is no longer on the page."""
    st.html(_LIQUID_BACKGROUND, unsafe_allow_javascript=True)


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
