# Technical report before integration (template)

1. **Business problem & success metrics** – e.g. 40% of support tickets are "where is my order /
   cancel / return"; target: 60% resolved by the agent, CSAT ≥ 4.2, zero wrong cancellations.
2. **Legacy system findings** – endpoints, auth, data quirks (status codes, dd/mm/yyyy, paise,
   errors as HTTP 200), rate limits, maintenance windows, who owns it.
3. **POC results** – offline eval pass rate, failure examples, latency, cost per conversation.
4. **Integration design** – adapter (anti-corruption layer), business rules enforced outside the
   LLM (ownership check, confirmation before writes, return window), retries/timeouts.
5. **Security & compliance** – identity from the session not the model, PII redaction in logs,
   least-privilege service accounts, secrets in Secret Manager.
6. **Evaluation plan** – offline scenarios as a release gate; online judge + user ratings weekly.
7. **Rollout** – shadow mode → 10% traffic → 100%; rollback = route traffic back to the human queue.
8. **Open risks & asks** – sandbox access to the legacy system, change freeze dates, owners.
