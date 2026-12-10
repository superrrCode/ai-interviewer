"""The video interviewer: everything that talks to Beyond Presence.

Flow for one video interview:
  1. create_interview_agent()  -> makes a one-time agent named Priya whose
                                  system prompt holds this candidate's questions
  2. render_video_call()       -> shows that agent as a live video call (iframe)
  3. fetch_transcript()        -> after the call, downloads what was said
  4. delete_agent()            -> removes the one-time agent to keep things tidy
"""

import requests
import streamlit.components.v1 as components

from utils import get_key, has_real_key

API = "https://api.bey.dev/v1"
TIMEOUT = 20


def bey_available() -> bool:
    return has_real_key("BEY_API_KEY")


def _headers() -> dict:
    return {"x-api-key": get_key("BEY_API_KEY"), "Content-Type": "application/json"}


def get_avatar_id() -> str:
    """Use BEY_AVATAR_ID if set, otherwise the first available avatar on the account."""
    chosen = get_key("BEY_AVATAR_ID")
    if chosen:
        return chosen
    resp = requests.get(f"{API}/avatars", headers=_headers(), params={"limit": 20}, timeout=TIMEOUT)
    resp.raise_for_status()
    avatars = resp.json().get("data", [])
    ready = [a for a in avatars if a.get("status", "available") == "available"] or avatars
    if not ready:
        raise RuntimeError("No avatars found on your Beyond Presence account.")
    return ready[0]["id"]


def create_interview_agent(name: str, role: str, resume_text: str, questions: list[str]) -> str:
    numbered = "\n".join(f"{i + 1}. {q}" for i, q in enumerate(questions))
    system_prompt = f"""You are Priya, a warm, professional interviewer at a top tech company.
You are interviewing {name} for the role of {role}.

You have already read their resume:
\"\"\"{resume_text[:6000]}\"\"\"

Ask these questions, ONE at a time, in this order:
{numbered}

Rules:
- Wait for the candidate to finish answering before moving on.
- After each answer you may ask at most one short follow-up if the answer was vague.
- Keep your own turns short (1-2 sentences). Sound like a real human interviewer.
- Never give scores or say whether an answer was right or wrong.
- After the last question, thank {name}, tell them their scorecard will appear on screen
  once they click "End interview & get my score", and say goodbye."""

    body = {
        "name": "Priya",
        "avatar_id": get_avatar_id(),
        "system_prompt": system_prompt,
        "language": "en",
        "greeting": f"Hi {name}, I'm Priya. Welcome to your {role} interview. Shall we begin?",
        "max_session_length_minutes": 10,  # protects your free minutes
    }
    resp = requests.post(f"{API}/agents", headers=_headers(), json=body, timeout=TIMEOUT)
    if resp.status_code >= 400:
        raise RuntimeError(f"Beyond Presence refused to create the agent: {resp.text[:300]}")
    return resp.json()["id"]


def call_url(agent_id: str) -> str:
    return f"https://bey.chat/{agent_id}"


def render_video_call(agent_id: str, height: int = 560) -> None:
    """Show the live avatar. camera + microphone must be allowed for the call to work."""
    components.html(
        f"""<iframe src="{call_url(agent_id)}" width="100%" height="{height - 10}"
              frameborder="0" allowfullscreen allow="camera; microphone; fullscreen; autoplay"
              style="border:none;border-radius:16px;max-width:100%;"></iframe>""",
        height=height,
    )


def fetch_transcript(agent_id: str) -> list[dict]:
    """Find the latest call made with this agent and return its messages."""
    calls, cursor = [], None
    for _ in range(5):  # look through up to 250 recent calls
        params = {"limit": 50}
        if cursor:
            params["cursor"] = cursor
        resp = requests.get(f"{API}/calls", headers=_headers(), params=params, timeout=TIMEOUT)
        resp.raise_for_status()
        page = resp.json()
        calls += [c for c in page.get("data", []) if c.get("agent_id") == agent_id]
        if calls or not page.get("has_more"):
            break
        cursor = page.get("next_cursor")
    if not calls:
        return []
    latest = max(calls, key=lambda c: c.get("started_at") or "")
    resp = requests.get(f"{API}/calls/{latest['id']}/messages", headers=_headers(), timeout=TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    return data if isinstance(data, list) else data.get("data", [])


def delete_agent(agent_id: str) -> None:
    try:
        requests.delete(f"{API}/agents/{agent_id}", headers=_headers(), timeout=TIMEOUT)
    except requests.RequestException:
        pass  # not critical: the agent just stays in your dashboard
