"""Step 5 - Retrieve the top-k chunks for a question, with a refusal threshold.

  python -m src.retrieve "What are early signs of a stroke?"
  python -m src.retrieve "Who won the Super Bowl?" --k 3
"""
import argparse
from dataclasses import dataclass
from functools import lru_cache

import chromadb
from sentence_transformers import SentenceTransformer

from src.config import CHROMA_DIR, COLLECTION_NAME, EMBED_MODEL, MIN_SIMILARITY, TOP_K


@dataclass
class Hit:
    chunk_id: str
    text: str
    topic_title: str
    source_url: str
    similarity: float


@lru_cache(maxsize=1)
def _model():
    return SentenceTransformer(EMBED_MODEL)


@lru_cache(maxsize=1)
def _collection():
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return client.get_collection(COLLECTION_NAME)


def retrieve(query: str, k: int = TOP_K, min_similarity: float = MIN_SIMILARITY):
    """Return (hits, is_covered). is_covered=False means the bot should say it doesn't know."""
    q_emb = _model().encode([query], normalize_embeddings=True).tolist()
    res = _collection().query(
        query_embeddings=q_emb,
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )
    hits = [
        Hit(
            chunk_id=cid,
            text=doc,
            topic_title=meta["topic_title"],
            source_url=meta["source_url"],
            similarity=round(1 - dist, 4),
        )
        for cid, doc, meta, dist in zip(
            res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
        )
    ]
    is_covered = bool(hits) and hits[0].similarity >= min_similarity
    return hits, is_covered


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--k", type=int, default=TOP_K)
    args = ap.parse_args()

    hits, covered = retrieve(args.query, k=args.k)
    print(f"\nQ: {args.query}\nCovered by knowledge base: {covered}\n")
    for i, h in enumerate(hits, 1):
        print(f"{i}. [{h.similarity:.3f}] {h.topic_title}  ({h.source_url})")
        print(f"   {h.text[:200]}...\n")


if __name__ == "__main__":
    main()
