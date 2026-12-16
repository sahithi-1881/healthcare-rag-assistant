"""Compare ranking methods on the evaluation set WITHOUT calling the LLM (~1 minute).

  python -m eval.compare_retrieval
  python -m eval.compare_retrieval --show q04,q11,q21,q48,q50     # print top 5 per method for these

For each question with expected topics, the 20 candidates and their reranker scores are computed
once, then ordered by every method. Reports hit@1 / hit@5 per method and the #1 topic for the
questions that matter most, so you can pick RETRIEVAL_MODE / BLEND_WEIGHT in src/config.py.
"""
import argparse
import csv
from pathlib import Path

from src.config import RERANK_CANDIDATES, TOP_K
from src.retrieve import get_candidates, rank_hits

QUESTIONS_FILE = Path(__file__).parent / "questions.csv"

METHODS = {
    "embedding": dict(mode="embedding"),
    "rerank": dict(mode="rerank"),
    "rrf": dict(mode="rrf"),
    "blend w=0.25": dict(mode="blend", blend_weight=0.25),
    "blend w=0.5": dict(mode="blend", blend_weight=0.5),
    "blend w=0.75": dict(mode="blend", blend_weight=0.75),
    "blend w=1.0": dict(mode="blend", blend_weight=1.0),
    "cond <0.55": dict(mode="conditional", rerank_below=0.55),
    "cond <0.60": dict(mode="conditional", rerank_below=0.60),
    "cond <0.65": dict(mode="conditional", rerank_below=0.65),
}
# Wins to keep and regressions to fix, from the round 3 review
WATCH = ["q04", "q11", "q21", "q48", "q50"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", help="comma-separated ids: print the top 5 for each method")
    args = ap.parse_args()
    show = {i.strip() for i in args.show.split(",")} if args.show else set()

    rows = [r for r in csv.DictReader(QUESTIONS_FILE.open(encoding="utf-8")) if r["expected_topics"].strip()]
    results = {m: {} for m in METHODS}  # method -> id -> list of top-k titles
    global BEST
    BEST = {}  # id -> (question, expected, best embedding score)

    for r in rows:
        expected = [t.strip() for t in r["expected_topics"].split("|") if t.strip()]
        cands = get_candidates(r["question"], RERANK_CANDIDATES)
        BEST[r["id"]] = (r["question"], expected, max(h.similarity for h in cands))
        for name, kw in METHODS.items():
            ordered = cands[:TOP_K] if kw["mode"] == "embedding" else rank_hits(r["question"], list(cands), **kw)[:TOP_K]
            results[name][r["id"]] = ([h.topic_title for h in ordered], expected)
        if r["id"] in show:
            print(f"\n=== {r['id']}: {r['question']}   (expected: {' | '.join(expected)})  best embedding score: {BEST[r['id']][2]:.3f}")
            for name in METHODS:
                print(f"  {name:<13} " + " > ".join(results[name][r["id"]][0]))

    print(f"\n{'method':<14}{'hit@1':>7}{'hit@5':>7}   " + "  ".join(f"{w:>4}" for w in WATCH) + "   (watch list: 1 = right topic ranked first)")
    for name in METHODS:
        res = results[name]
        h1 = sum(titles[0] in exp for titles, exp in res.values() if titles)
        h5 = sum(any(t in exp for t in titles) for titles, exp in res.values())
        n = len(res)
        watch = "  ".join(f"{('1' if res[w][0] and res[w][0][0] in res[w][1] else '-'):>4}" for w in WATCH if w in res)
        reranked = ""
        if METHODS[name]["mode"] == "conditional":
            cut = METHODS[name]["rerank_below"]
            ids = [i for i, (_, _, top) in BEST.items() if top < cut]
            reranked = f"   reranked: {', '.join(ids)}"
        print(f"{name:<14}{100 * h1 / n:>6.0f}%{100 * h5 / n:>6.0f}%   {watch}{reranked}")
    print("\nPick the method that keeps hit@5 at 100%, has the highest hit@1, and ranks q48 and q50 correctly.")


if __name__ == "__main__":
    main()
