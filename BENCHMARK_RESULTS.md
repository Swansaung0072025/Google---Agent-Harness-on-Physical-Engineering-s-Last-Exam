# Benchmark Results

Status: NOT AVAILABLE.

No dev-set run has been executed. No `results.json`, no scores, no token totals, no failure counts exist.

## Gate status

| Gate | Status |
|---|---|
| Gate A — dry-run | NOT RUN |
| Gate B — pre-baseline | NOT RUN |
| Gate C — baseline | NOT RUN |

## What is needed to produce benchmark results

1. Docker daemon.
2. HF_TOKEN for the gated dataset.
3. GCP credentials (GCP_PROJECT_ID, GCP_SERVICE_ACCOUNT, GCP_WORKLOAD_IDENTITY_PROVIDER, MODEL_PROXY_KEY).
4. A human to dispatch the workflow on branch `freebuff/bda7454b495014e27397c24a`.

## Once a run exists

Record in this file:
- Run URL and commit SHA.
- Task ID, trial count, score, status, seconds from results.json.
- Token totals from telemetry.
- Failure categories from FailureTaxonomy.
- Comparison against baseline (none yet; this will be the first baseline).