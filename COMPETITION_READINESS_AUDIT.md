# Competition Readiness Audit

Date: 2026-12-28. Branch: `freebuff/bda7454b495014e27397c24a`. HEAD: `5db5ad28419a40f55c7fbeb954179c7c06e86cae`.

## Baseline

- Working tree: clean.
- Tests: `pytest tests/` -> 79 passed (2026-12-28).
- Compile: `python3 -m compileall` -> OK.
- Smoke test: not run in this session (no model endpoint available locally).
- `artifacts/`: absent (expected before first eval run).
- `kit check` / `kit artifacts`: not run (need Docker).
- Gate A (dry-run): PASSED. [Run 52421690978](https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam/actions/runs/52421690978), commit `0aa899c`.
- Gate B (pre-baseline): BLOCKED. [Run 52429208390](https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam/actions/runs/52429208390), commit `3f9958d`. Harness startup, proxy start and proxy health are green. Service-account impersonation fails with `iam.serviceAccounts.getAccessToken` 403 in both `pre-baseline-gcp-auth` and `pre-baseline-model-generation`.
- Gate C (baseline): NOT RUN.

Note: the code snapshot below is commit `5db5ad2`. The gate lines above come from
later runs and replace the earlier `NOT RUN` state.
- Official scoring evidence: NOT AVAILABLE. No dev-set run has been made.

## Competition requirements (from official repo /tmp/ple)

- Scoring: each task 0 to 1; dev score is mean over 29 dev tasks; a task without usable artifacts scores 0.
- Constraint-and-objective tasks: `s = 0.4 p + 0.6 G O'`, mean over items. Breaking a hard constraint caps item at 0.4.
- Rubric and checks-judge tasks scored by an LLM judge; local scores vary by judge.
- Artifacts limits: 512 MiB and 10,000 files total; per file 95 MiB; per task folder 256 MiB and 2,000 files.
- `kit check` and `kit artifacts` required before submission. `kit check` needs Docker.
- `submission.yaml` must set `model_api` to a `google-cloud/<id>` model. Current: `google-cloud/claude-opus-5-5` (eligible).
- Harness must bind to `0.0.0.0:$PORT` within 120 s, max 8 concurrent requests.
- No reading own artifacts at run time. No API keys in repo.

## Audit findings

| ID | Area | Severity | Evidence | Root cause | Proposed fix | Verification |
|---|---|---|---|---|---|---|
| A1 | Telemetry | Low | `ple_agent/telemetry.py:record_call` | Failed final calls counted as retries, inflating retries. | Remove retry increment from record_call. | Unit tests pass. |
| A2 | Gates | Critical | Gate A passed in run 52421690978. Gate B blocked in run 52429208390 with `iam.serviceAccounts.getAccessToken` 403. | Gate B needs a correct `roles/iam.workloadIdentityUser` binding on the exact service account and project. | Human fixes the IAM binding, then runs Gate B again, then Gate C. | Real run log with `GCP auth: PASSED`, `Model generation test: PASSED`, `Harness startup: PASSED`. |
| A3 | Evaluation | Critical | No dev run | No Docker, HF_TOKEN, model proxy available in this environment. | Obtain credentials and run eval. | results.json + score. |
| A4 | Verification | Medium | orchestrator._phase7_verify | Constraints are marked unverified; numerical self-checks are fixed constants, not task-specific. | Task-specific verification not yet implemented. | Future dev run. |
| A5 | Model config | Low | model_config.load_model_config | Reads only MODEL_/OPENAI_ env vars; ANTHROPIC_/GEMINI_ aliases documented but not read. | Add fallback reads. | Unit test. |
| A6 | Dependencies | Medium | requirements.txt vs pyproject.toml | openai pinned to 3.76.1; pyproject allows >=1.40.0. Mismatch in intent. | Align pins or keep and document. | Install test. |
| A7 | Integration | Low | STATUS report | FailureTaxonomy, RevisionIntelligence, GeneralizationTester exist but are not called from orchestrator. | Wire when a dev run shows need. | Unit tests. |
| A8 | Workflow | Low | docker-probe.yml upload steps | Harness log folder was not uploaded until commit 5db5ad2. | Fixed in 5db5ad2. | Next eval run. |

## Competitive strengths (code-level)

- 8-phase loop with repair rounds for missing deliverables.
- Provider-independent model client with retries, deadline-aware timeouts, context-overflow handling.
- Unit-aware calculation engine and discipline modules.
- Independent verification engine (numerical, constraints, geometry, deliverables).
- Document intelligence from protocol bytes (PDF, workbook, text, CSV).
- Telemetry metadata only; no secrets in repo.
- Safety gate rejects unsafe deliverables.
- Deadline handling with wrap-up and 320-min agent budget clamp.
- One task per shard to fit GitHub job limit.

## Competitive weaknesses (code-level)

- No real benchmark evidence; all performance claims are unverified.
- Verification phase uses fixed self-checks, not task-specific recomputation.
- Constraints marked unverified, so constraint pass rate is not measured.
- No model routing or adaptive reasoning depth based on measured task performance.
- No ablation evidence for any change.

## Blockers outside this machine

1. Docker daemon (needed by kit check and eval/run.py).
2. HF_TOKEN for the gated dataset.
3. A correct service-account IAM binding for workload identity federation. The five repository secrets are set, and the proxy starts, but impersonation returns 403.
4. A human to dispatch GitHub Actions workflows and to change IAM policy.

## Verdict

Code-level readiness: CONDITIONALLY READY (tests pass, compile OK, but no end-to-end evidence).
Top-1 competitiveness: NOT DEMONSTRATED (no benchmark score exists).