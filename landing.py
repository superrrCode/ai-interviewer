"""The landing page: the first thing HR or anyone opening the live link sees.

All buttons are real Streamlit buttons (not HTML inside an iframe), so clicks
always work. Sections are plain HTML styled to match the rest of the app.
"""

import streamlit as st

from auth import current_user, go, start_demo
from utils import PRIYA_AVATAR, logo_html, svg_data_uri

LANDING_CSS = """
<style>
.hero { display:grid; grid-template-columns: 1.15fr .85fr; gap:2.5rem; align-items:center; padding:2.2rem 0 1rem; }
@media (max-width: 900px){ .hero{ grid-template-columns:1fr; } .grid3,.grid2,.cmp{ grid-template-columns:1fr !important; } }
.eyebrow { display:inline-block; background:#EFF4FF; color:#1D4ED8; font-weight:600; font-size:.82rem;
  padding:.3rem .75rem; border-radius:999px; margin-bottom:1rem; }
.hero h1 { font-size:3.1rem; line-height:1.07; font-weight:800; letter-spacing:-.03em; color:#0F172A; margin:0 0 1rem; }
.hero h1 span { color:#2563EB; }
.hero p.lead { font-size:1.15rem; color:#475569; line-height:1.6; max-width:34rem; }
.preview { border:1px solid #E2E8F0; border-radius:20px; background:#fff; box-shadow:0 24px 60px rgba(37,99,235,.14); overflow:hidden; }
.preview .bar { display:flex; gap:.6rem; align-items:center; padding:.8rem 1rem; border-bottom:1px solid #E2E8F0; background:#F8FAFF; }
.preview .bar img { width:34px; height:34px; border-radius:50%; }
.preview .bar b { font-size:.95rem; } .preview .bar small { color:#16A34A; display:block; font-size:.75rem; }
.preview .body { padding:1rem; display:flex; flex-direction:column; gap:.6rem; }
.bubble { max-width:85%; padding:.6rem .85rem; border-radius:14px; font-size:.9rem; line-height:1.45; }
.bubble.ai { background:#F1F5F9; color:#0F172A; border-bottom-left-radius:4px; }
.bubble.me { background:#2563EB; color:#fff; align-self:flex-end; border-bottom-right-radius:4px; }
.score-chip { display:flex; justify-content:space-between; align-items:center; background:#EFF4FF; border-radius:12px; padding:.7rem .9rem; margin-top:.3rem; }
.score-chip b { font-size:1.6rem; color:#2563EB; }
.strip { display:flex; flex-wrap:wrap; gap:.6rem 1.6rem; justify-content:center; padding:1.2rem; border:1px solid #E2E8F0;
  border-radius:16px; background:#F8FAFF; color:#334155; font-weight:600; font-size:.92rem; margin:1.5rem 0 3rem; }
.section { padding: 2.2rem 0; }
.section h2 { font-size:2.1rem; font-weight:800; letter-spacing:-.02em; color:#0F172A; text-align:center; margin:0 0 .4rem; }
.section .sub { text-align:center; color:#64748B; font-size:1.05rem; margin-bottom:2rem; }
.grid3 { display:grid; grid-template-columns:repeat(3,1fr); gap:1.1rem; }
.grid2 { display:grid; grid-template-columns:repeat(2,1fr); gap:1.1rem; }
.tile { border:1px solid #E2E8F0; border-radius:16px; padding:1.4rem; background:#fff; }
.tile .ic { width:42px; height:42px; border-radius:11px; background:#EFF4FF; display:flex; align-items:center; justify-content:center; margin-bottom:.8rem; }
.tile .ic svg { width:22px; height:22px; stroke:#2563EB; fill:none; stroke-width:2; stroke-linecap:round; stroke-linejoin:round; }
.tile h3 { font-size:1.08rem; font-weight:700; margin:0 0 .35rem; color:#0F172A; }
.tile p { color:#64748B; margin:0; line-height:1.55; font-size:.95rem; }
.step-n { font-weight:800; color:#2563EB; font-size:.85rem; letter-spacing:.08em; }
.cmp { display:grid; grid-template-columns:1fr 1fr; gap:1.1rem; }
.cmp ul { margin:.6rem 0 0; padding-left:1.1rem; color:#475569; line-height:1.9; }
.cmp .good { border-color:#2563EB; box-shadow:0 10px 30px rgba(37,99,235,.10); }
.cta { text-align:center; background:linear-gradient(135deg,#2563EB,#1D4ED8); color:#fff; border-radius:24px; padding:3rem 1.5rem; margin:2.5rem 0 1rem; }
.cta h2 { color:#fff; font-size:2.2rem; font-weight:800; margin:0 0 .5rem; }
.cta p { color:#DBEAFE; margin:0; font-size:1.05rem; }
.foot { display:flex; justify-content:space-between; flex-wrap:wrap; gap:1rem; border-top:1px solid #E2E8F0; padding:1.4rem 0 2rem; color:#64748B; font-size:.9rem; margin-top:2rem; }
</style>
"""


def _icon(path: str) -> str:
    return f'<div class="ic"><svg viewBox="0 0 24 24">{path}</svg></div>'


ICONS = {
    "doc": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h5"/>',
    "video": '<rect x="2" y="6" width="14" height="12" rx="2"/><path d="m22 8-6 4 6 4z"/>',
    "chart": '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/>',
    "chat": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    "rocket": '<path d="M5 15c-1.5 1.5-2 5-2 5s3.5-.5 5-2"/><path d="M9 11a14 14 0 0 1 11-8 14 14 0 0 1-8 11l-3 1-1-1z"/><circle cx="15" cy="9" r="1.5"/>',
    "alert": '<circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16h.01"/>',
    "compass": '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
    "map": '<path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/>',
}


def _header() -> None:
    user = current_user()
    cols = st.columns([5, 1.2, 1.4] if not user else [5, 2.6])
    cols[0].markdown(logo_html(), unsafe_allow_html=True)
    if user:
        if cols[1].button("Go to dashboard →", type="primary", width="stretch", key="hdr_dash"):
            go("dashboard")
            st.rerun()
    else:
        if cols[1].button("Log in", width="stretch", key="hdr_login"):
            go("login")
            st.rerun()
        if cols[2].button("Try Demo", type="primary", width="stretch", key="hdr_demo"):
            start_demo()
            st.rerun()


def _cta_buttons(key: str) -> None:
    _, a, b, _ = st.columns([1.2, 1, 1, 1.2])
    if a.button("Start free interview", type="primary", width="stretch", key=f"cta_start_{key}"):
        go("dashboard" if current_user() else "signup")
        st.rerun()
    if b.button("Try Demo (no login)", width="stretch", key=f"cta_demo_{key}"):
        start_demo()
        st.rerun()


def render_landing() -> None:
    st.markdown(LANDING_CSS, unsafe_allow_html=True)
    _header()

    # ---- hero + live preview
    st.html(f"""
<div class="hero">
  <div>
    <div class="eyebrow">AI mock interviews · free</div>
    <h1>Practise with an AI interviewer that <span>reads your resume</span>.</h1>
    <p class="lead">Upload your resume, pick a role, and Priya asks you the questions a real
    interviewer would: about <b>your</b> projects. Answer by text or face-to-face on video,
    then get a scorecard with exactly what to fix.</p>
  </div>
  <div class="preview">
    <div class="bar"><img src="{svg_data_uri(PRIYA_AVATAR)}"/>
      <div><b>Priya · AI Interviewer</b><small>● Online</small></div></div>
    <div class="body">
      <div class="bubble ai">I saw your Weather App on your resume. How did you handle errors from the OpenWeather API?</div>
      <div class="bubble me">I added retries with a timeout and cached the last good response…</div>
      <div class="bubble ai">Nice. What would you change if it had 10,000 users?</div>
      <div class="score-chip"><span>Interview score</span><b>82<span style="font-size:.9rem;color:#64748B">/100</span></b></div>
    </div>
  </div>
</div>""")
    _cta_buttons("hero")

    # ---- feature strip
    st.html("""<div class="strip">
<span>📄 Resume-aware questions</span><span>🎥 Live video avatar</span><span>💬 Text chat mode</span>
<span>📊 Instant scorecard</span><span>🧭 Skill-gap report</span><span>🛠️ Next-project advice</span></div>""")

    # ---- problem
    st.html(f"""<div class="section"><h2>Why interview prep feels stuck</h2>
<p class="sub">Most students prepare alone, with no feedback and no idea what's missing.</p>
<div class="grid3">
 <div class="tile">{_icon(ICONS['alert'])}<h3>No real practice</h3><p>Reading question lists isn't the same as answering out loud to someone who follows up.</p></div>
 <div class="tile">{_icon(ICONS['compass'])}<h3>Unclear skill gaps</h3><p>You don't know which skills the role expects that your resume doesn't show yet.</p></div>
 <div class="tile">{_icon(ICONS['map'])}<h3>No clear next step</h3><p>Even after a rejection, nobody tells you what to build or learn next.</p></div>
</div></div>""")

    # ---- how it works
    st.html(f"""<div class="section"><h2>From resume to interview-ready in 3 steps</h2>
<p class="sub">Takes about ten minutes.</p>
<div class="grid3">
 <div class="tile">{_icon(ICONS['doc'])}<div class="step-n">STEP 1</div><h3>Upload your resume</h3><p>Tell Priya your name and target role, then drop in your PDF resume.</p></div>
 <div class="tile">{_icon(ICONS['video'])}<div class="step-n">STEP 2</div><h3>Take the interview</h3><p>Chat by text or talk to a lifelike video avatar. Questions are about your projects.</p></div>
 <div class="tile">{_icon(ICONS['chart'])}<div class="step-n">STEP 3</div><h3>Get your scorecard</h3><p>A score out of 100, answer-by-answer feedback, and a resume–role match.</p></div>
</div></div>""")

    # ---- features
    st.html(f"""<div class="section"><h2>Everything you need to improve</h2>
<p class="sub">Feedback you can act on the same day.</p>
<div class="grid3">
 <div class="tile">{_icon(ICONS['chat'])}<h3>Answer-by-answer feedback</h3><p>See what was weak in each answer and how a strong candidate would have said it.</p></div>
 <div class="tile">{_icon(ICONS['target'])}<h3>Missing-skills detection</h3><p>Compares your resume with what the role needs and lists the gaps.</p></div>
 <div class="tile">{_icon(ICONS['rocket'])}<h3>Personalised next project</h3><p>One concrete project to build next, chosen to close your biggest gap.</p></div>
</div></div>""")

    # ---- scorecard preview
    st.html("""<div class="section"><h2>Your scorecard, before you even start</h2>
<p class="sub">This is what you get at the end of every interview.</p>
<div class="grid2">
 <div class="tile"><div class="muted">Overall score</div><div class="big-score">74<span style="font-size:1.2rem;color:#64748B">/100</span></div>
   <p style="margin-top:.6rem">Clear explanations of your projects. Add numbers and outcomes to stand out.</p>
   <div style="margin-top:.8rem"><span class="pill green">Python</span><span class="pill green">REST APIs</span><span class="pill green">Git</span></div></div>
 <div class="tile"><div class="muted">Resume ↔ role match</div><div class="big-score">58%</div>
   <p style="margin-top:.6rem">Missing for this role:</p>
   <div><span class="pill red">RAG</span><span class="pill red">Vector DBs</span><span class="pill red">Model deployment</span></div>
   <p style="margin-top:.8rem"><b>Build next:</b> a resume-search chatbot with RAG, deployed with a live link.</p></div>
</div></div>""")

    # ---- comparison
    st.html("""<div class="section"><h2>Why choose AI Interviewer?</h2><p class="sub">Side by side.</p>
<div class="cmp">
 <div class="tile"><h3>Traditional preparation</h3><ul>
   <li>Generic question lists</li><li>No one to ask follow-ups</li><li>No score, no feedback</li><li>Guessing what to learn next</li></ul></div>
 <div class="tile good"><h3 style="color:#2563EB">AI Interviewer</h3><ul>
   <li>Questions from <b>your</b> resume</li><li>Real follow-ups, text or video</li><li>Scored out of 100, per answer</li><li>Skill gaps + your next project</li></ul></div>
</div></div>""")

    # ---- final CTA
    st.html("""<div class="cta"><h2>Your next interview starts here</h2>
<p>Free. Takes ten minutes. No signup needed for the demo.</p></div>""")
    _cta_buttons("bottom")

    st.html("""<div class="foot"><div><b style="color:#0F172A">AI Interviewer</b> · Built with Python, Streamlit, Groq LLM and Beyond Presence</div>
<div>© 2026 · Made for students preparing for their first tech job</div></div>""")
