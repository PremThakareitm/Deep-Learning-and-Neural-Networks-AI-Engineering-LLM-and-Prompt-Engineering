# REST API-Based LLM Inference Service (Major Project 17)

A controlled FastAPI backend for LLM inference with API-key auth, input validation,
per-client rate limiting, timeouts, structured JSON logs, metrics, interactive API docs
and a web console UI. Runs fully offline (mock provider) or with a free local model (Ollama). No paid APIs.

## Features
| Requirement (PDF) | Where |
|---|---|
| Request/response schemas for /chat and /generate | `app/schemas.py` |
| FastAPI backend calling LLM provider / local model | `app/main.py`, `app/providers.py` |
| Credentials in env vars, never committed | `.env.example`, `.gitignore`, `app/config.py` |
| Input limits, per-client rate limiting, timeouts, structured logs | `schemas.py`, `ratelimit.py`, `main.py` |
| Tests: valid, invalid, unauthorized, over-limit | `tests/test_api.py`, `eval/evaluate.py` |
| Interactive API documentation | `/docs` (Swagger), `/redoc` |
| Frontend UI | `frontend/index.html` served at `/` |
| Architecture diagram | `docs/architecture.mmd` |
| Prompt versions | `app/prompts.py` |
| Report / Responsible AI | `docs/REPORT.md`, `docs/RESPONSIBLE_AI.md` |

## Setup & run (one command)
```bash
cd llm_service
./run.sh          # macOS/Linux: creates .venv, installs everything, runs tests, starts server
./run.sh mock     # same, but with the offline stand-in model (no download)
run.bat           # Windows
```
Then open **http://127.0.0.1:8000** (UI) · **/docs** (Swagger) · **/redoc**.

Manual: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt -r requirements-llm.txt && uvicorn app.main:app --port 8000`

### Model providers (`LLM_PROVIDER` in `.env`)
| Value | Behaviour |
|---|---|
| `auto` (default) | Ollama if running → else Hugging Face local model → else mock |
| `hf` | `HF_MODEL` (default `Qwen/Qwen2.5-0.5B-Instruct`, ~1 GB, downloaded once, runs on CPU/Apple Silicon) |
| `ollama` | Local Ollama server (`ollama pull llama3.2:1b`) |
| `mock` | Deterministic offline stand-in (used by tests) |

While weights load, `/health` reports `loading` and inference returns **503 model_loading**.

## Deployment
Live demo on **Vercel** (mock model) or **Hugging Face Spaces** (real model, Docker). See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## API
| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/health` | – | Liveness + provider |
| GET | `/v1/models` | key | Model, prompt version, limits |
| POST | `/v1/chat` | key | Multi-turn chat inference |
| POST | `/v1/generate` | key | Single-prompt generation |
| GET | `/v1/metrics` | key | Request counts by status, latency p50/p95 |

```bash
curl -s -X POST localhost:8000/v1/generate \
  -H "X-API-Key: demo-key-123" -H "Content-Type: application/json" \
  -d '{"prompt":"What is a REST API?","max_tokens":60}'
```
Error format (all errors): `{"error": "rate_limit_exceeded", "detail": null, "request_id": "..."}`

| Status | Meaning |
|---|---|
| 401 | missing_api_key |
| 403 | invalid_api_key |
| 422 | validation_error (blank/oversized input, bad ranges, bad role) |
| 429 | rate_limit_exceeded (+ `Retry-After` header) |
| 502 | upstream_error (provider failed) |
| 503 | model_loading (local model still loading) |
| 504 | upstream_timeout |

## Demo notebook
`demo.ipynb` walks through architecture, 11 test cases, rate limiting, a failure case and a latency chart. Runs in-process (mock) by default; set `BASE_URL` to test the live server. Open with `pip install notebook && jupyter notebook demo.ipynb`.

## Evidence
Screenshots and logs in `screenshots/`, presentation in `docs/`.

## Tests & evaluation
```bash
python -m pytest -q                 # 15 automated tests (forced to mock provider)
python -m eval.evaluate             # writes eval/results.md + results.json
python -m eval.evaluate --url http://127.0.0.1:8000   # against live server
```
In the UI, click **Run all** to execute 9 test cases live.

Test-only triggers in the mock provider: `__simulate_error__` (502), `__simulate_timeout__` (504).

## Configuration (`.env`)
`API_KEYS`, `LLM_PROVIDER` (mock|ollama), `OLLAMA_URL`, `OLLAMA_MODEL`, `RATE_LIMIT_PER_MIN`,
`MAX_INPUT_CHARS`, `MAX_TOKENS_LIMIT`, `REQUEST_TIMEOUT_S`, `PROMPT_VERSION`.

## Data
No dataset is used for training. All test inputs are synthetic and written for this project.
