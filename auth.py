"""Login, sign-up and the one-click Try Demo.

Passwords are never stored as plain text. Each one gets a random salt and is
hashed with PBKDF2-SHA256 (200,000 rounds), so even we cannot read them.
Users live in a small SQLite file: data/users.db.
"""

import hashlib
import hmac
import re
import secrets
import sqlite3
from pathlib import Path

import streamlit as st

from utils import logo_html

DB_PATH = Path(__file__).parent / "data" / "users.db"
ITERATIONS = 200_000
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------------------------------------------------------------- database
def _db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS users (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               full_name TEXT NOT NULL,
               email TEXT UNIQUE NOT NULL,
               salt TEXT NOT NULL,
               password_hash TEXT NOT NULL,
               created_at TEXT DEFAULT CURRENT_TIMESTAMP)"""
    )
    return conn


def _hash(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS).hex()


def create_user(full_name: str, email: str, password: str) -> tuple[bool, str]:
    full_name, email = full_name.strip(), email.strip().lower()
    if not full_name:
        return False, "Please enter your full name."
    if not EMAIL_RE.match(email):
        return False, "Please enter a valid email address."
    if len(password) < 8:
        return False, "Password must be at least 8 characters."
    salt = secrets.token_hex(16)
    try:
        with _db() as conn:
            conn.execute(
                "INSERT INTO users (full_name, email, salt, password_hash) VALUES (?, ?, ?, ?)",
                (full_name, email, salt, _hash(password, salt)),
            )
    except sqlite3.IntegrityError:
        return False, "An account with this email already exists. Try logging in."
    return True, "Account created."


def verify_user(email: str, password: str) -> dict | None:
    with _db() as conn:
        row = conn.execute(
            "SELECT full_name, email, salt, password_hash FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()
    if not row:
        return None
    full_name, email, salt, stored = row
    if hmac.compare_digest(_hash(password, salt), stored):
        return {"name": full_name, "email": email, "demo": False}
    return None


# ---------------------------------------------------------------- session
def current_user() -> dict | None:
    return st.session_state.get("user")


def login_as(user: dict) -> None:
    st.session_state.user = user
    st.session_state.page = "dashboard"


def start_demo() -> None:
    login_as({"name": "Guest", "email": None, "demo": True})


def logout() -> None:
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state.page = "landing"


def go(page: str) -> None:
    st.session_state.page = page


# ---------------------------------------------------------------- pages
def _auth_header() -> None:
    left, right = st.columns([3, 1])
    left.markdown(logo_html(), unsafe_allow_html=True)
    if right.button("← Back to home", width="stretch"):
        go("landing")
        st.rerun()


def _demo_box() -> None:
    st.markdown(
        '<div style="text-align:center;margin:1.2rem 0 .5rem" class="muted">'
        "Just want to look around? No account needed.</div>",
        unsafe_allow_html=True,
    )
    if st.button("✨ Try Demo, skip login", width="stretch", key="demo_from_auth"):
        start_demo()
        st.rerun()


def render_login() -> None:
    _auth_header()
    _, mid, _ = st.columns([1, 1.3, 1])
    with mid:
        st.markdown("<h2 style='margin-top:1.5rem'>Welcome back</h2>"
                    "<p class='muted'>Log in to continue your interview practice.</p>",
                    unsafe_allow_html=True)
        with st.form("login_form"):
            email = st.text_input("Email", placeholder="you@example.com")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in", type="primary", width="stretch")
        if submitted:
            user = verify_user(email, password)
            if user:
                login_as(user)
                st.rerun()
            else:
                st.error("The email or password is incorrect.")
        if st.button("New here? Create your account", width="stretch"):
            go("signup")
            st.rerun()
        _demo_box()


def render_signup() -> None:
    _auth_header()
    _, mid, _ = st.columns([1, 1.3, 1])
    with mid:
        st.markdown("<h2 style='margin-top:1.5rem'>Create your account</h2>"
                    "<p class='muted'>Practise unlimited AI interviews for free.</p>",
                    unsafe_allow_html=True)
        with st.form("signup_form"):
            full_name = st.text_input("Full name")
            email = st.text_input("Email", placeholder="you@example.com")
            password = st.text_input("Password", type="password", help="At least 8 characters")
            submitted = st.form_submit_button("Create account", type="primary", width="stretch")
        if submitted:
            ok, msg = create_user(full_name, email, password)
            if ok:
                login_as(verify_user(email, password))
                st.rerun()
            else:
                st.error(msg)
        if st.button("Already have an account? Log in", width="stretch"):
            go("login")
            st.rerun()
        _demo_box()
