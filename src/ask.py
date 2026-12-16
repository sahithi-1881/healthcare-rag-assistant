"""Ask the assistant a question from the terminal.

  python -m src.ask "What are early signs of a stroke?"
  python -m src.ask "How much ibuprofen should I take?" --debug
"""
import argparse

from src.generate import answer


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--debug", action="store_true", help="also show retrieval details")
    args = ap.parse_args()

    r = answer(args.question)

    print(f"\nQ: {r['question']}\n")
    print(r["answer"])
    if r["sources"]:
        print("\nSources:")
        for s in r["sources"]:
            print(f"  [{', '.join(map(str, s['refs']))}] {s['title']} - {s['url']}")
    print(f"\n({r['disclaimer']})")

    if args.debug:
        print(f"\n--- debug ---\ncovered={r['covered']}  refused={r['refused']}  emergency={r['emergency']}  dose_guard={r['dose_guard']}  "
              f"citation_retry={r['citation_retry']}  diagnosis_removed={r['diagnosis_removed']}  "
              f"stray_refusal={r['stray_refusal']}  "
              f"top_similarity={r['top_similarity']}  model={r['model']}  latency={r['latency_seconds']}s")
        print("retrieved:", ", ".join(r["retrieved_chunk_ids"]))


if __name__ == "__main__":
    main()
