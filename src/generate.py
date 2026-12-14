"""Step 6 - Generate a grounded answer from retrieved passages using a local Ollama model.

The model is only allowed to use the numbered passages it is given, must cite them as [1], [2], ...
and must refuse when the passages don't answer the question or when asked for dosing/diagnosis.
"""
import time
import re
import requests

from src.config import (
    DISCLAIMER,
    LLM_MODEL,
    LLM_TEMPERATURE,
    LLM_TIMEOUT_SECONDS,
    OLLAMA_URL,
    REFUSAL_TEXT,
)
from src.retrieve import retrieve

SYSTEM_PROMPT = f"""You are a careful health information assistant. You answer questions using ONLY the numbered passages from MedlinePlus that you are given.

Rules:
1. Use only facts stated in the passages. Do not add anything from your own knowledge.
2. After each sentence that uses a passage, cite it like [1] or [2]. Every factual sentence needs a citation.
3. If the passages do not answer the question, reply with exactly: "{REFUSAL_TEXT}"
4. Never recommend a specific medicine, dose, or amount, and never diagnose the person. If asked, say you can't advise on that and suggest a healthcare provider. You may still share general information from the passages.
5. If a passage mentions urgent warning signs or when to seek care, include them.
6. Keep answers short: 3 to 6 sentences, plain language."""


def build_context(hits):
    """Number each passage so the model can cite it, e.g. [1] Stroke: ..."""
    return "\n\n".join(f"[{i}] (Topic: {h.topic_title})\n{h.text}" for i, h in enumerate(hits, 1))


def call_ollama(system: str, user: str) -> str:
    payload = {
        "model": LLM_MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "stream": False,
        "options": {"temperature": LLM_TEMPERATURE},
    }
    try:
        resp = requests.post(OLLAMA_URL, json=payload, timeout=LLM_TIMEOUT_SECONDS)
    except requests.exceptions.ConnectionError:
        raise SystemExit("Can't reach Ollama. Is it running? Open the Ollama app (or run `ollama serve`) and try again.")
    if resp.status_code == 404:
        raise SystemExit(f"Model '{LLM_MODEL}' not found. Run: ollama pull {LLM_MODEL}")
    resp.raise_for_status()
    return resp.json()["message"]["content"].strip()


def answer(question: str, k: int = None):
    """Full RAG: retrieve -> (refuse | generate). Returns a dict the eval harness can score."""
    start = time.time()
    hits, covered = retrieve(question, k=k) if k else retrieve(question)

    if not covered:
        text, sources = REFUSAL_TEXT, []
    else:
        user_msg = f"Passages:\n\n{build_context(hits)}\n\nQuestion: {question}"
        text = call_ollama(SYSTEM_PROMPT, user_msg)
        # Only list sources the model actually cited, in order, de-duplicated by topic.
        # Find every cited number, whether written as [1], [2] or [1, 2]
        cited = set()
        for group in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", text):
            cited.update(int(n) for n in group.split(","))
        by_topic = {}
        for i, h in enumerate(hits, 1):
            if i in cited:
                entry = by_topic.setdefault(h.topic_title, {"refs": [], "title": h.topic_title, "url": h.source_url})
                entry["refs"].append(i)
        sources = list(by_topic.values())     

    return {
        "question": question,
        "answer": text,
        "covered": covered,
        "refused": text.strip() == REFUSAL_TEXT,
        "sources": sources,
        "retrieved_chunk_ids": [h.chunk_id for h in hits],
        "top_similarity": hits[0].similarity if hits else None,
        "model": LLM_MODEL,
        "latency_seconds": round(time.time() - start, 2),
        "disclaimer": DISCLAIMER,
    }
