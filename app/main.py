import asyncio
import json
import logging
import statistics
import time
import uuid
from collections import Counter
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .prompts import get_system_prompt
from . import providers as _prov
from .providers import ProviderError, approx_tokens, get_provider
from .ratelimit import SlidingWindowRateLimiter
from .schemas import ChatRequest, ErrorResponse, GenerateRequest, InferenceResponse, Usage

# ---------- structured JSON logging ----------
logger = logging.getLogger("llm_service")
logger.setLevel(logging.INFO)
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(h)


def log_event(**fields):
    logger.info(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **fields}))


# ---------- app ----------
app = FastAPI(
    title="REST API-Based LLM Inference Service",
    version="1.0.0",
    description="Controlled backend for LLM inference: API-key auth, validation, "
                "per-client rate limiting, timeouts, structured logs and metrics.",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

limiter = SlidingWindowRateLimiter(settings.rate_limit_per_min)
provider = get_provider()
if _prov.FALLBACK_REASON:
    print("\n*** WARNING: using MOCK provider. " + _prov.FALLBACK_REASON + "\n", flush=True)
METRICS = {"requests": Counter(), "latencies_ms": [], "started": time.time()}


@app.middleware("http")
async def observe(request: Request, call_next):
    rid = request.headers.get("X-Request-ID", uuid.uuid4().hex[:12])
    request.state.request_id = rid
    t0 = time.perf_counter()
    response = await call_next(request)
    ms = round((time.perf_counter() - t0) * 1000, 2)
    response.headers["X-Request-ID"] = rid
    response.headers["X-Response-Time-ms"] = str(ms)
    if request.url.path.startswith("/v1/") and request.url.path not in ("/v1/metrics", "/v1/models"):
        METRICS["requests"][str(response.status_code)] += 1
        if response.status_code == 200:
            METRICS["latencies_ms"].append(ms)
    log_event(request_id=rid, method=request.method, path=request.url.path,
              status=response.status_code, latency_ms=ms,
              client=(request.headers.get("X-API-Key") or "anon")[:4] + "***")
    return response


def err(status: int, error: str, request: Request, detail=None, headers=None):
    body = ErrorResponse(error=error, detail=detail, request_id=request.state.request_id)
    return JSONResponse(status_code=status, content=body.model_dump(), headers=headers)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    details = [{"field": ".".join(str(p) for p in e["loc"][1:]), "msg": e["msg"]} for e in exc.errors()]
    return err(422, "validation_error", request, details)


@app.exception_handler(HTTPException)
async def http_handler(request: Request, exc: HTTPException):
    return err(exc.status_code, exc.detail if isinstance(exc.detail, str) else "error",
               request, headers=getattr(exc, "headers", None))


# ---------- dependencies ----------
def require_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> str:
    if not x_api_key:
        raise HTTPException(401, "missing_api_key")
    if x_api_key not in settings.api_keys:
        raise HTTPException(403, "invalid_api_key")
    return x_api_key


def rate_limit(api_key: str = Depends(require_api_key)) -> int:
    ok, remaining, retry = limiter.check(api_key)
    if not ok:
        raise HTTPException(429, "rate_limit_exceeded", headers={"Retry-After": str(retry)})
    return remaining


async def run_inference(request: Request, messages, max_tokens, temperature, remaining):
    full = [{"role": "system", "content": get_system_prompt(settings.prompt_version)}] + messages
    t0 = time.perf_counter()
    try:
        out = await asyncio.wait_for(provider.complete(full, max_tokens, temperature),
                                     timeout=settings.request_timeout_s)
    except asyncio.TimeoutError:
        raise HTTPException(504, "upstream_timeout")
    except ProviderError as e:
        log_event(request_id=request.state.request_id, event="provider_error", detail=str(e))
        raise HTTPException(502, "upstream_error")
    pt = sum(approx_tokens(m["content"]) for m in full)
    ct = approx_tokens(out)
    return InferenceResponse(
        id=request.state.request_id, output=out, model=provider.model, provider=provider.name,
        prompt_version=settings.prompt_version,
        latency_ms=round((time.perf_counter() - t0) * 1000, 2),
        usage=Usage(prompt_tokens=pt, completion_tokens=ct, total_tokens=pt + ct),
        rate_limit_remaining=remaining,
    )


ERR = {401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 422: {"model": ErrorResponse},
       429: {"model": ErrorResponse}, 503: {"model": ErrorResponse}, 502: {"model": ErrorResponse}, 504: {"model": ErrorResponse}}


# ---------- endpoints ----------
MODEL_STATE = {"ready": not hasattr(provider, "load"), "error": None}


@app.on_event("startup")
async def warmup():
    """Load local model weights in the background so the first request doesn't stall."""
    if hasattr(provider, "load"):
        async def _load():
            try:
                await asyncio.to_thread(provider.load)
                MODEL_STATE["ready"] = True
                log_event(event="model_loaded", model=provider.model)
            except Exception as e:
                MODEL_STATE["error"] = f"{e.__class__.__name__}: {e}"[:300]
                log_event(event="model_load_failed", error=MODEL_STATE["error"])
        asyncio.create_task(_load())


@app.get("/health", tags=["ops"])
def health():
    status = "ok" if MODEL_STATE["ready"] else ("error" if MODEL_STATE["error"] else "loading")
    return {"status": status, "provider": provider.name, "model": provider.model,
            "model_ready": MODEL_STATE["ready"], "error": MODEL_STATE["error"],
            "fallback_reason": _prov.FALLBACK_REASON}


@app.get("/v1/models", tags=["inference"], dependencies=[Depends(require_api_key)])
def models():
    return {"provider": provider.name, "model": provider.model,
            "prompt_version": settings.prompt_version,
            "limits": {"rate_limit_per_min": settings.rate_limit_per_min,
                       "max_input_chars": settings.max_input_chars,
                       "max_tokens": settings.max_tokens_limit,
                       "timeout_s": settings.request_timeout_s}}


@app.post("/v1/chat", response_model=InferenceResponse, responses=ERR, tags=["inference"])
async def chat(req: ChatRequest, request: Request, remaining: int = Depends(rate_limit)):
    if not MODEL_STATE["ready"]:
        raise HTTPException(503, "model_loading")
    msgs = [m.model_dump() for m in req.messages if m.role != "system"]
    if not msgs:
        raise HTTPException(422, "no_user_messages")
    return await run_inference(request, msgs, req.max_tokens, req.temperature, remaining)


@app.post("/v1/generate", response_model=InferenceResponse, responses=ERR, tags=["inference"])
async def generate(req: GenerateRequest, request: Request, remaining: int = Depends(rate_limit)):
    if not MODEL_STATE["ready"]:
        raise HTTPException(503, "model_loading")
    return await run_inference(request, [{"role": "user", "content": req.prompt}],
                               req.max_tokens, req.temperature, remaining)


@app.get("/v1/metrics", tags=["ops"], dependencies=[Depends(require_api_key)])
def metrics():
    lat = sorted(METRICS["latencies_ms"])
    p = lambda q: lat[min(len(lat) - 1, int(q * len(lat)))] if lat else None
    return {"uptime_s": round(time.time() - METRICS["started"], 1),
            "requests_by_status": dict(METRICS["requests"]),
            "total_requests": sum(METRICS["requests"].values()),
            "latency_ms": {"mean": round(statistics.mean(lat), 2) if lat else None,
                           "p50": p(0.5), "p95": p(0.95), "count": len(lat)}}


FRONTEND = Path(__file__).resolve().parent.parent / "frontend" / "index.html"


@app.get("/", include_in_schema=False)
def ui():
    return FileResponse(FRONTEND)
