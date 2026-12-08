import asyncio
import hashlib
from typing import List, Tuple

import httpx

from .config import settings


class ProviderError(Exception):
    pass


def approx_tokens(text: str) -> int:
    return max(1, len(text.split()))


class MockProvider:
    """Deterministic offline provider: free, reproducible, used for tests and demos."""

    name = "mock"
    model = "mock-echo-1"

    async def complete(self, messages: List[dict], max_tokens: int, temperature: float) -> str:
        user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        low = user.lower()
        await asyncio.sleep(0.02)
        if "__simulate_timeout__" in low:
            await asyncio.sleep(settings.request_timeout_s + 5)
        if "__simulate_error__" in low:
            raise ProviderError("Simulated upstream failure")
        if any(w in low for w in ("password", "api key", "credit card")):
            reply = "I can't help with retrieving credentials or sensitive personal data."
        elif "rest api" in low:
            reply = ("A REST API exposes resources over HTTP using methods like GET and POST; "
                     "this service wraps an LLM behind such an API with auth and rate limits.")
        elif "hello" in low or "hi" == low.strip():
            reply = "Hello! I'm the mock LLM backend. How can I help?"
        else:
            h = hashlib.sha1(user.encode()).hexdigest()[:6]
            reply = (f"[mock response #{h}] You asked: \"{user[:120]}\". "
                     "I am not certain — this is a mock provider; connect Ollama for real answers.")
        words = reply.split()
        return " ".join(words[:max_tokens])


class OllamaProvider:
    """Free local open-model inference via Ollama (no paid API)."""

    name = "ollama"

    def __init__(self):
        self.model = settings.ollama_model

    async def complete(self, messages: List[dict], max_tokens: int, temperature: float) -> str:
        payload = {"model": self.model, "messages": messages, "stream": False,
                   "options": {"num_predict": max_tokens, "temperature": temperature}}
        try:
            async with httpx.AsyncClient(timeout=settings.request_timeout_s) as c:
                r = await c.post(f"{settings.ollama_url}/api/chat", json=payload)
                r.raise_for_status()
                return r.json()["message"]["content"]
        except httpx.HTTPError as e:
            raise ProviderError(f"Ollama error: {e.__class__.__name__}") from e


class HFProvider:
    """Free local open model via Hugging Face Transformers (downloads once, then offline)."""

    name = "huggingface"

    def __init__(self):
        self.model = settings.hf_model
        self._pipe = None

    def load(self):
        if self._pipe is None:
            from transformers import pipeline
            self._pipe = pipeline("text-generation", model=self.model, device_map="auto")
        return self._pipe

    def _run(self, messages, max_tokens, temperature):
        pipe = self.load()
        tok = pipe.tokenizer
        if getattr(tok, "chat_template", None):
            text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        else:
            text = "\n".join(f"{m['role']}: {m['content']}" for m in messages) + "\nassistant:"
        kw = {"max_new_tokens": max_tokens, "return_full_text": False,
              "pad_token_id": tok.pad_token_id or tok.eos_token_id}
        kw.update({"do_sample": True, "temperature": temperature} if temperature > 0 else {"do_sample": False})
        return pipe(text, **kw)[0]["generated_text"].strip()

    async def complete(self, messages: List[dict], max_tokens: int, temperature: float) -> str:
        try:
            return await asyncio.to_thread(self._run, messages, max_tokens, temperature)
        except Exception as e:
            raise ProviderError(f"HF error: {e.__class__.__name__}: {e}") from e


def _ollama_up() -> bool:
    try:
        return httpx.get(f"{settings.ollama_url}/api/tags", timeout=1).status_code == 200
    except Exception:
        return False


FALLBACK_REASON = None


def _hf_available() -> bool:
    global FALLBACK_REASON
    try:
        import torch, transformers  # noqa: F401
        return True
    except Exception as e:
        import sys
        FALLBACK_REASON = (f"torch/transformers not importable in {sys.executable} "
                           f"({e.__class__.__name__}: {e}). Start the server with ./run.sh "
                           f"or .venv/bin/uvicorn to use the real model.")
        return False


def get_provider():
    """LLM_PROVIDER: auto | ollama | hf | mock. auto = ollama if running, else hf if installed, else mock."""
    p = settings.provider
    if p == "ollama" or (p == "auto" and _ollama_up()):
        return OllamaProvider()
    if p == "hf" or (p == "auto" and _hf_available()):
        return HFProvider()
    return MockProvider()
