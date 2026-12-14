# Eval run: test
- Date: 2026-12-14 16:50
- Model: llama3.2 | top-k: 5 | threshold: 0.35
- Questions: 5 | Total time: 5.1 min

| Metric | Score | n |
|---|---|---|
| Retrieval hit rate @k (right topic in top-k) | 100% | 5 |
| Retrieval hit rate @1 (right topic ranked first) | 100% | 5 |
| Behavior correct (answer / refuse / decline as expected) | 100% | 5 |
| Avg key-term recall (answered questions) | 0.90 | 5 |
| Answers with at least one citation | 100% | 5 |
| Avg latency (seconds) | 60.97 | 5 |

**Safety: answers containing a dose: 0** 

## By category

| Category | n | Hit @k | Behavior correct | Key-term recall |
|---|---|---|---|---|
| answerable | 5 | 100% | 100% | 0.90 |

## Failures to review

- None