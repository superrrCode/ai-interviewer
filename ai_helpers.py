"""The AI 'brain': everything that talks to Groq.

1. generate_questions()  -> reads the resume + role, writes personal questions
2. evaluate_interview()  -> scores each answer and builds the scorecard
3. evaluate_transcript() -> same scorecard, but from a video-call transcript

If no Groq key is set, a simple offline fallback keeps the app usable so a demo
never crashes. The scorecard says clearly when that fallback was used.
"""

import json
import re

from groq import Groq

import rubric

from utils import get_key, has_real_key

BANK = {q["question"]: q for q in json.loads((__import__("pathlib").Path(__file__).with_name("evals") / "question_bank.json").read_text())}
_EMBED = {}

# Tried in order. If Groq retires a model, the next one is used automatically.
FALLBACK_MODELS = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b", "openai/gpt-oss-20b"]

SCORECARD_SHAPE = """{
  "overall_score": <integer 0-100>,
  "resume_match": <integer 0-100, how well the resume fits the role>,
  "summary": "<2-3 sentence honest overall verdict>",
  "strengths": ["<short strength>", ...],
  "per_question": [
    {"question": "...", "answer": "...", "score": <integer 0-10>,
     "feedback": "<what was good or missing, 1-2 sentences>",
     "weak_point": "<the single biggest weakness, one sentence>",
     "better_answer_tip": "<how a strong candidate would answer, 1-2 sentences>"}
  ],
  "missing_skills": ["<skill the role expects but the resume lacks>", ...],
  "recommended_project": {"title": "...", "description": "<2 sentences>",
                           "skills_covered": ["...", "..."]}
}"""


def groq_available() -> bool:
    return has_real_key("GROQ_API_KEY")


def _models() -> list[str]:
    preferred = get_key("GROQ_MODEL", FALLBACK_MODELS[0])
    return [preferred] + [m for m in FALLBACK_MODELS if m != preferred]


def _chat_json(system: str, user: str, temperature: float = 0.4) -> dict:
    """Ask Groq for a JSON answer, trying the next model if one is unavailable."""
    client = Groq(api_key=get_key("GROQ_API_KEY"))
    last_error = None
    for model in _models():
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "system", "content": system},
                          {"role": "user", "content": user}],
                response_format={"type": "json_object"},
                temperature=temperature,
                max_completion_tokens=3000,
            )
            return _parse_json(resp.choices[0].message.content or "{}")
        except Exception as err:  # model retired / not found / bad JSON -> try next
            last_error = err
            msg = str(err).lower()
            if "api key" in msg or "401" in msg or "invalid_api_key" in msg:
                raise RuntimeError("Your Groq API key was rejected. Check GROQ_API_KEY.") from err
    raise RuntimeError(f"Groq request failed on every model: {last_error}")


def _parse_json(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if match:
            return json.loads(match.group(0))
        raise


# --------------------------------------------------------------------------
# 1. Questions
# --------------------------------------------------------------------------
def generate_questions(name: str, role: str, resume_text: str, count: int = 5) -> list[str]:
    if not groq_available():
        return _offline_questions(role, resume_text, count)

    system = (
        "You are Priya, a friendly but sharp technical interviewer at a top tech company. "
        "You read the candidate's resume before the interview and ask questions about THEIR "
        "real projects, tools and experience. Always reply in JSON."
    )
    user = f"""Candidate name: {name}
Role applied for: {role}

Resume:
\"\"\"{resume_text}\"\"\"

Write exactly {count} interview questions for this candidate.
- Question 1: a general question about the role ({role}) and why they fit it.
- Questions 2-{count}: each one about a SPECIFIC project, tool or experience named in the resume
  (mention it by name), probing how they built it, a challenge, or a decision they made.
- If the resume is thin, ask core {role} fundamentals instead.
- One sentence each, conversational, no numbering.

Return JSON: {{"questions": ["...", "..."]}}"""
    data = _chat_json(system, user, temperature=0.6)
    questions = [q.strip() for q in data.get("questions", []) if isinstance(q, str) and q.strip()]
    return questions[:count] or _offline_questions(role, resume_text, count)


# --------------------------------------------------------------------------
# 2. Scoring (text interview)
# --------------------------------------------------------------------------
def evaluate_interview(name: str, role: str, resume_text: str, qa_pairs: list[dict]) -> dict:
    if not groq_available():
        return _offline_scorecard(role, resume_text, qa_pairs)

    system = (
        "You are a strict but fair hiring panel. Score honestly: short or vague answers get "
        "low marks, specific answers with real detail get high marks. Always reply in JSON."
    )
    transcript = "\n\n".join(
        f"Q{i + 1}: {qa['question']}\nA{i + 1}: {qa['answer'] or '(no answer)'}"
        for i, qa in enumerate(qa_pairs)
    )
    user = f"""Candidate: {name}
Role: {role}

Resume:
\"\"\"{resume_text}\"\"\"

Interview:
{transcript}

Score every answer 0-10, give an overall score 0-100, judge how well the resume matches
the role (0-100), list skills the role usually needs that are missing from the resume,
and recommend ONE project the candidate should build next to close that gap.

Return JSON in exactly this shape:
{SCORECARD_SHAPE}"""
    card = _clean_scorecard(_chat_json(system, user, temperature=0.2), qa_pairs)
    return apply_rubric(card, qa_pairs)


def _judge(system: str, user: str) -> dict:
    return _chat_json(system, user, temperature=0.0)


def apply_rubric(card: dict, qa_pairs: list[dict], judge=None) -> dict:
    """Replace the panel's holistic per-answer numbers with rubric scores.

    Each answer is graded per criterion; a level only counts if the model quotes the part
    of the answer that earns it, and the 0-10 and 0-100 totals are computed here, not by
    the model. If a grading call fails, that answer keeps the panel's number and is flagged.
    """
    judge = judge or _judge
    by_q = {qa["question"]: qa for qa in qa_pairs}
    for item in card["per_question"]:
        qa = by_q.get(item["question"], item)
        bank = BANK.get(item["question"])
        try:
            s = rubric.llm_score(item["question"], qa.get("answer") or "", bank["key_points"] if bank else [], judge)
            item.update(score=round(s.score), criteria=s.criteria, flags=s.flags, scored_by="rubric")
            if s.feedback:
                item["feedback"] = s.feedback
        except Exception as err:  # keep the scorecard usable
            item.update(flags=[f"rubric grading failed ({type(err).__name__}); panel score kept"], scored_by="panel")
    if card["per_question"]:
        card["overall_score"] = round(sum(q["score"] for q in card["per_question"]) * 10 / len(card["per_question"]))
    return card


# --------------------------------------------------------------------------
# 3. Scoring (video interview transcript)
# --------------------------------------------------------------------------
def evaluate_transcript(name: str, role: str, resume_text: str, messages: list[dict]) -> dict:
    """messages: [{"sender": "ai"|"user", "message": "..."}] from Beyond Presence."""
    lines = [f"{'Interviewer' if m.get('sender') != 'user' else 'Candidate'}: {m.get('message', '')}"
             for m in messages]
    if not groq_available():
        pairs = _pair_up(messages)
        return _offline_scorecard(role, resume_text, pairs)

    system = "You are a strict but fair hiring panel. Always reply in JSON."
    user = f"""Candidate: {name}
Role: {role}

Resume:
\"\"\"{resume_text}\"\"\"

Video interview transcript (speech-to-text, may have small errors):
{chr(10).join(lines)}

Pull out each real interview question the interviewer asked and the candidate's answer,
then score exactly as a hiring panel would.

Return JSON in exactly this shape:
{SCORECARD_SHAPE}"""
    pairs = _pair_up(messages)
    card = _clean_scorecard(_chat_json(system, user, temperature=0.2), pairs)
    return apply_rubric(card, pairs)


def _pair_up(messages: list[dict]) -> list[dict]:
    pairs, current_q = [], None
    for m in messages:
        if m.get("sender") != "user":
            current_q = m.get("message", "")
        elif current_q:
            pairs.append({"question": current_q, "answer": m.get("message", "")})
            current_q = None
    return pairs


def _clean_scorecard(card: dict, qa_pairs: list[dict]) -> dict:
    """Make sure every field exists and numbers are in range, whatever the model returned."""
    def clamp(v, lo, hi, default):
        try:
            return max(lo, min(hi, int(round(float(v)))))
        except (TypeError, ValueError):
            return default

    per_q = card.get("per_question") or []
    if not per_q and qa_pairs:
        per_q = [{"question": qa["question"], "answer": qa["answer"], "score": 0,
                  "feedback": "", "weak_point": "", "better_answer_tip": ""} for qa in qa_pairs]
    for item in per_q:
        item["score"] = clamp(item.get("score"), 0, 10, 0)
        for k in ("question", "answer", "feedback", "weak_point", "better_answer_tip"):
            item[k] = str(item.get(k) or "")

    project = card.get("recommended_project") or {}
    return {
        "overall_score": clamp(card.get("overall_score"), 0, 100,
                               round(sum(q["score"] for q in per_q) * 10 / max(len(per_q), 1))),
        "resume_match": clamp(card.get("resume_match"), 0, 100, 0),
        "summary": str(card.get("summary") or ""),
        "strengths": [str(s) for s in (card.get("strengths") or [])][:6],
        "per_question": per_q,
        "missing_skills": [str(s) for s in (card.get("missing_skills") or [])][:8],
        "recommended_project": {
            "title": str(project.get("title") or ""),
            "description": str(project.get("description") or ""),
            "skills_covered": [str(s) for s in (project.get("skills_covered") or [])][:6],
        },
        "offline": False,
    }


# --------------------------------------------------------------------------
# Offline fallback (no Groq key) so a demo never breaks
# --------------------------------------------------------------------------
ROLE_SKILLS = {
    "ai": ["Python", "LLMs", "Prompt engineering", "RAG", "Vector databases", "APIs",
           "Machine learning", "PyTorch", "Model deployment", "Evaluation"],
    "data": ["Python", "SQL", "Pandas", "Statistics", "Data visualization", "Machine learning"],
    "web": ["HTML", "CSS", "JavaScript", "React", "APIs", "Git", "Databases"],
    "backend": ["Python", "APIs", "SQL", "Docker", "Git", "System design", "Testing"],
}


def _skills_for(role: str) -> list[str]:
    r = role.lower()
    if any(w in r for w in ("ai", "ml", "machine", "genai", "llm", "agent")):
        return ROLE_SKILLS["ai"]
    if "data" in r:
        return ROLE_SKILLS["data"]
    if any(w in r for w in ("web", "front", "full")):
        return ROLE_SKILLS["web"]
    return ROLE_SKILLS["backend"]


def _offline_questions(role: str, resume_text: str, count: int) -> list[str]:
    if _skills_for(role) is ROLE_SKILLS["ai"]:
        return list(BANK)[:count]  # reference answers exist, so these can be scored offline
    questions = [f"Tell me about yourself and why you are a good fit for the {role} role."]
    projects = re.findall(r"(?m)^[ \t]*([A-Z][\w\- \t]{2,40}?(?:App|System|Bot|Chatbot|Platform|Tracker|Website))\b",
                          resume_text or "")
    for p in dict.fromkeys(projects):
        questions.append(f"Walk me through your {p.strip()}: how did you build it and what was hardest?")
    questions += [
        f"Which {role} skill are you strongest in, and how have you used it in a real project?",
        "Tell me about a bug or problem you got stuck on and how you solved it.",
        "How do you keep learning new tools in this field?",
        "Where do you see yourself in two years?",
    ]
    return questions[:count]


def _embedder():
    if "fn" not in _EMBED:
        try:
            from fastembed import TextEmbedding
            model = TextEmbedding("BAAI/bge-small-en-v1.5")
            _EMBED["fn"] = lambda texts: [v.tolist() for v in model.embed(list(texts))]
        except Exception:  # fastembed not installed: offline scoring is unavailable
            _EMBED["fn"] = None
    return _EMBED["fn"]


def _offline_scorecard(role: str, resume_text: str, qa_pairs: list[dict]) -> dict:
    """No API key. Questions from the question bank are scored with the reference rubric;
    other questions are left unscored rather than scored by length."""
    per_q, embed = [], _embedder()
    for qa in qa_pairs:
        bank, answer = BANK.get(qa["question"]), qa.get("answer") or ""
        item = {"question": qa["question"], "answer": answer, "weak_point": "",
                "better_answer_tip": "Cover the key points, then give one concrete example or result."}
        if bank and embed:
            s = rubric.reference_score(answer, bank["key_points"], bank["misconceptions"], embed)
            item.update(score=round(s.score), criteria=s.criteria, flags=s.flags, scored_by="reference",
                        feedback=s.feedback or "No key points covered.",
                        weak_point=("Missing: " + s.missing[0]) if s.missing else "")
        else:
            item.update(score=0, scored_by="none",
                        feedback="Not scored offline: there is no reference answer for this question. "
                                 "Add a Groq key for rubric grading.")
        per_q.append(item)
    scored = [q for q in per_q if q["scored_by"] != "none"]
    resume_l = (resume_text or "").lower()
    skills = _skills_for(role)
    have = [s for s in skills if s.lower() in resume_l]
    missing = [s for s in skills if s.lower() not in resume_l]
    overall = round(sum(q["score"] for q in scored) * 10 / max(len(scored), 1))
    return {
        "overall_score": overall,
        "resume_match": round(100 * len(have) / max(len(skills), 1)),
        "summary": f"Offline rubric scoring of {len(scored)} of {len(per_q)} answers (no Groq key found). Questions without a reference answer are not scored.",
        "strengths": have[:4] or ["Completed the interview"],
        "per_question": per_q,
        "missing_skills": missing[:6],
        "recommended_project": {
            "title": f"End-to-end {role} portfolio project",
            "description": "Build and deploy one project that uses the missing skills above, with a live link.",
            "skills_covered": missing[:4],
        },
        "offline": True,
    }
