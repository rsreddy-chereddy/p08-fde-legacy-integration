# P08 · FDE Project: Legacy System → POC → Integration (GCP)

Phase 1 – **Legacy system**: `legacy/legacy_app.py` simulates the client's old order system (odd
codes, dd/mm/yyyy dates, paise, errors as HTTP 200, static key).
Phase 2 – **POC**: a ReAct support agent with order tools (`app/agent.py`), demoed to the "CTO".
Phase 3 – **Integration**: anti-corruption adapter (`app/adapter.py`) with retries, translation and
business rules; ownership checks and confirmation-before-write enforced in tools, not the prompt;
offline eval as a release gate and online eval from production logs + ratings; Docker → Cloud Run.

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

---
Part of a set of 13 GenAI end-to-end projects, written from Krish Naik Academy course outlines.
`libs/aicommon/` is the shared library (settings, LLM factory with `LLM_PROVIDER` = openai, vertex,
databricks or litellm, guardrails, hash-chained audit log, chunking, Qdrant helpers).

Run the offline tests (fake LLMs, in-memory stores): `make install && make test`
