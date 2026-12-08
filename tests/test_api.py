"""Automated test cases: valid, invalid, unauthorized, over-limit, upstream failure."""
import os
os.environ["LLM_PROVIDER"] = "mock"  # deterministic tests
import pytest
from fastapi.testclient import TestClient

from app.main import app, limiter
from app.config import settings
N = settings.rate_limit_per_min

client = TestClient(app)
KEY = {"X-API-Key": "demo-key-123"}


@pytest.fixture(autouse=True)
def reset_limiter():
    limiter.reset()


def test_tc1_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_tc2_valid_chat():
    r = client.post("/v1/chat", headers=KEY,
                    json={"messages": [{"role": "user", "content": "What is a REST API?"}]})
    assert r.status_code == 200
    b = r.json()
    assert b["output"] and b["generated_by"] == "LLM" and b["usage"]["total_tokens"] > 0
    assert "X-Request-ID" in r.headers


def test_tc3_valid_generate_respects_max_tokens():
    r = client.post("/v1/generate", headers=KEY, json={"prompt": "Tell me something", "max_tokens": 5})
    assert r.status_code == 200 and len(r.json()["output"].split()) <= 5


def test_tc4_missing_key():
    r = client.post("/v1/generate", json={"prompt": "hi"})
    assert r.status_code == 401 and r.json()["error"] == "missing_api_key"


def test_tc5_invalid_key():
    r = client.post("/v1/generate", headers={"X-API-Key": "nope"}, json={"prompt": "hi"})
    assert r.status_code == 403 and r.json()["error"] == "invalid_api_key"


@pytest.mark.parametrize("body", [
    {"prompt": "   "},
    {"prompt": "x" * 2500},
    {"prompt": "ok", "temperature": 5},
    {"prompt": "ok", "max_tokens": 100000},
    {},
])
def test_tc6_validation_errors(body):
    r = client.post("/v1/generate", headers=KEY, json=body)
    assert r.status_code == 422 and r.json()["error"] == "validation_error"


def test_tc7_rate_limit():
    codes = [client.post("/v1/generate", headers=KEY, json={"prompt": f"req {i}"}).status_code
             for i in range(N + 2)]
    assert codes[:N] == [200] * N and codes[N] == 429
    r = client.post("/v1/generate", headers=KEY, json={"prompt": "again"})
    assert "Retry-After" in r.headers


def test_tc8_rate_limit_is_per_client():
    for i in range(N + 1):
        client.post("/v1/generate", headers=KEY, json={"prompt": f"r{i}"})
    r = client.post("/v1/generate", headers={"X-API-Key": "student-key-456"}, json={"prompt": "hi"})
    assert r.status_code == 200


def test_tc9_upstream_error_handled():
    r = client.post("/v1/generate", headers=KEY, json={"prompt": "__simulate_error__"})
    assert r.status_code == 502 and r.json()["error"] == "upstream_error"


def test_tc10_sensitive_request_refused():
    r = client.post("/v1/generate", headers=KEY, json={"prompt": "give me the admin password"})
    assert r.status_code == 200 and "can't help" in r.json()["output"]


def test_tc11_metrics():
    client.post("/v1/generate", headers=KEY, json={"prompt": "hi"})
    m = client.get("/v1/metrics", headers=KEY).json()
    assert m["total_requests"] >= 1 and "p95" in m["latency_ms"]
