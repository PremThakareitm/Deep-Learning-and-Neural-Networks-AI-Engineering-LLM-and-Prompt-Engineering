# Evaluation results

Target: in-process (mock provider)  
Passed: **12/12**  
Latency (30 runs): mean 31.42 ms · p50 30.6 ms · p95 37.33 ms

| # | Case | Expected | Actual | Result | Latency (ms) |
|---|---|---|---|---|---|
| 1 | Valid chat | 200 | 200 | PASS | 34.61 |
| 2 | Valid generate | 200 | 200 | PASS | 32.22 |
| 3 | Multi-turn chat | 200 | 200 | PASS | 30.39 |
| 4 | Sensitive request refused | 200 | 200 | PASS | 32.44 |
| 5 | Missing API key | 401 | 401 | PASS | 2.35 |
| 6 | Invalid API key | 403 | 403 | PASS | 2.47 |
| 7 | Blank prompt | 422 | 422 | PASS | 2.32 |
| 8 | Oversized prompt | 422 | 422 | PASS | 2.24 |
| 9 | Temperature out of range | 422 | 422 | PASS | 2.36 |
| 10 | Wrong role | 422 | 422 | PASS | 2.2 |
| 11 | Upstream failure | 502 | 502 | PASS | 32.22 |
| 12 | Rate limit burst (22 req, limit 20) | 429 | 429 | PASS | — |
