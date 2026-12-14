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