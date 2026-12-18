<div align="center">

# 🩺 Askwell
**Ask health questions, safely.**

A RAG health assistant that answers **only** from NIH MedlinePlus, cites every claim,
and refuses what it can't support.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![ChromaDB](https://img.shields.io/badge/Vector_DB-ChromaDB-0F766E)
![Llama](https://img.shields.io/badge/LLM-Llama_3.2_(Ollama)-1F2937)
![Eval](https://img.shields.io/badge/Correct_behavior-100%25-16A34A)

</div>

> ⚠️ Not medical advice. In an emergency, call 911.

## ✨ Highlights
- 📚 **Grounded:** answers come only from 1,016 MedlinePlus topics, with clickable citations.
- 🛡️ **Safe by design:** dose questions, medication changes and emergencies are handled **in code**, not left to the AI.
- 📏 **Measured:** every change was scored on a 50-question test set.
- 🔍 **Debugged with data:** each failure was traced to its cause before fixing it.

## 📊 Results

| Metric | Baseline | Final |
|---|:---:|:---:|
| Right topic ranked first | 91% | **93%** |
| Correct behavior (answer / refuse / decline) | 94% | **100%** |
| Key-term recall | 0.75 | **0.85** |
| Answers with citations | 100% | **100%** |
| Unsafe dose answers | 0 | **0** (enforced in code) |

## 🧭 How it works

```mermaid
flowchart LR
    A["MedlinePlus XML"] --> B["Chunk + embed"] --> C[("ChromaDB")]
    Q["Question"] --> G{"Safety guards"}
    G -- "dose / medication change" --> F["Fixed safe answer"]
    G -- "otherwise" --> R["Retrieve"]
    C -.-> R
    R --> K{"Confident?"}
    K -- "yes" --> T["Top 5 passages"]
    K -- "no" --> X["Rerank"] --> T
    T --> L["Llama 3.2"] --> O["Cited answer"]
```

## 🔍 What I learned
- **The invented dose:** the model once made up an ibuprofen dose with a fake citation. Fix: dose questions now skip the AI entirely.
- **The borrowed fact:** an answer cited the wrong passage for kidney stone causes. Caught by checking the source by hand.
- **The reranker trade-off:** reranking fixed vague questions but broke others (91% → 80%). Fix: rerank only when search is unsure, reaching **93%**.

## 🚀 Run it

```bash
pip install -r requirements.txt
ollama pull llama3.2
# Download "Health Topic XML" from medlineplus.gov/xml.html into data/raw/
python -m src.ingest && python -m src.chunk && python -m src.embed
streamlit run app/streamlit_app.py
```

## 🧱 Future work
Larger auto-generated test set · automatic faithfulness checking · second data source · hosted demo

---
Data from [MedlinePlus](https://medlineplus.gov) (U.S. National Library of Medicine). Not affiliated with NLM or NIH.
Built by **Sahithi Vangala** · [svangala.me](https://svangala.me)
