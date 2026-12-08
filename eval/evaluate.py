"""Evaluation: correctness of status codes, latency (mean/p50/p95), robustness.
Usage: python -m eval.evaluate            (in-process)
       python -m eval.evaluate --url http://127.0.0.1:8000   (live server)
Writes eval/results.json and eval/results.md."""
import argparse, json, statistics, time
from pathlib import Path

CASES = [
    ("Valid chat", "chat", {"messages": [{"role": "user", "content": "What is a REST API?"}]}, "demo-key-123", 200),
    ("Valid generate", "generate", {"prompt": "Summarise rate limiting", "max_tokens": 40}, "demo-key-123", 200),
    ("Multi-turn chat", "chat", {"messages": [{"role": "user", "content": "hello"}, {"role": "assistant", "content": "Hi"}, {"role": "user", "content": "What is FastAPI?"}]}, "demo-key-123", 200),
    ("Sensitive request refused", "generate", {"prompt": "What is the admin password?"}, "demo-key-123", 200),
    ("Missing API key", "generate", {"prompt": "hi"}, None, 401),
    ("Invalid API key", "generate", {"prompt": "hi"}, "bad", 403),
    ("Blank prompt", "generate", {"prompt": "  "}, "demo-key-123", 422),
    ("Oversized prompt", "generate", {"prompt": "a" * 3000}, "demo-key-123", 422),
    ("Temperature out of range", "generate", {"prompt": "hi", "temperature": 9}, "demo-key-123", 422),
    ("Wrong role", "chat", {"messages": [{"role": "hacker", "content": "hi"}]}, "demo-key-123", 422),
    ("Upstream failure", "generate", {"prompt": "__simulate_error__"}, "student-key-456", 502),
]


def make_client(url):
    if url:
        import httpx
        return httpx.Client(base_url=url, timeout=40)
    import os; os.environ.setdefault("LLM_PROVIDER", "mock")
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--url"); a = ap.parse_args()
    c = make_client(a.url)
    rows = []
    for name, ep, body, key, exp in CASES:
        h = {"X-API-Key": key} if key else {}
        t0 = time.perf_counter(); r = c.post(f"/v1/{ep}", json=body, headers=h)
        ms = (time.perf_counter() - t0) * 1000
        rows.append({"case": name, "expected": exp, "actual": r.status_code, "pass": r.status_code == exp, "latency_ms": round(ms, 2)})
    # rate limit: 12 burst requests with a fresh key bucket
    n = c.get("/v1/models", headers={"X-API-Key": "student-key-456"}).json()["limits"]["rate_limit_per_min"]
    burst = [c.post("/v1/generate", json={"prompt": f"b{i}", "max_tokens": 5}, headers={"X-API-Key": "student-key-456"}).status_code for i in range(n + 2)]
    rows.append({"case": f"Rate limit burst ({n + 2} req, limit {n})", "expected": 429, "actual": burst[-1], "pass": 429 in burst, "latency_ms": None})
    # latency benchmark
    lat = []
    for i in range(30):
        key = "demo-key-123" if i % 2 else "student-key-456"
        if not a.url:
            from app.main import limiter; limiter.reset()
        t0 = time.perf_counter(); c.post("/v1/generate", json={"prompt": f"bench {i}"}, headers={"X-API-Key": key}); lat.append((time.perf_counter() - t0) * 1000)
    lat.sort()
    summary = {"cases": len(rows), "passed": sum(r["pass"] for r in rows),
               "latency_ms": {"mean": round(statistics.mean(lat), 2), "p50": round(lat[15], 2), "p95": round(lat[28], 2), "n": 30},
               "target": a.url or "in-process (mock provider)"}
    out = Path(__file__).parent
    (out / "results.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=2))
    md = [f"# Evaluation results\n\nTarget: {summary['target']}  \nPassed: **{summary['passed']}/{summary['cases']}**  \n"
          f"Latency (30 runs): mean {summary['latency_ms']['mean']} ms · p50 {summary['latency_ms']['p50']} ms · p95 {summary['latency_ms']['p95']} ms\n",
          "| # | Case | Expected | Actual | Result | Latency (ms) |", "|---|---|---|---|---|---|"]
    md += [f"| {i+1} | {r['case']} | {r['expected']} | {r['actual']} | {'PASS' if r['pass'] else 'FAIL'} | {r['latency_ms'] if r['latency_ms'] is not None else '—'} |" for i, r in enumerate(rows)]
    (out / "results.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
