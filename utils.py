"""Shared helpers: reading keys, reading the resume PDF, and the site-wide look."""

import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from pypdf import PdfReader

ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"
PRIYA_AVATAR = str(ASSETS / "priya.svg")
USER_AVATAR = str(ASSETS / "user.svg")

# Read .env once when the app starts (local development).
load_dotenv(ROOT / ".env")


def get_key(name: str, default: str = "") -> str:
    """Return a setting from .env (local) or st.secrets (Streamlit Cloud).

    Keys are never written in the code itself, so the code can be public on
    GitHub while the keys stay private.
    """
    value = os.getenv(name)
    if value:
        return value.strip()
    try:
        if name in st.secrets:
            return str(st.secrets[name]).strip()
    except Exception:  # no secrets.toml at all -> that's fine locally
        pass
    return default


def has_real_key(name: str) -> bool:
    value = get_key(name)
    return bool(value) and not value.startswith("your-")


def extract_resume_text(uploaded_file) -> str:
    """Pull plain text out of an uploaded PDF resume."""
    reader = PdfReader(uploaded_file)
    pages = [(page.extract_text() or "") for page in reader.pages]
    text = "\n".join(pages).strip()
    # Keep the prompt a sensible size; resumes are rarely longer than this.
    return text[:12000]


# --------------------------------------------------------------------------
# Look and feel: one blue-and-white style shared by every page.
# --------------------------------------------------------------------------
BRAND_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"], .stMarkdown, .stButton button, input, textarea {
  font-family: 'Inter', system-ui, -apple-system, sans-serif !important;
}
:root {
  --blue: #2563EB; --blue-dark: #1D4ED8; --blue-soft: #EFF4FF;
  --ink: #0F172A; --muted: #64748B; --line: #E2E8F0;
}
/* hide the default sidebar + its toggle; we don't need it */
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
[data-testid="collapsedControl"] { display: none !important; }
#MainMenu, footer { visibility: hidden; }
.block-container { padding-top: 1.2rem; max-width: 1150px; }

/* buttons */
.stButton button, .stFormSubmitButton button, .stDownloadButton button {
  border-radius: 10px; font-weight: 600; padding: .55rem 1.1rem;
  border: 1px solid var(--line); transition: all .15s ease;
}
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {
  background: var(--blue); border-color: var(--blue); color: #fff;
}
.stButton button[kind="primary"]:hover { background: var(--blue-dark); }

/* top bar */
.topbar { display:flex; align-items:center; gap:.6rem; }
.logo-mark { width:34px; height:34px; border-radius:9px; background:var(--blue);
  display:flex; align-items:center; justify-content:center; color:#fff; font-weight:800; }
.logo-text { font-weight:800; font-size:1.15rem; color:var(--ink); letter-spacing:-.01em; }
.logo-text span { color: var(--blue); }

/* chat */
[data-testid="stChatMessage"] { background: transparent; padding: .35rem 0; }
[data-testid="stElementContainer"]:has(> div > div > div > .bubble-tag),
[data-testid="stElementContainer"]:has(.bubble-tag) { display:none; }
[data-testid="stChatMessage"]:has(.bubble-tag.ai) [data-testid="stChatMessageContent"] {
  background:#F1F5F9; border-radius:4px 16px 16px 16px; padding:.6rem .95rem; flex:0 1 auto; max-width:82%; }
[data-testid="stChatMessage"]:has(.bubble-tag.me) { flex-direction: row-reverse; }
[data-testid="stChatMessage"]:has(.bubble-tag.me) [data-testid="stChatMessageContent"] {
  background:var(--blue); color:#fff; border-radius:16px 4px 16px 16px; padding:.6rem .95rem;
  flex:0 1 auto; max-width:75%; }
[data-testid="stChatMessage"]:has(.bubble-tag.me) [data-testid="stChatMessageContent"] * { color:#fff; }
[data-testid="stChatMessage"]:has(.bubble-tag.ai) [data-testid="stChatMessageContent"] { margin:0 auto 0 0 !important; }
[data-testid="stChatMessage"]:has(.bubble-tag.me) [data-testid="stChatMessageContent"] { margin:0 0 0 auto !important; }
[data-testid="stChatMessage"]:has(.bubble-tag) [data-testid="stMarkdownContainer"] { margin-bottom:0 !important; }
[data-testid="stChatMessage"]:has(.bubble-tag) [data-testid="stVerticalBlock"] { gap:.4rem; }
[data-testid="stChatMessageContent"] p { margin-bottom:.35rem; }
[data-testid="stChatMessageContent"] p:last-child { margin-bottom:0; }
.stButton button:disabled, .stButton button[kind="primary"]:disabled {
  background:#E2E8F0 !important; border-color:#E2E8F0 !important; color:#94A3B8 !important; }
.chat-shell { border:1px solid var(--line); border-radius:18px; background:#fff;
  box-shadow: 0 10px 30px rgba(37,99,235,.06); }
.chat-head { display:flex; align-items:center; gap:.75rem; padding: .9rem 1.1rem;
  border-bottom:1px solid var(--line); background: linear-gradient(180deg,#F8FAFF,#fff);
  border-radius:18px 18px 0 0; }
.chat-head img { width:44px; height:44px; border-radius:50%; }
.chat-head .who { font-weight:700; color:var(--ink); }
.chat-head .status { font-size:.82rem; color:#16A34A; display:flex; align-items:center; gap:.35rem; }
.chat-head .status:before { content:""; width:8px; height:8px; border-radius:50%; background:#22C55E; }
.typing { display:inline-flex; gap:4px; align-items:center; color:var(--muted); font-size:.9rem; }
.typing i { width:7px; height:7px; border-radius:50%; background:#94A3B8;
  animation: blink 1.2s infinite ease-in-out; display:inline-block; }
.typing i:nth-child(2){ animation-delay:.2s } .typing i:nth-child(3){ animation-delay:.4s }
@keyframes blink { 0%,80%,100%{ opacity:.25; transform:translateY(0)} 40%{ opacity:1; transform:translateY(-3px)} }

/* cards */
.card { border:1px solid var(--line); border-radius:16px; padding:1.2rem 1.3rem; background:#fff; }
.pill { display:inline-block; padding:.22rem .65rem; border-radius:999px; font-size:.8rem;
  font-weight:600; background:var(--blue-soft); color:var(--blue-dark); margin:.15rem .25rem .15rem 0; }
.pill.red { background:#FEF2F2; color:#B91C1C; }
.pill.green { background:#F0FDF4; color:#15803D; }
.big-score { font-size:3rem; font-weight:800; color:var(--blue); line-height:1; }
.muted { color: var(--muted); }
</style>
"""


def apply_brand_style() -> None:
    st.markdown(BRAND_CSS, unsafe_allow_html=True)


def svg_data_uri(path: str) -> str:
    """Turn an SVG file into an inline image source for HTML snippets."""
    import base64
    data = Path(path).read_bytes()
    return "data:image/svg+xml;base64," + base64.b64encode(data).decode()


def logo_html() -> str:
    return (
        '<div class="topbar"><div class="logo-mark">AI</div>'
        '<div class="logo-text">AI <span>Interviewer</span></div></div>'
    )
