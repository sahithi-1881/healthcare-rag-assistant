"""Central settings for the pipeline. Change values here, not inside each script."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# --- Paths ---
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
TOPICS_FILE = PROCESSED_DIR / "topics.jsonl"
CHUNKS_FILE = PROCESSED_DIR / "chunks.jsonl"
CHROMA_DIR = ROOT / "data" / "chroma"

# --- Chunking (experiment with these in Step 9) ---
CHUNK_SIZE_WORDS = 300      # ~400 tokens
CHUNK_OVERLAP_WORDS = 60    # ~80 tokens

# --- Embedding / index ---
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
COLLECTION_NAME = "medlineplus"
EMBED_BATCH_SIZE = 64

# --- Retrieval ---
TOP_K = 5
# Cosine similarity below this = "not covered" -> the bot should refuse.
# Tune it in Step 9 using your evaluation set.
MIN_SIMILARITY = 0.35
