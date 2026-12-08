@echo off
cd /d %~dp0
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
pip install -q -r requirements.txt
if not "%1"=="mock" pip install -q -r requirements-llm.txt
if not exist .env copy .env.example .env
if "%1"=="mock" set LLM_PROVIDER=mock
set LLM_PROVIDER_SAVE=%LLM_PROVIDER%
set LLM_PROVIDER=mock
python -m pytest -q
set LLM_PROVIDER=%LLM_PROVIDER_SAVE%
start http://127.0.0.1:8000
uvicorn app.main:app --host 127.0.0.1 --port 8000
