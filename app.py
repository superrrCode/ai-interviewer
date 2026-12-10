"""AI Interviewer: entry point. Run with:  streamlit run app.py

This file only decides WHICH page to show. Each page lives in its own file:
  landing.py   -> the public landing page
  auth.py      -> login, sign-up and Try Demo
  interview.py -> the dashboard where Priya runs the interview
"""

import streamlit as st

from utils import PRIYA_AVATAR, apply_brand_style

st.set_page_config(
    page_title="AI Interviewer · Practise with an AI that reads your resume",
    page_icon=PRIYA_AVATAR,
    layout="wide",
    initial_sidebar_state="collapsed",
)
apply_brand_style()

# Imported after set_page_config so their module-level code can't run first.
from auth import current_user, render_login, render_signup  # noqa: E402
from interview import render_dashboard  # noqa: E402
from landing import render_landing  # noqa: E402

if "page" not in st.session_state:
    st.session_state.page = "landing"

page = st.session_state.page
if page == "dashboard" and not current_user():
    page = st.session_state.page = "login"

if page == "login":
    render_login()
elif page == "signup":
    render_signup()
elif page == "dashboard":
    render_dashboard()
else:
    render_landing()
