# AI Interviewer 🎙️

Practise job interviews with **Priya**, an AI interviewer who reads your resume. Answer by
**text** or face-to-face with a **live video avatar**, then get a **scorecard** with your score,
resume–role match, answer-by-answer feedback, missing skills and the project to build next.

**Stack:** Python · Streamlit · Groq LLM · Beyond Presence (video avatar) · SQLite auth

**Code:** https://github.com/superrrCode/ai-interviewer · **Live demo:** add your Streamlit link here after deploying (click **Try Demo**, no login needed)

---

## Screenshots

![Landing page](docs/interviewer-home.png)

| Interview chat | Scorecard |
| --- | --- |
| ![Chat with the interviewer](docs/interviewer-chat.png) | ![Scorecard](docs/interviewer-scorecard.png) |

These were taken in the no-key demo mode with a made-up resume, so the score comes from the offline fallback, not from a model.

## Flow

```mermaid
flowchart LR
  A[Name and role] --> B[Resume PDF] --> C[5 questions]
  C --> D{Text or video}
  D --> E[Scorecard and skill gaps]
```

## 1. Run it on your computer

You need **Python 3.12** and **VS Code**.

**Mac / Linux**
```bash
cd ai-interviewer
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then paste your keys into .env
streamlit run app.py
```

**Windows (PowerShell)**
```powershell
cd ai-interviewer
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env        # then paste your keys into .env
streamlit run app.py
```

The app opens at http://localhost:8501. **The one command to remember: `streamlit run app.py`.**

> No keys yet? It still runs, using a simple offline fallback, so you can see every screen.
> Add keys for real AI questions and the video avatar.

## 2. Get the two free API keys

| Key | Where | Steps |
|-----|-------|-------|
| `GROQ_API_KEY` | https://console.groq.com | Sign up → **API Keys** → **Create API Key** → copy |
| `BEY_API_KEY` | https://app.bey.dev | Sign up → left menu **API Keys** → **Create API Key** → copy right away (shown once) |

Paste both into `.env`. Beyond Presence's free plan includes limited video minutes, so the app
caps each video interview at 10 minutes and deletes the temporary agent afterwards.
**Text mode only uses Groq, which has a free tier.**

## 3. Deploy for free (live link)

1. **Check `.gitignore`:** `.env` and `.streamlit/secrets.toml` must be listed (they are).
2. Fork or clone this repo: `git clone https://github.com/superrrCode/ai-interviewer.git`
3. Go to https://share.streamlit.io → sign in with GitHub → **Create app** →
   **Deploy a public app from GitHub**.
4. Repository: your repo · Branch: `main` · Main file: `app.py` · App URL: pick a name.
5. **Advanced settings** → Python version **3.12** → **Secrets**: paste the contents of
   `.streamlit/secrets.toml.example` with your real keys.
6. **Deploy**. In a minute or two you get your live link.

> Note: on Streamlit Community Cloud the SQLite user database resets whenever the app restarts.
> That's fine for a portfolio demo (and why **Try Demo** exists). For permanent accounts,
> move users to a hosted database such as Supabase.

## 4. Project structure

```
ai-interviewer/
├── app.py             # entry point: decides which page to show
├── landing.py         # landing page
├── auth.py            # sign-up, login (hashed passwords), Try Demo
├── interview.py       # dashboard: chat with Priya, video step, scorecard
├── ai_helpers.py      # Groq: questions, scoring, transcript scoring, offline fallback
├── avatar.py          # Beyond Presence: create agent, embed call, transcript, delete
├── utils.py           # keys, PDF reading, shared CSS
├── assets/            # Priya + user avatars
├── prd.md             # product requirement document + flowchart
├── requirements.txt
├── .env.example
└── .streamlit/config.toml, secrets.toml.example
```

## 5. How it works

1. **Name → role → resume.** `interview.py` runs a small state machine stored in
   `st.session_state` (`name → role → resume → mode → text|video → done`).
2. **Reading the resume.** `utils.extract_resume_text()` uses `pypdf` to pull text from the PDF.
3. **Writing questions.** `ai_helpers.generate_questions()` sends the role + resume to Groq with
   a prompt that says: Q1 about the role, Q2–5 about named projects in the resume. Groq returns
   JSON (`response_format={"type": "json_object"}`), so the app can read it reliably.
4. **Text interview.** Priya asks one question at a time. Each message shows "typing…" and then
   streams word by word with `st.write_stream`.
5. **Video interview.** `avatar.create_interview_agent()` calls `POST /v1/agents` on Beyond
   Presence with a system prompt containing this candidate's questions, then embeds
   `https://bey.chat/<agent_id>` in an iframe. After the call, `fetch_transcript()` finds the call
   (`GET /v1/calls`) and downloads its messages (`GET /v1/calls/{id}/messages`).
6. **Scoring.** `evaluate_interview()` / `evaluate_transcript()` ask Groq for a fixed JSON
   scorecard. `_clean_scorecard()` then validates it: every field exists, scores are clamped
   to 0–10 and 0–100, so a slightly wrong model reply can't break the page.
7. **Keys.** `utils.get_key()` reads `.env` locally and `st.secrets` on Streamlit Cloud.
   Keys never appear in code and `.gitignore` keeps them off GitHub.
8. **Auth.** `auth.py` stores users in SQLite. Passwords get a random salt and are hashed with
   PBKDF2-SHA256 (200,000 rounds); login compares hashes with `hmac.compare_digest`.

## 6. Design decisions

- **Reliable structured output.** LLMs sometimes wrap JSON in extra text or return out-of-range
  numbers. The app uses Groq JSON mode, a fallback parser, and `_clean_scorecard()` to validate
  and clamp every field, so a messy model reply can't break the page.
- **Surviving model retirements.** Groq retires models over time. `_chat_json()` tries a list of
  models in order and falls back automatically.
- **No clicks trapped in iframes.** Every button is a native Streamlit button and the landing
  page is plain HTML in the page, so navigation always works.
- **Works with no keys.** An offline fallback writes generic questions and scores by answer
  depth, clearly labelled, so a demo never crashes.
- **Tidy video sessions.** Each video interview gets a one-time Beyond Presence agent, capped at
  10 minutes and deleted after scoring.

## 7. Roadmap

- Store scorecards per user and show progress over time
- Move accounts to a hosted database (Postgres / Supabase)
- Rate limiting and caching of question generation per resume
