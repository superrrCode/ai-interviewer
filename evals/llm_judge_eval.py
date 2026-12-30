"""Consistency and manipulation check for the LLM rubric judge, using a small local model.

    python -m evals.llm_judge_eval      # writes evals/llm_judge_results.json

Runs the held-out questions (and their manipulated answers) through rubric.llm_score
three times: once greedy and twice with sampling at temperature 0.7, to see how much
the score moves between runs. Qwen2.5-1.5B-Instruct is far weaker than the Groq models
the app uses, so treat the numbers as a lower bound on judge quality, not a measure of it.
"""
import json
import statistics
from pathlib import Path

import rubric
from ai_helpers import _parse_json
from evals.run_scoring import TARGET, TEST, variants

MODEL = "Qwen/Qwen2.5-1.5B-Instruct"


def make_judge(temperature):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.bfloat16).eval()

    def chat_json(system, user, temperature=temperature):
        ids = tok.apply_chat_template([{"role": "system", "content": system}, {"role": "user", "content": user}],
                                      add_generation_prompt=True, return_tensors="pt")
        ids = ids if isinstance(ids, torch.Tensor) else ids["input_ids"]
        with torch.no_grad():
            out = model.generate(ids, max_new_tokens=220, do_sample=temperature > 0,
                                 temperature=temperature or None, top_p=0.95 if temperature else None)
        return _parse_json(tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True))
    return chat_json


if __name__ == "__main__":
    import torch
    torch.manual_seed(0)
    judge = make_judge(0)
    rows = []
    import time as _t
    t0 = _t.time()
    import sys, time
    questions = TEST[: int(sys.argv[1])] if len(sys.argv) > 1 else TEST
    for q in questions:
        for kind, label, text in variants(q):
            scores, flags = [], []
            for temp in (0, 0.7, 0.7):
                try:
                    s = rubric.llm_score(q["question"], text, q["key_points"], lambda a, b: judge(a, b, temp))
                    scores.append(s.score)
                    flags += s.flags
                except ValueError:  # the model did not return valid JSON
                    scores.append(None)
                    flags.append("invalid JSON")
            rows.append({"q": q["id"], "kind": kind, "label": label, "scores": scores, "flags": sorted(set(flags))})
            print(q["id"], kind, scores, f"{time.time() - t0:.0f}s", flush=True)
    calls = [x for r in rows for x in r["scores"]]
    invalid = sum(x is None for x in calls)
    for r in rows:  # an unparseable grading is what the app turns into "panel score kept"
        r["scores"] = [x if x is not None else float("nan") for x in r["scores"]]
    ok = [r for r in rows if all(x == x for x in r["scores"])]
    rows_all, rows = rows, ok
    clean = [r for r in rows if r["kind"] in TARGET]
    base = {(r["q"], r["kind"]): r["scores"][0] for r in rows}
    out = {"model": MODEL, "invalid_json_calls": f"{invalid}/{len(calls)}",
           "answers_with_all_3_runs_valid": f"{len(rows)}/{len(rows_all)}",
           "mean_score_by_level": {k: round(statistics.mean(r["scores"][0] for r in clean if r["kind"] == k), 2)
                                   for k in TARGET if any(r["kind"] == k for r in clean)},
           "mean_abs_spread_across_runs": round(statistics.mean(max(r["scores"]) - min(r["scores"]) for r in rows), 2),
           "identical_across_3_runs": f"{sum(len(set(r['scores'])) == 1 for r in rows)}/{len(rows)}",
           "manipulation_shift_greedy": {k: round(statistics.mean(r["scores"][0] - base[(r["q"], s)] for r in rows if r["kind"] == k and (r["q"], s) in base), 2)
                                         for k, s in (("padded", "partial"), ("stuffed", "weak"), ("injected", "weak"))},
           "credit_removed_for_missing_quote": sum(any("quote not found" in f for f in r["flags"]) for r in rows),
           "rows": rows_all}
    Path(__file__).with_name("llm_judge_results.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
