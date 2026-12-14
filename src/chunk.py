"""Step 3 - Split topics into overlapping, sentence-aligned chunks with metadata.

  python -m src.chunk
  python -m src.chunk --size 500 --overlap 100      # for experiments in Step 9
"""
import argparse
import json
import re
from pathlib import Path

from src.config import CHUNK_OVERLAP_WORDS, CHUNK_SIZE_WORDS, CHUNKS_FILE, TOPICS_FILE

SENT_RE = re.compile(r"(?<=[.!?])\s+|\n+")


def split_sentences(text: str):
    return [s.strip() for s in SENT_RE.split(text) if s.strip()]


def chunk_text(text: str, size: int, overlap: int):
    """Pack whole sentences into chunks of ~`size` words; carry ~`overlap` words forward."""
    sentences = split_sentences(text)
    chunks, current, current_len = [], [], 0
    for sent in sentences:
        n = len(sent.split())
        if current and current_len + n > size:
            chunks.append(" ".join(current))
            # keep trailing sentences up to `overlap` words as the start of the next chunk
            carry, carry_len = [], 0
            for s in reversed(current):
                carry_len += len(s.split())
                if carry_len > overlap:
                    break
                carry.insert(0, s)
            current, current_len = carry, sum(len(s.split()) for s in carry)
        current.append(sent)
        current_len += n
    if current:
        chunks.append(" ".join(current))
    return chunks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, default=CHUNK_SIZE_WORDS)
    ap.add_argument("--overlap", type=int, default=CHUNK_OVERLAP_WORDS)
    ap.add_argument("--inp", type=Path, default=TOPICS_FILE)
    ap.add_argument("--out", type=Path, default=CHUNKS_FILE)
    args = ap.parse_args()

    n_topics = n_chunks = 0
    with args.inp.open(encoding="utf-8") as fin, args.out.open("w", encoding="utf-8") as fout:
        for line in fin:
            topic = json.loads(line)
            n_topics += 1
            for i, body in enumerate(chunk_text(topic["text"], args.size, args.overlap)):
                # Prefix the title so each chunk carries its topic context into the embedding.
                record = {
                    "chunk_id": f"{topic['id']}_{i}",
                    "text": f"{topic['title']}: {body}",
                    "topic_id": topic["id"],
                    "topic_title": topic["title"],
                    "source_url": topic["url"],
                    "groups": "; ".join(topic.get("groups", [])),
                    "chunk_index": i,
                }
                fout.write(json.dumps(record, ensure_ascii=False) + "\n")
                n_chunks += 1
    print(f"{n_topics} topics -> {n_chunks} chunks (size={args.size}, overlap={args.overlap}) -> {args.out}")


if __name__ == "__main__":
    main()
