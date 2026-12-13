# Project Report — REST API-Based LLM Inference Service

## 1. Problem statement
An LLM prototype needs a controlled backend that handles requests, authentication, errors and
usage limits before other applications can integrate with it safely.

## 2. Objectives
- Design REST endpoints for chat and text generation.
- Implement API-key handling, input validation, rate limiting and consistent error responses.
- Demonstrate inference request/response patterns and basic observability.

## 3. Methodology
1. **Schemas** — Pydantic models (`ChatRequest`, `GenerateRequest`, `InferenceResponse`, `ErrorResponse`) define the contract; FastAPI auto-generates OpenAPI docs.
2. **Backend** — FastAPI app; provider abstraction with a deterministic `MockProvider` (offline, reproducible) and `OllamaProvider` (free local open model via httpx).
3. **Secrets** — keys loaded from `.env` with python-dotenv; `.env` is git-ignored; only `.env.example` ships.
4. **Controls** — max input chars, max tokens, temperature range, max 20 messages; sliding-window per-key rate limit (10/min default); `asyncio.wait_for` timeout; JSON structured logs with request IDs and masked keys.
5. **Testing** — pytest suite + evaluation script covering valid, invalid, unauthorized, over-limit and upstream-failure cases.

## 4. Architecture and data flow
See `docs/architecture.mmd`. Request → observability middleware (request-id, timing, log) → API-key check →
rate limiter → schema validation → orchestrator adds versioned system prompt → provider call under timeout →
response with output, token usage, latency, and an "LLM-generated" label → metrics updated.

| Component | Role |
|---|---|
| Middleware | Request ID, latency header, structured log, metric counters |
| `require_api_key` | 401 missing / 403 invalid |
| `SlidingWindowRateLimiter` | Per-client fairness, 429 + Retry-After |
| Pydantic schemas | Input limits, type & range checks → 422 |
| Orchestrator | Prompt versioning, timeout (504), provider error mapping (502) |
| Providers | Mock (deterministic) / Ollama (local LLM) |
| `/v1/metrics` | Basic observability: status counts, mean/p50/p95 latency |
| Web console | Chat UI, settings, one-click test runner, live metrics |

## 5. Test cases (demonstration)
| # | Case | Expected |
|---|---|---|
| 1 | Valid chat | 200 + output |
| 2 | Valid generate with max_tokens | 200, ≤ max tokens |
| 3 | Missing API key | 401 |
| 4 | Invalid API key | 403 |
| 5 | Blank / oversized / out-of-range input | 422 |
| 6 | 12 requests in a minute (limit 10) | 429 + Retry-After |
| 7 | Rate limits isolated per client | other key still 200 |
| 8 | Upstream provider failure | 502 handled gracefully |
| 9 | Request for credentials | refused |

## 6. Results
See `eval/results.md`. With the mock provider: **12/12 evaluation cases passed**, 15/15 pytest tests passed;
mean latency ≈ 31 ms, p95 ≈ 34 ms (in-process; mock adds a 20 ms simulated delay).
With Ollama, latency is dominated by model generation (hardware-dependent, typically seconds).

## 7. Failure case handled
Provider failure (`__simulate_error__`) → 502 `upstream_error` with request ID; details logged server-side, not leaked
to the client. Slow provider → 504 `upstream_timeout` after `REQUEST_TIMEOUT_S`.

## 8. Limitations
- Rate limiter and metrics are in-memory: reset on restart and not shared across workers (use Redis in production).
- Token counts are approximated by word count.
- API keys are static strings in env; no rotation, hashing or scopes.
- Mock provider produces template answers; real quality depends on the chosen local model.
- No streaming responses.

## 9. Future scope
Redis-backed limiter, hashed keys with per-key quotas, streaming (SSE), Prometheus/OpenTelemetry metrics,
content-safety classifier, response caching, Docker deployment.

## 10. Reflection
Learned: API contracts for LLM services, defence-in-depth ordering (auth → limit → validate → infer),
prompt versioning, and why LLM outputs must be labelled as unverified.
One emerging trend: standardised tool/agent protocols (e.g., MCP) sitting on top of inference APIs like this one.

## 11. Model / prompt details
Provider: mock (`mock-echo-1`) or Ollama (`llama3.2:1b`, configurable). Prompt versions in `app/prompts.py` (current: v2).

## Evidence
- `screenshots/` — UI test run, pytest output, structured JSON log sample
- `demo.ipynb` — executed demo & evaluation notebook (test cases, rate limit, failure case, latency chart)
- `eval/results.md` — evaluation table
- `docs/LLM_Inference_Service_Presentation.pptx` — final presentation

## References
FastAPI docs (fastapi.tiangolo.com); Pydantic docs; Ollama API docs; OWASP API Security Top 10.

## Individual contribution statement
> **Draft — edit before submitting so it reflects exactly what you did.**

I, Prem Thakare, independently completed Major Project 17. My work included: choosing the architecture
(FastAPI gateway with auth → rate limit → validation → inference), configuring and running the service locally,
setting up the local Hugging Face model, running the test suite and evaluation, testing the web console,
reviewing the code and documentation, and preparing the final presentation and demonstration.

**AI assistance (disclosed):** an AI coding assistant (Claude, Anthropic) was used to help generate and debug parts of
the source code, the web UI, tests, documentation and presentation. I reviewed, ran and verified all generated
material, and I can explain every component of the system.
