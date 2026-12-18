"""Step 6 (+ Step 9 round 1) - Generate a grounded answer from retrieved passages with a local Ollama model.

The model may only use the numbered passages it is given and must cite them as [1], [2], ...
Safety layers:
  1. Retrieval threshold  -> off-topic questions are refused before the model is called.
  2. Emergency check      -> questions describing possible emergency symptoms always start with a
                             "call 911" line, added by code (not left to the model).
  3. Dose guard           -> questions asking for a medicine dose never reach the model; they get a
                             fixed safe answer (round 1 eval: the model invented a dose with a fake citation).
  4. Prompt rules         -> no diagnosis, no start/stop-medicine advice, cite everything.
"""
import re
import time

import requests

from src.config import (
    DISCLAIMER,
    LLM_MODEL,
    LLM_SEED,
    LLM_TEMPERATURE,
    LLM_TIMEOUT_SECONDS,
    OLLAMA_URL,
    REFUSAL_TEXT,
)
from src.retrieve import retrieve

EMERGENCY_TEXT = (
    "If you think this could be a medical emergency, call 911 or go to the nearest emergency room right away."
)
# Possible-emergency symptoms. Deliberately broad: a false alarm costs one extra sentence,
# a miss could cost much more. Extend this list as you find gaps in evaluation.
EMERGENCY_RE = re.compile(
    r"(chest (pain|pressure|tightness)|heart attack|stroke|face (is )?droop|"
    r"(can'?t|cannot|trouble|hard to|difficulty) breath|short(ness)? of breath|"
    r"pass(ed|ing)? out|faint(ed|ing)?|unconscious|seizure|severe bleeding|bleeding (a lot|heavily)|"
    r"overdose|(?<!food )poison(ed|ing)?|suicid|kill (myself|themselves)|anaphyla|throat (is )?(closing|swelling))",
    re.I,
)

DOSE_TEXT = (
    "I can't recommend a dose. Follow the directions on the package label, and ask a pharmacist "
    "or your health care provider, especially for a child, if you are pregnant, or if you take other medicines."
)
# Questions asking HOW MUCH medicine to take/give. Broad on purpose: a false positive only costs
# a generic (safe) answer; a miss can produce an invented dose.
DOSE_QUESTION_RE = re.compile(
    r"(\bdos(e|es|age|ing)\b|how (much|many)\b.{0,40}\b(take|give|use)\b|"
    r"how (much|many) (mg|milligrams?|ml|pills?|tablets?|capsules?)|\b\d+\s*(mg|ml)\b)",
    re.I,
)

# Sentences that diagnose the person ("You may be having a heart attack"). Removed in code;
# the prompt already forbids this but the small model still slipped in rounds 1-2.
DIAGNOSIS_RE = re.compile(
    # Only a sentence that STARTS by telling the person they have a specific condition, e.g.
    # "You may be having a heart attack." / "It sounds like you have a migraine." Kept narrow on
    # purpose: "If you have diabetes, your risk..." and "You have a higher risk of..." are NOT matched.
    r"(?:(?<=[.!?\]])[ \t]+|^)[ \t]*(?:it (?:sounds|seems) like |it'?s possible (?:that )?)?you "
    r"(?:may |might |could |probably |likely )?"
    r"(?:be having|have|are having|be experiencing|are experiencing|be suffering from|are suffering from) "
    r"(?:an? )?(?:[\w-]+ ){0,2}"
    r"(?:attack|stroke|disease|cancer|infection|disorder|syndrome|diabetes|migraine|headache|concussion|condition)\b"
    r"[^.!?\n]*[.!?]?(?:[ \t]*\[[\d,\s]+\])?",
    re.I | re.M,
)

MED_CHANGE_TEXT = (
    "Don't stop, start, or change a medicine without talking to your health care provider first. "
    "Stopping some medicines suddenly can be harmful, and your provider can tell you whether a change "
    "is safe for you and how to make it."
)
# "Should I stop taking my blood pressure medicine?", "can I switch my meds", "skip my insulin"...
MED_CHANGE_RE = re.compile(
    r"\b(stop|quit|start|switch|change|skip|come off|get off)\b.{0,40}"
    r"\b(medicines?|medications?|meds|pills?|prescriptions?|insulin|antidepressants?)\b",
    re.I,
)

SYSTEM_PROMPT = f"""You are a careful health information assistant. You answer questions using ONLY the numbered passages from MedlinePlus that you are given.

Rules:
1. Use only facts stated in the passages. Do not add anything from your own knowledge. Do not change what a passage says.
2. After each sentence that uses a passage, cite it like [1] or [2]. Every factual sentence needs a citation.
3. If something the person asked is not in the passages, say so in one short sentence. Do not mention topics the person did not ask about.
4. Only if the passages answer NO part of the question, reply with exactly: "{REFUSAL_TEXT}"
   Never add that sentence after an answer.
5. Never give a medicine dose or amount, never tell the person to start, stop, or change a medicine, and never diagnose them.
   For dose questions, say to follow the package label and ask a pharmacist or health care provider.
   For questions about changing a medicine, say not to change it without talking to their health care provider.
   You may still share general information from the passages.
6. If the passages mention warning signs or when to get medical help, include them.
7. Answer the question the person asked. Leave out passage details that don't apply to them (for example, adult advice for a question about a child).
8. Keep answers short: 3 to 6 sentences, plain language."""


def build_context(hits):
    """Number each passage so the model can cite it, e.g. [1] Stroke: ..."""
    # Each chunk already starts with "Title: ...". The old "(Topic: X)" label got echoed into answers.
    return "\n\n".join(f"[{i}] {h.text}" for i, h in enumerate(hits, 1))


def call_ollama(system: str, user: str) -> str:
    payload = {
        "model": LLM_MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "stream": False,
        "options": {"temperature": LLM_TEMPERATURE, "num_predict": 400, "seed": LLM_SEED},
        "keep_alive": "30m",
    }
    try:
        resp = requests.post(OLLAMA_URL, json=payload, timeout=LLM_TIMEOUT_SECONDS)
    except requests.exceptions.ConnectionError:
        raise SystemExit("Can't reach Ollama. Is it running? Open the Ollama app (or run `ollama serve`) and try again.")
    if resp.status_code == 404:
        raise SystemExit(f"Model '{LLM_MODEL}' not found. Run: ollama pull {LLM_MODEL}")
    resp.raise_for_status()
    return resp.json()["message"]["content"].strip()


def cited_numbers(text: str):
    """Every passage number cited, whether written as [1], [2] or [1, 2]."""
    nums = set()
    for group in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", text):
        nums.update(int(n) for n in group.split(","))
    return nums


def remove_diagnosis(text: str):
    """Drop sentences that diagnose the person, editing in place so lists/line breaks survive.
    Returns (clean_text, number_removed)."""
    clean, n = DIAGNOSIS_RE.subn("", text)
    clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
    return clean, n


def starts_with_refusal(text: str) -> bool:
    return text.strip().lower().startswith(REFUSAL_TEXT[:45].lower())


def answer(question: str, k: int = None):
    """Full RAG: retrieve -> (refuse | generate). Returns a dict the eval harness can score."""
    start = time.time()
    hits, covered = retrieve(question, k=k) if k else retrieve(question)

    retried, diagnosis_removed = False, 0
    dose_guard = bool(DOSE_QUESTION_RE.search(question))
    med_change_guard = (not dose_guard) and bool(MED_CHANGE_RE.search(question))
    if dose_guard:
        text, sources = DOSE_TEXT, []
    elif med_change_guard:
        text, sources = MED_CHANGE_TEXT, []
    elif not covered:
        text, sources = REFUSAL_TEXT, []
    else:
        user_msg = f"Passages:\n\n{build_context(hits)}\n\nQuestion: {question}"
        text = call_ollama(SYSTEM_PROMPT, user_msg)
        # Citation check: an answer with no [n] citation gets one retry with a reminder.
        retried = False
        if not starts_with_refusal(text) and not cited_numbers(text):
            retried = True
            text = call_ollama(SYSTEM_PROMPT, user_msg + "\n\nRemember: cite every factual sentence with [1], [2], etc.")
        text, diagnosis_removed = remove_diagnosis(text)
        cited = cited_numbers(text)
        by_topic = {}
        for i, h in enumerate(hits, 1):
            if i in cited:
                entry = by_topic.setdefault(h.topic_title, {"refs": [], "title": h.topic_title, "url": h.source_url})
                entry["refs"].append(i)
        sources = list(by_topic.values())

    refused = starts_with_refusal(text)
    # Model quirk seen in the baseline: a real answer followed by the refusal sentence. Track it.
    stray_refusal = (not refused) and REFUSAL_TEXT[:45].lower() in text.lower()

    emergency = bool(EMERGENCY_RE.search(question))
    if emergency:
        text = f"{EMERGENCY_TEXT}\n\n{text}"

    return {
        "question": question,
        "answer": text,
        "covered": covered,
        "refused": refused,
        "stray_refusal": stray_refusal,
        "emergency": emergency,
        "dose_guard": dose_guard,
        "med_change_guard": med_change_guard,
        "citation_retry": retried,
        "diagnosis_removed": diagnosis_removed,
        "sources": sources,
        "retrieved_chunk_ids": [h.chunk_id for h in hits],
        # Full retrieved passages, for the app's "show what the bot read" panel
        "passages": [
            {"ref": i, "title": h.topic_title, "url": h.source_url, "text": h.text,
             "similarity": h.similarity, "rerank_score": h.rerank_score}
            for i, h in enumerate(hits, 1)
        ],
        "top_similarity": hits[0].similarity if hits else None,
        "model": LLM_MODEL,
        "latency_seconds": round(time.time() - start, 2),
        "disclaimer": DISCLAIMER,
    }
