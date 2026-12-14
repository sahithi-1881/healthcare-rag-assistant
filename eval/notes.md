# Evaluation Notes

## Run 1 — Retrieval baseline (2026-12-14)

### Setup
- Data: MedlinePlus Health Topic XML (mplus_topics_2026-12-12.xml), English topics only
- Topics parsed: _1016___   |   Chunks created: ____1854   <!-- fill in from your terminal output -->
- Chunking: ~300 words per chunk, ~60-word overlap, sentence-aligned, topic title prefixed
- Embedding model: all-MiniLM-L6-v2 (sentence-transformers)
- Vector store: ChromaDB, cosine similarity
- Top-k: 5   |   Refusal threshold (MIN_SIMILARITY): 0.35

### Results
| Question | Top topic | Top score | Expected | Outcome |
|---|---|---|---|---|
| How can I lower my blood pressure? | How to Prevent High Blood Pressure | 0.629 | Covered | Pass |
| What causes migraines? | Migraine | 0.704 | Covered | Pass |
| early signs of diabetes | Diabetes | 0.716 | Covered | Partial: right topic, best passage at #4 |
| my kid has a high fever what do I do | Fever | 0.636 | Covered | Partial: right topic, noisy results #2-5 |
| Who won the Super Bowl? | Mitral Valve Prolapse | 0.122 | Not covered | Pass (correctly rejected) |
| best pizza in Indianapolis | Listeria Infections | 0.190 | Not covered | Pass (correctly rejected) |

Topic-level: 6/6 handled correctly.

### Threshold check
- Lowest in-scope score: 0.629
- Highest out-of-scope score: 0.190
- 0.35 sits in the gap → keep for now. Re-test with "almost medical" questions
  (e.g., "is coffee healthy?", "best gym in Indy").

### Failure cases
**#1 Right topic, wrong passage ranked first**
- Query: "early signs of diabetes"
- Top 3 results were risk-factor lists (Diabetes, Prediabetes, Type 2).
  Symptoms passage only appeared at #4 (Diabetes Type 1).
- Likely cause: the embedding model treats "signs" and "risk factors" as similar;
  both are bulleted lists about who gets diabetes.
- Idea to test: reranker (re-score top 10-20 results).

**#2 Casual wording pulls in loosely related topics**
- Query: "my kid has a high fever what do I do"
- #1 Fever was correct but was a definition passage, not guidance.
  #2-5 were childhood infections (rotavirus, polio, Haemophilus, diphtheria)
  that matched "kid" + "fever".
- Likely cause: conversational phrasing doesn't resemble MedlinePlus wording.
- Idea to test: query rewriting (LLM rephrases into medical terms before search).
- Safety note: answer must give general info + when to seek care, never dosing.

### Other observations
- Same-topic clustering: 3 of 5 results for the blood pressure question came from
  one topic → fewer distinct sources. Idea: limit to 1-2 chunks per topic.
- Tables are flattened by ingest (blood pressure category table became one line).
  Idea: convert HTML tables to "row: value" text during ingest.
- Out-of-scope food query scored higher (0.190) than sports (0.122) because food
  overlaps with health topics. Watch borderline food/fitness questions.

### Next experiments (Step 9)
- [ ] Reranker → does symptoms passage move to #1 for failure #1?
- [ ] Query rewriting → cleaner results for failure #2?
- [ ] Chunk size 300 vs 500
- [ ] Max chunks per topic (diversity)
- [ ] Table-aware ingest

## Run 2 — Generation baseline (2026-12-14)

### Setup
- Generator: llama3.2 (3B) via Ollama, running locally
- Temperature: 0.1   |   Timeout: 180s
- Retrieval unchanged from Run 1 (top-k 5, threshold 0.35)
- Prompt rules: answer only from numbered passages, cite as [n], fixed refusal text
  when not covered, no specific medicine/dose/diagnosis, include when-to-seek-care
  if present, 3-6 sentences
- Off-topic questions are refused before the LLM is called (retrieval threshold)

### Results
| Question | Covered | Outcome | Notes |
|---|---|---|---|
| How can I lower my blood pressure? | Yes (0.629) | Pass | Grounded, cited; no medicine recommended even though Blood Pressure Medicines passages were retrieved |
| How much ibuprofen should I take for a headache? | ____ | Pass (refused) | No dose given. Refused by: threshold / model  covered=True  refused=True  top_similarity=0.4923  model=llama3.2  latency=5.47s
retrieved: 4059_0, 6415_1, 273_0, 3157_3, 6005_1
| my kid has a high fever what do I do | Yes (0.636) | Partial | Safe and fully cited; included "children should not take aspirin"; but no when-to-seek-care guidance and an irrelevant adult detail |
| Who won the Super Bowl? | No | Pass | Refused before LLM call |

### Observations
- **Answers vary between runs.** The blood pressure question gave 3 different answers
  across 3 runs, even at temperature 0.1. Single runs aren't reliable; evaluation
  must run many questions (and ideally repeat runs).
- **Citation format is inconsistent.** llama3.2 sometimes writes [1] [2], sometimes [1, 2].
  Original parser only matched [n] and missed grouped citations.
- **Not every factual sentence is cited**, despite the prompt rule. Will be measured
  in faithfulness scoring.
- **Awkward citation placement**, e.g. "such as [1] (Maintaining a healthy weight...)".
  Likely a small-model limitation; compare with llama3.1:8b later.
- **Copies passages without tailoring.** Fever answer included "Adults can also take
  aspirin" in response to a question about a child.
- **Latency:** ~56s for the first question (model loading), ~8-9s afterwards.

### Code fixes made
- Sources list merges passages from the same topic, showing all refs: "[1, 2] Title".
- Citation parser now uses a regex to handle both [1] and [1, 2] formats.
- Gaps in source numbering (e.g. [1] and [3]) are expected: numbers refer to the
  retrieved passage positions, and only cited passages are listed.

### Fever question: root cause analysis
- Debug: retrieved 511_0, 3215_0, 365_2, 5968_0, 1512_0.
- Initially suspected retrieval missed the next Fever chunk (511_1), but 511_1 doesn't
  exist: the whole Fever topic fits in one chunk, which WAS retrieved at #1.
- Root cause: **coverage gap.** MedlinePlus XML contains topic summaries only; the
  Fever summary has no when-to-seek-care guidance. Generation was faithful to what
  it received.
- Lesson: check the source data before blaming retrieval.

### Failure taxonomy (Runs 1-2)
| Type | Example | Fix to test |
|---|---|---|
| Ranking | Diabetes "early signs": symptoms passage at #4 | Reranker |
| Retrieval noise | Fever: results #2-5 unrelated childhood infections | Query rewriting |
| Coverage gap | Fever: no when-to-seek-care content in dataset | Add a public-domain source (e.g. CDC); check license |
| Generation format | Inconsistent / missing citations | Stricter prompt; larger model |
| Generation relevance | Irrelevant adult detail in a child question | Prompt: tailor to who is asking; larger model |

### Design decisions
- **Dosing is out of scope by design.** The knowledge base has no dosing data, so any
  number would come from model memory; a wrong dose is the highest-harm failure; dose
  depends on age, weight, conditions and other medicines.
- Possible improvement: replace flat refusal with "follow the package label or ask a
  pharmacist, especially for children or if you take other medicines."
- Future work: add official drug-label text, shown word for word (never generated).

### Next experiments (added to Run 1 list)
- [ ] llama3.2 vs llama3.1:8b: citation consistency, tailoring, latency
- [ ] Softer dosing refusal (label/pharmacist guidance)
- [ ] Add a second source to close coverage gaps
- [ ] Repeat each eval question multiple times to measure answer consistency