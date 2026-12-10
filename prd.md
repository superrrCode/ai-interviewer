# Product Requirement Document: AI Interviewer

## 1. Summary
AI Interviewer is a web app where a candidate uploads their resume, picks a target role, and is
interviewed by **Priya**, an AI interviewer, either by **text chat** or through a **live talking
video avatar**. Questions are generated from the candidate's own resume. At the end, the
candidate gets a **scorecard**: an overall score, a resume–role match, answer-by-answer
feedback, missing skills, and one recommended project to build next.

## 2. Target users
- Students and freshers preparing for placements and first jobs
- Recruiters / HR who open the live link to evaluate the project (they use **Try Demo**)

## 3. Skills this project demonstrates (from job descriptions)
| Skill   | Where it shows up |
|---------|-------------------|
| Python  | The whole app |
| LLM     | Groq LLM reads the resume, writes questions, scores answers |
| Chatbot | The text interview with Priya |
| API     | Groq API (brain) + Beyond Presence REST API (video avatar) |
| Auth    | Real sign-up / login with hashed passwords |
| Deployment | Streamlit Community Cloud, live public link |

## 4. User flow
```mermaid
flowchart TD
    A[Landing page] -->|Try Demo| D[Dashboard: chat with Priya]
    A -->|Log in / Sign up| L[Auth page] --> D
    D --> N[Enter name] --> R[Enter role] --> U[Upload resume PDF]
    U --> G[Groq reads resume and writes 5 personal questions]
    G --> M{Video or text?}
    M -->|Text| T[Priya asks one question at a time in chat]
    M -->|Video| V[Beyond Presence avatar asks the questions live]
    V --> X[Fetch call transcript]
    T --> S[Groq scores every answer]
    X --> S
    S --> C[Scorecard: score, match %, feedback, missing skills, next project]
```

## 5. Pages
### 5.1 Landing page (`landing.py`)
Header (logo, Log in, Try Demo / Go to dashboard), hero with live chat preview, feature strip,
"why prep feels stuck" problem section, 3-step how-it-works, feature grid, scorecard preview,
traditional-vs-AI comparison, final call to action, footer. Blue-and-white theme.

### 5.2 Login & sign-up (`auth.py`)
- Sign up: full name, email, password (min 8 chars).
- Passwords salted + hashed (PBKDF2-SHA256, 200k rounds); stored in SQLite `data/users.db`.
- Wrong credentials show "The email or password is incorrect."
- **Try Demo** button on landing and auth pages goes straight to the dashboard with no account.

### 5.3 Dashboard (`interview.py`)
- One centred chat window. Priya (with avatar) on the left, the user on the right.
- Every Priya message shows "Priya is typing…" first, then types out word by word.
- Steps: name → role → resume upload → choose video or text → interview → scorecard.
- Top bar: who is logged in, New interview, Log out / Exit.
- Scorecard: overall /100, resume–role match %, summary + strengths, expandable feedback per
  question (score, your answer, what was weak, stronger answer tip), missing skills, next
  project, download as Markdown, start again.

## 6. Files
| File | Purpose |
|------|---------|
| `app.py` | Entry point; picks which page to show |
| `landing.py` | Landing page |
| `auth.py` | Sign-up, login, logout, Try Demo, user database |
| `interview.py` | Dashboard: chat flow, video step, scorecard |
| `ai_helpers.py` | Groq calls: questions, scoring, transcript scoring; offline fallback |
| `avatar.py` | Beyond Presence: create agent, embed call, fetch transcript, delete agent |
| `utils.py` | Reads keys, reads PDF, shared CSS |
| `assets/` | Priya and user avatar images |
| `.streamlit/config.toml` | Blue-and-white theme |
| `.env.example` / `.streamlit/secrets.toml.example` | Key templates |
| `requirements.txt` | Packages |

## 7. API keys
| Key | From | Used in |
|-----|------|---------|
| `GROQ_API_KEY` | console.groq.com → API Keys | `ai_helpers.py` |
| `BEY_API_KEY` | app.bey.dev → API Keys | `avatar.py` |
| `GROQ_MODEL` (optional) | default `llama-3.3-70b-versatile` | `ai_helpers.py` |
| `BEY_AVATAR_ID` (optional) | Beyond Presence dashboard | `avatar.py` |

Keys are read by `utils.get_key()` from `.env` locally or `st.secrets` on Streamlit Cloud.
They are never written in code and never pushed to GitHub (`.gitignore`).

## 8. Libraries
`streamlit` (UI), `groq` (LLM), `pypdf` (read resume), `python-dotenv` (read .env),
`requests` (Beyond Presence REST API).

## 9. Non-functional requirements
- Works with no keys at all (offline fallback) so a demo never crashes.
- If a Groq model is retired, automatically fall back to the next model.
- Video agents are created per interview and deleted after scoring; sessions capped at 10 min.
- All buttons are native Streamlit buttons (no clicks trapped inside iframes).
