"""Step 5 - Retrieve the top-k chunks for a question, with a refusal threshold.

  python -m src.retrieve "What are early signs of a stroke?"
  python -m src.retrieve "Who won the Super Bowl?" --k 3
"""
import argparse
from dataclasses import dataclass
from functools import lru_cache

import chromadb
from sentence_transformers import CrossEncoder, SentenceTransformer

from src.config import (
    CHROMA_DIR,
    COLLECTION_NAME,
    EMBED_MODEL,
    MIN_SIMILARITY,
    BLEND_WEIGHT,
    RERANK_CANDIDATES,
    RERANK_MODEL,
    RETRIEVAL_MODE,
    RERANK_BELOW,
    RRF_K,
    TOP_K,
)


@dataclass
class Hit:
    chunk_id: str
    text: str
    topic_title: str
    source_url: str
    similarity: float
    rerank_score: float = None


@lru_cache(maxsize=1)
def _model():
    return SentenceTransformer(EMBED_MODEL)


@lru_cache(maxsize=1)
def _reranker():
    return CrossEncoder(RERANK_MODEL)


@lru_cache(maxsize=1)
def _collection():
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return client.get_collection(COLLECTION_NAME)


def _zscores(values):
    mean = sum(values) / len(values)
    std = (sum((v - mean) ** 2 for v in values) / len(values)) ** 0.5 or 1.0
    return [(v - mean) / std for v in values]


def rank_hits(query, hits, mode=RETRIEVAL_MODE, blend_weight=BLEND_WEIGHT, rrf_k=RRF_K, rerank_below=RERANK_BELOW):
    """Order candidate hits (already sorted by embedding similarity) according to `mode`."""
    if mode == "conditional":
        unsure = bool(hits) and max(h.similarity for h in hits) < rerank_below
        mode = "rerank" if unsure else "embedding"
    if mode == "embedding" or not hits:
        return hits
    if any(h.rerank_score is None for h in hits):
        scores = _reranker().predict([(query, h.text) for h in hits])
        for h, sc in zip(hits, scores):
            h.rerank_score = round(float(sc), 3)
    if mode == "rerank":
        return sorted(hits, key=lambda h: h.rerank_score, reverse=True)
    if mode == "blend":
        zr = _zscores([h.rerank_score for h in hits])
        ze = _zscores([h.similarity for h in hits])
        score = {id(h): r + blend_weight * e for h, r, e in zip(hits, zr, ze)}
        return sorted(hits, key=lambda h: score[id(h)], reverse=True)
    if mode == "rrf":
        emb_rank = {id(h): i for i, h in enumerate(hits, 1)}
        rr_rank = {id(h): i for i, h in enumerate(sorted(hits, key=lambda h: h.rerank_score, reverse=True), 1)}
        score = {id(h): 1 / (rrf_k + emb_rank[id(h)]) + 1 / (rrf_k + rr_rank[id(h)]) for h in hits}
        return sorted(hits, key=lambda h: score[id(h)], reverse=True)
    raise ValueError(f"unknown retrieval mode: {mode}")


def get_candidates(query: str, n: int):
    q_emb = _model().encode([query], normalize_embeddings=True).tolist()
    res = _collection().query(query_embeddings=q_emb, n_results=n, include=["documents", "metadatas", "distances"])
    return [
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


def retrieve(query: str, k: int = TOP_K, min_similarity: float = MIN_SIMILARITY, mode: str = RETRIEVAL_MODE):
    """Return (hits, is_covered). is_covered=False means the bot should say it doesn't know.

    Coverage is decided by the best EMBEDDING similarity (the threshold was tuned on it).
    The ranking mode only changes which candidates make the final top k, and in what order.
    """
    hits = get_candidates(query, k if mode == "embedding" else RERANK_CANDIDATES)
    is_covered = bool(hits) and max(h.similarity for h in hits) >= min_similarity
    return rank_hits(query, hits, mode)[:k], is_covered


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--k", type=int, default=TOP_K)
    ap.add_argument("--mode", default=RETRIEVAL_MODE, choices=["embedding", "rerank", "blend", "rrf", "conditional"])
    args = ap.parse_args()

    hits, covered = retrieve(args.query, k=args.k, mode=args.mode)
    print(f"\nQ: {args.query}\nCovered by knowledge base: {covered}\n")
    for i, h in enumerate(hits, 1):
        rr = f" rerank={h.rerank_score}" if h.rerank_score is not None else ""
        print(f"{i}. [{h.similarity:.3f}{rr}] {h.topic_title}  ({h.source_url})")
        print(f"   {h.text[:200]}...\n")


if __name__ == "__main__":
    main()
