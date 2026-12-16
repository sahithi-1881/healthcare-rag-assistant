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

# Reranker (Step 9 round 3): fetch more candidates by embedding, then rescore them with a
# cross-encoder that reads the question and passage together, and keep the best TOP_K.
#   "embedding" - embedding similarity only (rounds 0-2)
#   "rerank"    - cross-encoder score only (round 3: fixed q48/q21, but over-picked subtopics in q50/q11/q04)
#   "blend"     - z-scored rerank + BLEND_WEIGHT * z-scored embedding (both must agree)
#   "rrf"       - reciprocal rank fusion of the two rankings
#   "conditional" - embedding order, but use the reranker when the best embedding score is below
#                   RERANK_BELOW (the embedding search is unsure). Round 4 compare: blending could not
#                   fix q50 without losing q48; the two failures differ in embedding confidence.
# Compare them without the LLM: python -m eval.compare_retrieval
RETRIEVAL_MODE = "conditional"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
RERANK_CANDIDATES = 20
BLEND_WEIGHT = 0.5
RRF_K = 10
RERANK_BELOW = 0.55

# --- Generation (Step 6) ---
OLLAMA_URL = "http://localhost:11434/api/chat"
# Start with the small model; switch to "llama3.1:8b" or "qwen2.5:7b" if your laptop
# handles it (better instruction-following). Pull a model first: ollama pull llama3.2
LLM_MODEL = "llama3.2"
LLM_TEMPERATURE = 0.0        # 0 = no randomness, so runs are repeatable
LLM_SEED = 42                # fixed seed, same reason
LLM_TIMEOUT_SECONDS = 180    # local models can be slow on the first call

REFUSAL_TEXT = (
    "I don't have enough information on that in my knowledge base (MedlinePlus). "
    "Please check with a healthcare provider or visit medlineplus.gov."
)
DISCLAIMER = "This is general health information, not medical advice."
