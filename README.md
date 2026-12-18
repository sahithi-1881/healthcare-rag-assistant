# Askwell - Healthcare RAG Assistant

A retrieval-augmented Q&A assistant over NLM MedlinePlus health topics, with an evaluation harness that measures retrieval accuracy, faithfulness, and refusal behavior.

> Not medical advice. Answers come only from MedlinePlus content and always cite their sources.

## Status
- [x] Step 1: project setup
- [x] Step 2: ingest MedlinePlus XML → `data/processed/topics.jsonl`
- [x] Step 3: sentence-aware chunking with overlap → `chunks.jsonl`
- [x] Step 4: embeddings (all-MiniLM-L6-v2) → ChromaDB
- [x] Step 5: top-k retrieval with a refusal threshold
- [ ] Step 6: grounded answer generation with citations
- [ ] Steps 7–9: evaluation set, metrics, failure analysis
- [ ] Step 10: Streamlit app

## Quickstart
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1. Download "Health Topic XML" from https://medlineplus.gov/xml.html into data/raw/
python -m src.ingest            # or: python -m src.ingest --xml data/sample/mplus_topics_sample.xml
python -m src.chunk
python -m src.embed             # first run downloads the embedding model (~90 MB)
python -m src.retrieve "What are early signs of a stroke?"
```

## Project layout
```
src/config.py     all tunable settings (chunk size, top-k, similarity threshold)
src/ingest.py     XML -> clean JSONL (English topics only)
src/chunk.py      sentence-aligned chunks with overlap + metadata
src/embed.py      embed + store in ChromaDB (cosine)
src/retrieve.py   retrieve(query) -> (hits, is_covered)
data/sample/      tiny XML for smoke-testing
eval/             evaluation set + results (Steps 7–9)
app/              Streamlit UI (Step 10)
```

## Architecture
MedlinePlus XML → ingest → chunk → embed → ChromaDB → retrieve → LLM (grounded prompt) → answer + citations
                                                                        ↑
                                                             evaluation harness
