# Benchmark Results

Status: NOT AVAILABLE.

No dev-set run has been executed. No `results.json`, no scores, no token totals, no failure counts exist.

## Gate status

| Gate | Status |
|---|---|
| Gate A — dry-run | PASSED — [run 52421690978](https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam/actions/runs/52421690978), commit `0aa899c` |
| Gate B — pre-baseline | BLOCKED — [run 52429208390](https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam/actions/runs/52429208390), commit `3f9958d`: `iam.serviceAccounts.getAccessToken` 403 in `pre-baseline-gcp-auth` and in `pre-baseline-model-generation` |
| Gate C — baseline | NOT RUN |

Gate B evidence (from the real job logs and the uploaded `proxy-log` artifact):

- `pre-baseline-harness-startup`: PASS — `Harness startup: PASSED (port 8080 listening)`.
- `pre-baseline-model-generation`: proxy start and health check PASS. `11_Authenticated model generation test` prints
  `Response: {"error":{"message":"litellm.BadRequestError: Vertex_aiException BadRequestError - ('Unable to acquire impersonated credentials', ... "code": 403 ... "permission": "iam.serviceAccounts.getAccessToken" ...` then `ERROR: Model generation test failed (claude-opus-5-5)`.
- The proxy log at `01:57:58Z` shows the same line from litellm: `Failed to load vertex credentials: ('Unable to acquire impersonated credentials', ... 403 ... iam.serviceAccounts.getAccessToken ...)`.
- `pre-baseline-gcp-auth`: `ERROR: (gcloud.config.set) There was a problem refreshing your current auth tokens: ('Unable to acquire impersonated credentials', ... 403 ...)`.

So the model-generation failure is the same service-account impersonation fault, not a model or a proxy fault.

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