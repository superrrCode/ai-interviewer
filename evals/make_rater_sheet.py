"""Build a blind sheet for a second person to score the reference answers.

    python -m evals.make_rater_sheet     # writes evals/labels_for_second_rater.csv and evals/author_labels.json

The sheet shows each question and answer in shuffled order, with no level and no
author score, and an empty 0-10 column. Fill it in without looking at
question_bank.json, then run `python -m evals.agreement`.
"""
import csv
import json
import random
from pathlib import Path

from evals.run_scoring import BANK, TARGET

HERE = Path(__file__).resolve().parent

if __name__ == "__main__":
    items = [(q, level, text) for q in BANK for level, text in q["answers"].items()]
    random.Random(7).shuffle(items)
    with open(HERE / "labels_for_second_rater.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item", "question", "answer", "your_score_0_to_10"])
        for i, (q, _, text) in enumerate(items, 1):
            w.writerow([i, q["question"], text, ""])
    (HERE / "author_labels.json").write_text(json.dumps(
        {str(i): {"question_id": q["id"], "level": level, "author_score": TARGET[level]}
         for i, (q, level, _) in enumerate(items, 1)}, indent=1))
    print(f"wrote {len(items)} items")
