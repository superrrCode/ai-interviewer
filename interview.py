"""The dashboard: a chat with Priya that runs the whole interview.

Stages, in order (stored in st.session_state.iv["stage"]):
  name -> role -> resume -> mode -> (text | video) -> done

Every message Priya sends is shown with a short "typing…" pause and then
types itself out, like WhatsApp.
"""

import html
import time

import streamlit as st

import ai_helpers
import avatar
from auth import current_user, go, logout
from utils import PRIYA_AVATAR, USER_AVATAR, extract_resume_text, logo_html, svg_data_uri

NUM_QUESTIONS = 5


# ------------------------------------------------------------------ state
def _state() -> dict:
    if "iv" not in st.session_state:
        st.session_state.iv = {
            "stage": "name", "messages": [], "name": "", "role": "", "resume_text": "",
            "questions": [], "answers": [], "q_index": 0, "scorecard": None,
            "agent_id": None, "mode": None, "error": None,
        }
        _say("Hi, I'm **Priya**, your AI interviewer. 👋 Before we begin, what's your name?")
    return st.session_state.iv


def _say(text: str) -> None:
    st.session_state.iv["messages"].append({"role": "assistant", "content": text, "streamed": False})


def _user_said(text: str) -> None:
    st.session_state.iv["messages"].append({"role": "user", "content": text, "streamed": True})


def _reset_interview() -> None:
    iv = st.session_state.get("iv")
    if iv and iv.get("agent_id"):
        avatar.delete_agent(iv["agent_id"])
    st.session_state.pop("iv", None)


# ------------------------------------------------------------------ chat rendering
def _typewriter(text: str):
    for word in text.split(" "):
        yield word + " "
        time.sleep(0.025)


def _render_messages(iv: dict) -> None:
    for msg in iv["messages"]:
        is_ai = msg["role"] == "assistant"
        with st.chat_message(msg["role"], avatar=PRIYA_AVATAR if is_ai else USER_AVATAR):
            # invisible tag the CSS uses to draw left (Priya) / right (you) bubbles
            st.markdown(f'<span class="bubble-tag {"ai" if is_ai else "me"}"></span>',
                        unsafe_allow_html=True)
            if is_ai and not msg["streamed"]:
                slot = st.empty()
                slot.markdown('<span class="typing"><i></i><i></i><i></i>&nbsp; Priya is typing</span>',
                              unsafe_allow_html=True)
                time.sleep(0.7)
                slot.write_stream(_typewriter(msg["content"]))
                msg["streamed"] = True
            else:
                st.markdown(msg["content"])


def _chat_header(iv: dict) -> None:
    mode = {"text": "Text interview", "video": "Video interview"}.get(iv.get("mode"), "Interview setup")
    st.markdown(
        f"""<div class="chat-head">
              <img src="{svg_data_uri(PRIYA_AVATAR)}"/>
              <div style="flex:1"><div class="who">Priya · AI Interviewer</div>
                <div class="status">Online</div></div>
              <span class="pill">{mode}</span></div>""",
        unsafe_allow_html=True,
    )


# ------------------------------------------------------------------ stage handlers
def _handle_name(text: str, iv: dict) -> None:
    iv["name"] = text.strip().split("\n")[0][:60]
    _say(f"Nice to meet you, **{iv['name']}**! Which role are you applying for? "
         "(for example: AI Engineer, Data Analyst, Web Developer)")
    iv["stage"] = "role"


def _handle_role(text: str, iv: dict) -> None:
    iv["role"] = text.strip()[:80]
    _say(f"Great, **{iv['role']}** it is. Questions for that role are different from other roles, "
         "so I'll tailor them to you. Please upload your resume as a **PDF** below.")
    iv["stage"] = "resume"


def _handle_answer(text: str, iv: dict) -> None:
    iv["answers"].append(text.strip())
    iv["q_index"] += 1
    if iv["q_index"] < len(iv["questions"]):
        n = iv["q_index"] + 1
        lead = "Thanks." if len(text.split()) < 15 else "Thanks, that's helpful."
        _say(f"{lead}\n\n**Question {n} of {len(iv['questions'])}:** {iv['questions'][iv['q_index']]}")
    else:
        _say("That was the last question. Thank you! Give me a moment to review your answers…")
        iv["stage"] = "scoring"


def _resume_step(iv: dict) -> None:
    file = st.file_uploader("Upload your resume (PDF)", type=["pdf"], key="resume_upload")
    if st.button("Continue →", type="primary", disabled=file is None, width="stretch"):
        try:
            text = extract_resume_text(file)
        except Exception:
            st.error("I couldn't read that PDF. Please export your resume as a normal PDF and try again.")
            return
        if len(text) < 80:
            st.warning("This PDF has almost no readable text (it may be a scanned image). "
                       "Questions will be more general.")
        iv["resume_text"] = text
        _user_said(f"📎 Uploaded **{file.name}**")
        with st.spinner("Priya is reading your resume and preparing your questions…"):
            try:
                iv["questions"] = ai_helpers.generate_questions(iv["name"], iv["role"], text, NUM_QUESTIONS)
            except Exception as err:
                st.error(str(err))
                return
        _say(f"Thanks, {iv['name']}! I've read your resume and prepared **{len(iv['questions'])} questions** "
             "just for you. How would you like to take the interview: face-to-face on **video**, "
             "or by **typing**?")
        iv["stage"] = "mode"
        st.rerun()


def _mode_step(iv: dict) -> None:
    video_ok = avatar.bey_available()
    a, b = st.columns(2)
    if a.button("🎥  Video interview", type="primary", width="stretch", disabled=not video_ok):
        _user_said("I'd like the **video** interview.")
        iv["mode"], iv["stage"] = "video", "video"
        st.rerun()
    if b.button("💬  Text interview", width="stretch"):
        _user_said("I'll take the **text** interview.")
        iv["mode"], iv["stage"] = "text", "text"
        _say(f"Perfect. Answer in your own words, as you would in a real interview.\n\n"
             f"**Question 1 of {len(iv['questions'])}:** {iv['questions'][0]}")
        st.rerun()
    if not video_ok:
        st.caption("Video mode needs a Beyond Presence key (BEY_API_KEY). Text mode works now.")


def _video_step(iv: dict) -> None:
    if not iv["agent_id"]:
        with st.spinner("Setting up your video interviewer…"):
            try:
                iv["agent_id"] = avatar.create_interview_agent(
                    iv["name"], iv["role"], iv["resume_text"], iv["questions"])
            except Exception as err:
                st.error(f"Couldn't start the video interview: {err}")
                if st.button("Switch to text interview instead"):
                    iv["mode"], iv["stage"] = "text", "text"
                    _say(f"No problem, let's do it by text.\n\n**Question 1 of {len(iv['questions'])}:** "
                         f"{iv['questions'][0]}")
                    st.rerun()
                return
        _say("Your video interview is ready. Click the call window, **allow camera and microphone**, "
             "and talk to me as you would in a real interview. When we're done, end the call and click "
             "**End interview & get my score**.")
        st.rerun()

    avatar.render_video_call(iv["agent_id"])
    c1, c2 = st.columns(2)
    c1.link_button("Open call in a new tab ↗", avatar.call_url(iv["agent_id"]), width="stretch")
    if c2.button("End interview & get my score", type="primary", width="stretch"):
        with st.spinner("Collecting the transcript and scoring your answers…"):
            transcript = []
            for _ in range(3):  # the transcript can take a few seconds to appear
                try:
                    transcript = avatar.fetch_transcript(iv["agent_id"])
                except Exception as err:
                    st.error(f"Couldn't fetch the transcript: {err}")
                    return
                if any(m.get("sender") == "user" for m in transcript):
                    break
                time.sleep(3)
            if not any(m.get("sender") == "user" for m in transcript):
                st.warning("I couldn't find your answers yet. Make sure you spoke during the call and ended it, "
                           "wait a few seconds, then click the button again.")
                return
            try:
                iv["scorecard"] = ai_helpers.evaluate_transcript(
                    iv["name"], iv["role"], iv["resume_text"], transcript)
            except Exception as err:
                st.error(str(err))
                return
        avatar.delete_agent(iv["agent_id"])
        iv["agent_id"] = None
        _say("Thank you for the interview! Your scorecard is ready below. 👇")
        iv["stage"] = "done"
        st.rerun()


def _scoring_step(iv: dict) -> None:
    pairs = [{"question": q, "answer": a} for q, a in zip(iv["questions"], iv["answers"])]
    with st.spinner("Scoring every answer…"):
        try:
            iv["scorecard"] = ai_helpers.evaluate_interview(iv["name"], iv["role"], iv["resume_text"], pairs)
        except Exception as err:
            st.error(str(err))
            if st.button("Try scoring again", type="primary"):
                st.rerun()
            return
    _say("Your scorecard is ready below. 👇")
    iv["stage"] = "done"
    st.rerun()


# ------------------------------------------------------------------ scorecard
def _pills(items: list[str], cls: str = "") -> str:
    return "".join(f'<span class="pill {cls}">{html.escape(i)}</span>' for i in items) or '<span class="muted">-</span>'


def _report_markdown(iv: dict, card: dict) -> str:
    lines = [f"# Interview scorecard: {iv['name']} · {iv['role']}", "",
             f"**Overall score:** {card['overall_score']}/100  ",
             f"**Resume–role match:** {card['resume_match']}%", "", card["summary"], "",
             "## Answers"]
    for i, q in enumerate(card["per_question"], 1):
        lines += [f"### Q{i} ({q['score']}/10): {q['question']}", f"**Your answer:** {q['answer']}", "",
                  f"**Feedback:** {q['feedback']}  ", f"**Weak point:** {q['weak_point']}  ",
                  f"**Stronger answer:** {q['better_answer_tip']}", ""]
    lines += ["## Missing skills", ", ".join(card["missing_skills"]) or "-", "",
              "## Build next", f"**{card['recommended_project']['title']}**: "
              f"{card['recommended_project']['description']}"]
    return "\n".join(lines)


def _render_scorecard(iv: dict) -> None:
    card = iv["scorecard"]
    st.markdown("### 📊 Your scorecard")
    if card.get("offline"):
        st.info("This score was made by the offline fallback because no Groq key was found. "
                "Add GROQ_API_KEY for real AI feedback.")

    c1, c2, c3 = st.columns(3)
    c1.markdown(f'<div class="card"><div class="muted">Overall score</div>'
                f'<div class="big-score">{card["overall_score"]}<span style="font-size:1.1rem;color:#64748B">/100</span></div></div>',
                unsafe_allow_html=True)
    c2.markdown(f'<div class="card"><div class="muted">Resume ↔ role match</div>'
                f'<div class="big-score">{card["resume_match"]}%</div></div>', unsafe_allow_html=True)
    c3.markdown(f'<div class="card"><div class="muted">Questions answered</div>'
                f'<div class="big-score">{len(card["per_question"])}</div></div>', unsafe_allow_html=True)

    if card["summary"]:
        st.markdown(f'<div class="card" style="margin-top:1rem">{html.escape(card["summary"])}'
                    f'<div style="margin-top:.7rem"><b>Strengths:</b> {_pills(card["strengths"], "green")}</div></div>',
                    unsafe_allow_html=True)

    st.markdown("#### Answer-by-answer feedback")
    for i, q in enumerate(card["per_question"], 1):
        with st.expander(f"Q{i} · {q['score']}/10 · {q['question'][:90]}"):
            st.progress(q["score"] / 10)
            st.markdown(f"**Your answer:** {q['answer'] or '_(no answer)_'}")
            if q["feedback"]:
                st.markdown(f"**Feedback:** {q['feedback']}")
            if q["weak_point"]:
                st.markdown(f"**What was weak:** {q['weak_point']}")
            if q["better_answer_tip"]:
                st.markdown(f"**A stronger answer would…** {q['better_answer_tip']}")

    left, right = st.columns(2)
    left.markdown(f'<div class="card"><b>Skills missing from your resume for this role</b>'
                  f'<div style="margin-top:.6rem">{_pills(card["missing_skills"], "red")}</div></div>',
                  unsafe_allow_html=True)
    proj = card["recommended_project"]
    right.markdown(f'<div class="card"><b>🛠️ Build this next:</b> {html.escape(proj["title"])}'
                   f'<p class="muted" style="margin:.4rem 0">{html.escape(proj["description"])}</p>'
                   f'{_pills(proj["skills_covered"])}</div>', unsafe_allow_html=True)

    st.write("")
    a, b = st.columns(2)
    a.download_button("⬇️ Download scorecard (.md)", _report_markdown(iv, card),
                      file_name="interview_scorecard.md", width="stretch")
    if b.button("Start a new interview", type="primary", width="stretch"):
        _reset_interview()
        st.rerun()


# ------------------------------------------------------------------ page
def _top_bar() -> None:
    user = current_user() or {}
    left, mid, r1, r2 = st.columns([3, 2.4, 1.3, 1])
    left.markdown(logo_html(), unsafe_allow_html=True)
    who = "Guest (demo mode)" if user.get("demo") else (user.get("email") or "")
    mid.markdown(f"<div class='muted' style='text-align:right;padding-top:.5rem'>👤 {html.escape(who)}</div>",
                 unsafe_allow_html=True)
    if r1.button("New interview", width="stretch"):
        _reset_interview()
        st.rerun()
    if r2.button("Log out" if not user.get("demo") else "Exit", width="stretch"):
        _reset_interview()
        logout()
        st.rerun()


def render_dashboard() -> None:
    if not current_user():
        go("landing")
        st.rerun()

    _top_bar()
    iv = _state()

    if not ai_helpers.groq_available():
        st.caption("⚠️ No Groq key found: running on the offline fallback. Add GROQ_API_KEY for real AI questions.")

    _, center, _ = st.columns([0.5, 3, 0.5])
    with center:
        with st.container(border=True):
            _chat_header(iv)
            _render_messages(iv)

            stage = iv["stage"]
            if stage == "resume":
                _resume_step(iv)
            elif stage == "mode":
                _mode_step(iv)
            elif stage == "video":
                _video_step(iv)
            elif stage == "scoring":
                _scoring_step(iv)

    if iv["stage"] == "done" and iv["scorecard"]:
        _render_scorecard(iv)

    placeholders = {"name": "Type your name…", "role": "Type the role you're applying for…",
                    "text": "Type your answer…"}
    if iv["stage"] in placeholders:
        text = st.chat_input(placeholders[iv["stage"]])
        if text and text.strip():
            _user_said(text.strip())
            {"name": _handle_name, "role": _handle_role, "text": _handle_answer}[iv["stage"]](text, iv)
            st.rerun()
