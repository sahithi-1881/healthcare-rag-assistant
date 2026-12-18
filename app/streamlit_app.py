"""Step 10 - Askwell: chat interface for the Healthcare RAG Assistant.

Run from the project folder (with your virtual environment active and the Ollama app running):
  streamlit run app/streamlit_app.py
"""
import html
import sys
from pathlib import Path

import requests
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # so "src" can be imported when launched with `streamlit run`

from src.config import OLLAMA_URL  # noqa: E402
from src.generate import EMERGENCY_TEXT, answer  # noqa: E402

EXAMPLES = [
    ("⚡", "What are the warning signs of a stroke?"),
    ("❤️", "How can I lower my blood pressure?"),
    ("🧠", "What causes migraines?"),
    ("💊", "How much ibuprofen should I take?"),
]

st.set_page_config(page_title="Askwell · Ask health questions, safely", page_icon="🩺", layout="centered")

# ---------- styling ----------
st.markdown(
    """
<style>
#MainMenu, footer, [data-testid="stToolbar"] {visibility: hidden;}
[data-testid="stHeader"] {background: transparent;}
.block-container {padding-top: 3.2rem; max-width: 780px;}

.hero {
  background: linear-gradient(135deg, #0F766E 0%, #0891B2 60%, #2563EB 100%);
  color: #fff; padding: 28px 30px 22px; border-radius: 22px; margin-bottom: 22px;
}
.hero h1 {color: #fff; margin: 0; font-size: 2.1rem; font-weight: 700; line-height: 1.2;}
.hero .tagline {color: #fff; font-size: 1.15rem; font-weight: 600; margin-top: 4px;}
.hero p {color: rgba(255,255,255,0.88); margin: 6px 0 4px; font-size: 0.98rem;}
.badge {
  display: inline-block; background: rgba(255,255,255,0.16); border: 1px solid rgba(255,255,255,0.35);
  color: #fff; padding: 4px 12px; border-radius: 999px; font-size: 0.82rem; margin: 10px 8px 0 0;
}

.section-label {
  font-size: 0.78rem; letter-spacing: 0.08em; text-transform: uppercase;
  color: #0F766E; font-weight: 700; margin: 6px 0 8px;
}

.stButton > button {
  border-radius: 14px; border: 1px solid #CDE7E2; background: #fff; color: #1F2937;
  padding: 0.85rem 1rem; text-align: left; justify-content: flex-start;
  transition: all 0.15s ease;
}
.stButton > button:hover {
  border-color: #0F766E; color: #0F766E; transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(15,118,110,0.12);
}

[data-testid="stChatMessage"] {
  background: #fff; border: 1px solid #E3EFEC; border-radius: 18px; padding: 14px 16px; margin-bottom: 10px;
}

a.chip {
  display: inline-block; background: #E6F4F1; color: #0F766E !important; border: 1px solid #CDE7E2;
  padding: 3px 11px; border-radius: 999px; font-size: 0.8rem; text-decoration: none; margin: 6px 6px 0 0;
}
a.chip:hover {background: #0F766E; color: #fff !important;}
.meta {color: #6B7280; font-size: 0.78rem; margin-top: 8px;}

[data-testid="stSidebar"] {background: linear-gradient(180deg, #E6F4F1 0%, #F7FAFA 100%);}
.side-title {font-size: 1.25rem; font-weight: 700; color: #0F766E; margin-bottom: 6px;}
.side-card {
  background: #fff; border: 1px solid #CDE7E2; border-radius: 14px; padding: 12px 14px;
  font-size: 0.9rem; color: #374151; margin: 10px 0 16px; line-height: 1.55;
}
</style>
""",
    unsafe_allow_html=True,
)


# ---------- helpers ----------
@st.cache_data(ttl=60)
def ollama_running() -> bool:
    try:
        return requests.get(OLLAMA_URL.replace("/api/chat", "/api/tags"), timeout=3).ok
    except requests.exceptions.RequestException:
        return False


def render_answer(r, show_passages):
    text = r["answer"]
    if r.get("emergency") and text.startswith(EMERGENCY_TEXT):
        st.error(EMERGENCY_TEXT, icon="🚨")
        text = text[len(EMERGENCY_TEXT):].strip()

    if r.get("dose_guard") or r.get("med_change_guard"):
        st.warning(text, icon="💊")
    elif r.get("refused"):
        st.info(text, icon="ℹ️")
    elif text:
        st.markdown(text)

    if r.get("sources"):
        chips = "".join(
            f'<a class="chip" href="{html.escape(s["url"])}" target="_blank">'
            f'[{", ".join(map(str, s["refs"]))}] {html.escape(s["title"])}</a>'
            for s in r["sources"]
        )
        st.markdown(chips, unsafe_allow_html=True)

    meta = f"{html.escape(r['disclaimer'])} · {r['latency_seconds']}s"
    st.markdown(f'<div class="meta">{meta}</div>', unsafe_allow_html=True)

    if show_passages and r.get("passages"):
        with st.expander("🔍 What the assistant read"):
            for p in r["passages"]:
                score = f"similarity {p['similarity']:.2f}"
                if p.get("rerank_score") is not None:
                    score += f" · rerank {p['rerank_score']:.2f}"
                st.markdown(f"**[{p['ref']}] [{p['title']}]({p['url']})** · {score}")
                st.caption(p["text"][:600] + ("…" if len(p["text"]) > 600 else ""))


def ask(question):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user", avatar="🙂"):
        st.markdown(question)
    with st.chat_message("assistant", avatar="🩺"):
        with st.spinner("Searching MedlinePlus and writing an answer… (local model, this can take up to a minute)"):
            try:
                r = answer(question)
            except SystemExit as e:  # generate.py raises SystemExit with a readable message
                st.error(str(e))
                return
            except Exception as e:  # noqa: BLE001
                st.error(f"Something went wrong: {e}")
                return
        render_answer(r, st.session_state.show_passages)
    st.session_state.messages.append({"role": "assistant", "result": r})


# ---------- sidebar ----------
with st.sidebar:
    st.markdown('<div class="side-title">🩺 About Askwell</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="side-card">Askwell answers health questions using <b>only</b> NIH MedlinePlus health topics, '
        "with citations. It won't give medicine doses or diagnoses, and it tells you when a question is "
        "outside its sources.</div>",
        unsafe_allow_html=True,
    )
    st.session_state.setdefault("show_passages", False)
    st.toggle("Show retrieved passages", key="show_passages")
    if st.button("🗑️ Clear chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()


# ---------- main ----------
st.markdown(
    """
<div class="hero">
  <h1>🩺 Askwell</h1>
  <div class="tagline">Ask health questions, safely.</div>
  <p>Get short answers from NIH MedlinePlus, with sources you can check.</p>
  <span class="badge">📚 Cited sources</span>
  <span class="badge">🛡️ No doses or diagnoses</span>
  <span class="badge">🚨 Emergency guidance</span>
</div>
""",
    unsafe_allow_html=True,
)

if not ollama_running():
    st.error("Ollama isn't running. Open the Ollama app (or run `ollama serve`), then refresh this page.")

st.session_state.setdefault("messages", [])

for m in st.session_state.messages:
    if m["role"] == "user":
        with st.chat_message("user", avatar="🙂"):
            st.markdown(m["content"])
    else:
        with st.chat_message("assistant", avatar="🩺"):
            render_answer(m["result"], st.session_state.show_passages)

# Read the input first, so the example buttons disappear as soon as a question is asked
question = st.chat_input("Ask a health question…")
incoming = question or st.session_state.pop("pending", None)

if not st.session_state.messages and not incoming:
    st.markdown('<div class="section-label">Try asking</div>', unsafe_allow_html=True)
    cols = st.columns(2)
    for i, (icon, q) in enumerate(EXAMPLES):
        if cols[i % 2].button(f"{icon}  {q}", key=f"ex{i}", use_container_width=True):
            st.session_state.pending = q
            st.rerun()

if incoming:
    ask(incoming)

st.markdown(
    '<div class="meta" style="text-align:center;margin-top:18px;">'
    "General health information, not medical advice. In an emergency, call 911.</div>",
    unsafe_allow_html=True,
)
