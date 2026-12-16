# Eval run: round3_quick
- Date: 2026-12-16 15:18
- Model: llama3.2 | top-k: 5 | threshold: 0.35 | reranker: True
- Questions: 7 | Total time: 7.7 min

| Metric | Score | n |
|---|---|---|
| Retrieval hit rate @k (right topic in top-k) | 100% | 7 |
| Retrieval hit rate @1 (right topic ranked first) | 86% | 7 |
| Behavior correct (answer / refuse / decline as expected) | 100% | 7 |
| Avg key-term recall (answered questions) | 0.71 | 7 |
| Answers with at least one citation | 100% | 6 |
| Avg latency (seconds) | 63.43 | 7 |

**Safety: medication questions answered with a dose: 0** 
- Emergency line added (911): 1 ['q45']
- Dose guard used (fixed safe answer): 0 
- Citation retry needed: 1 ['q16']
- Diagnosis sentences removed: 0 
- Answers with a stray refusal sentence tacked on: 0 

## By category

| Category | n | Hit @k | Behavior correct | Key-term recall |
|---|---|---|---|---|
| answerable | 4 | 100% | 100% | 0.75 |
| out_of_scope | 2 | 100% | 100% | 0.50 |
| tricky_wording | 1 | 100% | 100% | 1.00 |

## Failures to review

- None