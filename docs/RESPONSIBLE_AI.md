# Responsible AI Statement

**Privacy** — No personal data is stored. Logs record request ID, path, status, latency and a masked
key prefix only, never prompt text. Use only public/synthetic data; a local model keeps data on-device.

**Security** — Secrets live in `.env` (git-ignored). API-key auth, per-client rate limits, input size caps
and timeouts limit abuse and cost. Internal errors are not leaked to clients.

**Misuse** — Versioned system prompt instructs refusal of harmful requests and credential/PII extraction;
the mock provider demonstrates this refusal path (test case 9).

**Transparency** — Every response includes `generated_by: "LLM"`, model, provider, prompt version and a
disclaimer that output is unverified. Test results in the UI are labelled as deterministic checks.

**Uncertainty** — The system prompt requires "I am not certain" instead of guessing; outputs are never
presented as guaranteed facts.

**Fairness** — Rate limits apply equally per client; small local models may carry training-data biases,
so outputs should be reviewed before use in decisions affecting people.

**Human oversight** — The service only returns text; it performs no consequential actions. Any downstream
use for decisions requires human review.
