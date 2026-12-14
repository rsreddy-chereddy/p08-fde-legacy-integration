# P08 · FDE Project: Legacy System → POC → Integration (GCP)

> A forward-deployed-engineer project in three phases: simulate a client's legacy order system, demo a support-agent POC, then integrate it safely and deploy to Cloud Run.

![Python](https://img.shields.io/badge/python-3.11-blue)
![Tests](https://img.shields.io/badge/tests-offline%20%E2%9C%93-brightgreen)
![Status](https://img.shields.io/badge/status-portfolio%20project-informational)

## Overview

Real client systems are messy. Phase 1 simulates a legacy order system with odd codes, dd/mm/yyyy dates, amounts in paise, errors returned as HTTP 200 and a static key. Phase 2 is a ReAct support agent with order tools, built as a POC for the client's CTO. Phase 3 integrates it properly: an anti-corruption adapter with retries, translation and business rules; ownership checks and confirmation-before-write enforced in the tools rather than the prompt; an offline evaluation as a release gate and online evaluation from production logs. Both services deploy to Cloud Run.

## Architecture

```mermaid
flowchart LR
    C["Customer"] --> API["Support API"] --> AG["ReAct agent"] --> TL["Order tools<br/>ownership + confirm-before-write"]
    TL --> ACL["Anti-corruption adapter<br/>retries, translation, rules"] --> LEG["Legacy order system"]
    API -.logs + ratings.-> ON["Online eval"]
    OFF["Offline eval<br/>release gate"] -.-> API
```

## Highlights

- Legacy system simulator with realistic quirks to integrate against
- ReAct support agent whose safety rules live in the tools, not only in the prompt
- Anti-corruption adapter: retries, data translation and business rules
- Offline evaluation as a release gate plus online evaluation from production turns and ratings
- Two Cloud Run services sharing a secret from Secret Manager; technical report template

## Tech stack

| Area | Tools |
|---|---|
| Agent | LangGraph ReAct, Vertex AI Gemini / OpenAI |
| Integration | httpx adapter with retries |
| Evaluation | Offline and online evaluators |
| Serving | FastAPI |
| Cloud | GCP Cloud Run, Secret Manager |

## Repository layout

| Path | Purpose |
|---|---|
| `legacy/legacy_app.py` | Phase 1: legacy order-system simulator |
| `app/agent.py` | Phase 2: ReAct support agent and tools |
| `app/adapter.py` | Phase 3: anti-corruption adapter |
| `app/api.py` | Chat API |
| `eval/` | Offline and online evaluation |
| `docs/` | Technical report template |
| `scripts/` | Cloud Run deploy and cleanup |
| `libs/aicommon/` | Shared library (see below) |
| `tests/` | Offline tests |

## Quick start

Requires Python 3.11+. Copy `.env.example` to `.env` and fill in the provider keys you use.

```bash
pip install -e libs/aicommon[all] && pip install -r requirements.txt
cp .env.example .env
uvicorn legacy.legacy_app:app --port 9100 &           # legacy simulator
uvicorn app.api:app --port 8080
curl -X POST localhost:8080/chat -H 'X-Customer-Id: C77' -H 'Content-Type: application/json' \
  -d '{"thread_id":"t1","message":"Where is my order O1001?"}'
python -m eval.offline_eval && python -m eval.online_eval /tmp/turns.jsonl
PYTHONPATH=. pytest -q tests
# Deploy both services
PROJECT_ID=... bash scripts/deploy_cloud_run.sh p08-legacy-oms "SERVICE=legacy" "LEGACY_KEY=legacy-key:latest"
PROJECT_ID=... bash scripts/deploy_cloud_run.sh p08-support-agent \
  "LLM_PROVIDER=vertex,LLM_MODEL=gemini-2.0-flash,GCP_PROJECT=$PROJECT_ID,LEGACY_URL=<legacy-url>" "LEGACY_KEY=legacy-key:latest"
bash scripts/cleanup_cloud_run.sh p08-support-agent && bash scripts/cleanup_cloud_run.sh p08-legacy-oms
```

If the legacy service is private, the agent must send a Google ID token; for the demo, deploy the
simulator with `--allow-unauthenticated` behind the shared `LEGACY_KEY`.

## Tests

The test suite runs fully offline with fake LLMs and in-memory stores, so no API keys or cloud resources are needed.

```bash
make install && make test
```

## Shared library

`libs/aicommon/` is a small shared package used across the series: typed settings, an LLM factory (`LLM_PROVIDER` = `openai`, `vertex`, `databricks` or `litellm`), guardrails, a hash-chained audit log, chunking helpers and Qdrant utilities.

## About

Part of a 13-project series of end-to-end GenAI systems built by [@rsreddy-chereddy](https://github.com/rsreddy-chereddy), following Krish Naik Academy course outlines. All sample data is synthetic.
