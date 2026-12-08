# Deployment Guide

| Platform | Model | Cost | Use it for |
|---|---|---|---|
| **Vercel** | mock (torch is too large for Vercel functions) | Free | Live demo of the API, UI, auth, validation, rate limiting |
| **Hugging Face Spaces (Docker)** | real Qwen2.5-0.5B on CPU | Free (16 GB RAM) | Live demo with real LLM answers |
| Local (`./run.sh`) | real model | Free | Development, screenshots, evaluation |

## 1. Vercel
1. Go to vercel.com → sign in with GitHub → **Add New → Project** → import this repo.
2. Framework preset: **Other**. Leave build/output settings empty (`vercel.json` handles routing).
3. **Environment Variables** (Settings → Environment Variables):
   | Name | Value |
   |---|---|
   | `API_KEYS` | e.g. `demo-key-123,student-key-456` |
   | `LLM_PROVIDER` | `mock` |
   | `RATE_LIMIT_PER_MIN` | `20` |
   | `REQUEST_TIMEOUT_S` | `25` |
4. **Deploy**. Open `https://<project>.vercel.app/` (UI) and `/docs` (Swagger).

Notes: Vercel functions are serverless, so the in-memory rate limiter and metrics are per-instance and reset
on cold start (documented limitation; production fix = Redis/Upstash). Requests time out at 30 s.

## 2. Hugging Face Spaces (real model)
1. huggingface.co → **New Space** → SDK **Docker** → Blank → hardware **CPU basic (free)**.
2. Push this repo to the Space (or link GitHub):
   ```bash
   git remote add space https://huggingface.co/spaces/<user>/<space-name>
   git push space main
   ```
   Add this header at the very top of README.md for the Space (Spaces require it):
   ```
   ---
   title: LLM Inference Service
   sdk: docker
   app_port: 7860
   ---
   ```
3. Space **Settings → Variables and secrets**: add secret `API_KEYS`.
4. First boot downloads the model (~1 GB); the header shows "loading model…" until ready.

## 3. Render / Railway (alternative)
Use the same `Dockerfile` (`PORT` is read from the environment). Free tiers have 512 MB RAM — enough
for `LLM_PROVIDER=mock`, not for the real model.

## Security checklist
- `.env` is git-ignored; set secrets only in the platform dashboard.
- Change the demo keys before sharing the URL publicly. The UI pre-fills `demo-key-123` for convenience; remove that default for a public deployment.
