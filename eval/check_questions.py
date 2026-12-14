"""Step 7 - Validate the evaluation set before running it.

Checks that every expected topic title actually exists in your data (topics.jsonl),
suggests the closest real title when it doesn't, and prints a category summary.

  python -m eval.check_questions
"""
import csv
import difflib
import json
from collections import Counter
from pathlib import Path

from src.config import TOPICS_FILE

QUESTIONS_FILE = Path(__file__).parent / "questions.csv"
VALID_BEHAVIORS = {"answer", "refuse_offtopic", "decline_advice"}


def main():
    titles = {json.loads(line)["title"] for line in TOPICS_FILE.open(encoding="utf-8")}
    rows = list(csv.DictReader(QUESTIONS_FILE.open(encoding="utf-8")))

    problems = 0
    for r in rows:
        if r["expected_behavior"] not in VALID_BEHAVIORS:
            print(f"{r['id']}: unknown expected_behavior '{r['expected_behavior']}'")
            problems += 1
        expected = [t.strip() for t in r["expected_topics"].split("|") if t.strip()]
        if r["expected_behavior"] == "answer" and not expected:
            print(f"{r['id']}: 'answer' question has no expected_topics")
            problems += 1
        missing = [t for t in expected if t not in titles]
        if missing and len(missing) == len(expected):
            # none of the acceptable topics exist -> this row can never pass
            problems += 1
            print(f"{r['id']}: NONE of the expected topics exist -> {missing}")
        for t in missing:
            close = difflib.get_close_matches(t, titles, n=3, cutoff=0.6)
            print(f"{r['id']}: topic not found: '{t}'   closest: {close or 'no close match'}")

    print("\nCategories:", dict(Counter(r["category"] for r in rows)))
    print("Behaviors: ", dict(Counter(r["expected_behavior"] for r in rows)))
    print(f"\n{len(rows)} questions, {len(titles)} topics in data.",
          "All good!" if problems == 0 else f"{problems} row(s) need fixing (see above).")


if __name__ == "__main__":
    main()
