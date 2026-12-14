"""Step 4 - Embed chunks and store them in a persistent ChromaDB collection.

  python -m src.embed            # builds the index (rebuilds from scratch each run)
"""
import argparse
import json
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from src.config import CHROMA_DIR, CHUNKS_FILE, COLLECTION_NAME, EMBED_BATCH_SIZE, EMBED_MODEL


def load_chunks(path: Path):
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def get_collection(reset: bool = False):
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    if reset:
        try:
            client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
    # cosine space -> similarity = 1 - distance
    return client.get_or_create_collection(COLLECTION_NAME, metadata={"hnsw:space": "cosine"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inp", type=Path, default=CHUNKS_FILE)
    args = ap.parse_args()

    chunks = load_chunks(args.inp)
    print(f"Loaded {len(chunks)} chunks. Loading model {EMBED_MODEL} ...")
    model = SentenceTransformer(EMBED_MODEL)

    embeddings = model.encode(
        [c["text"] for c in chunks],
        batch_size=EMBED_BATCH_SIZE,
        normalize_embeddings=True,
        show_progress_bar=True,
    )

    collection = get_collection(reset=True)
    meta_keys = ("topic_id", "topic_title", "source_url", "groups", "chunk_index")
    step = 1000  # Chroma has a max batch size; add in slices
    for i in range(0, len(chunks), step):
        batch = chunks[i : i + step]
        collection.add(
            ids=[c["chunk_id"] for c in batch],
            documents=[c["text"] for c in batch],
            embeddings=embeddings[i : i + step].tolist(),
            metadatas=[{k: c[k] for k in meta_keys} for c in batch],
        )
    print(f"Indexed {collection.count()} chunks into '{COLLECTION_NAME}' at {CHROMA_DIR}")


if __name__ == "__main__":
    main()
