import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    def __init__(self):
        self.api_keys = {k.strip() for k in os.getenv("API_KEYS", "").split(",") if k.strip()}
        if not self.api_keys:
            # No .env / API_KEYS set: fall back to demo keys so the app still works, and warn loudly.
            self.api_keys = {"demo-key-123", "student-key-456"}
            print("*** WARNING: API_KEYS not set (no .env?). Using demo keys: demo-key-123, student-key-456", flush=True)
        self.provider = os.getenv("LLM_PROVIDER", "auto").split("#")[0].strip()
        self.ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2:1b")
        self.hf_model = os.getenv("HF_MODEL", "Qwen/Qwen2.5-0.5B-Instruct").split("#")[0].strip()
        self.rate_limit_per_min = int(os.getenv("RATE_LIMIT_PER_MIN", "20"))
        self.max_input_chars = int(os.getenv("MAX_INPUT_CHARS", "2000"))
        self.max_tokens_limit = int(os.getenv("MAX_TOKENS_LIMIT", "512"))
        self.request_timeout_s = float(os.getenv("REQUEST_TIMEOUT_S", "120"))
        self.prompt_version = os.getenv("PROMPT_VERSION", "v2")


settings = Settings()
