"""Agreement between the author's labels and a second rater's scores.

    python -m evals.agreement [path/to/filled.csv]

Reports Spearman rank correlation and quadratic-weighted Cohen's kappa on four bands
(0-1 off-topic, 2-3 weak, 4-6 partial, 7-10 strong). Kappa above about 0.6 is usually
read as substantial agreement; below 0.4, the labels should not be trusted as ground truth.
"""
import csv
import json
import sys
from pathlib import Path

from evals.run_scoring import spearman

HERE = Path(__file__).resolve().parent


def band(score: float) -> int:
    return 0 if score <= 1.5 else 1 if score <= 3.5 else 2 if score <= 6.5 else 3


def weighted_kappa(a: list[int], b: list[int], k: int = 4) -> float:
    n = len(a)
    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[x][y] += 1 / n
    pa = [sum(r) for r in obs]
    pb = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    w = [[(i - j) ** 2 / (k - 1) ** 2 for j in range(k)] for i in range(k)]
    num = sum(w[i][j] * obs[i][j] for i in range(k) for j in range(k))
    den = sum(w[i][j] * pa[i] * pb[j] for i in range(k) for j in range(k))
    return round(1 - num / den, 3) if den else 1.0


if __name__ == "__main__":
    sheet = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "labels_for_second_rater.csv"
    author = json.loads((HERE / "author_labels.json").read_text())
    rows = [r for r in csv.DictReader(open(sheet)) if r["your_score_0_to_10"].strip()]
    if not rows:
        sys.exit("No scores filled in yet: fill the last column of the sheet first.")
    a = [author[r["item"]]["author_score"] for r in rows]
    b = [float(r["your_score_0_to_10"]) for r in rows]
    print(f"items rated: {len(rows)}/{len(author)}")
    print(f"Spearman: {spearman(a, b)}")
    print(f"quadratic-weighted kappa (4 bands): {weighted_kappa([band(x) for x in a], [band(x) for x in b])}")
