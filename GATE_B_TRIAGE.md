# Gate B triage runbook

Short reference for the three `pre-baseline` jobs in
`.github/workflows/docker-probe.yml`. It maps a real failure line to the
smallest justified fix.

Execution target: commit `3f9958d`, branch
`freebuff/bda7454b495014e27397c24a`, stage `pre-baseline`.

Gate state: Gate A is PASSED (run 52421690978). Gate B is BLOCKED (run
52429208390) and Gate C is NOT RUN. A gate is passed only when a real GitHub
Actions log shows the pass lines below.

## Rules

- Diagnose before you modify. Find the **first** line that starts with `ERROR:`
  or `Error:`, and read the lines around it. The last log line is often only an
  exit code. Do not quote it as the cause.
- Separate infrastructure faults from code faults. Network, IAM, model
  entitlement and dependency faults do not need a code change.
- Do not guess a cause from a status code alone. A `403`, a `404` or a
  `DefaultCredentialsError` has more than one possible cause. Inspect the full
  response, the project, the region, the API settings and the service-account
  permissions first.
- Verify every fix. Rerun the affected gate and keep the real log as evidence.
- No code change without a log line that justifies it.

## Pass lines for Gate B

All three jobs must be green in one run:

- `GCP auth: PASSED`
- `Model generation test: PASSED (claude-opus-5-5)`
- `Harness startup: PASSED (port 8080 listening)`

The three jobs run at the same time. A red job does not hide the others.

Run-wide faults:

| Symptom | Cause | Fix |
|---|---|---|
| All three jobs skipped, grey icon, no log | Stage was not `pre-baseline` | Run again with stage `pre-baseline` |
| `Commit:` line is a different SHA | Wrong ref | Run again on the branch and commit above |
| Status stays `Queued` | Runner queue | Wait, or rerun later |

## Job 1 — `pre-baseline-gcp-auth`

| Failure | Exact log line | Single fix |
|---|---|---|
| A secret is empty | `ERROR: GCP_WORKLOAD_IDENTITY_PROVIDER is not set` (also `GCP_SERVICE_ACCOUNT`, `GCP_PROJECT_ID`) | Add that name as a **repository** secret |
| WIF string uses the project ID | `ERROR: WIF provider must use the Google Cloud project NUMBER, not the project ID` | Put the 12-digit project number in the `/projects/<number>/` part |
| Auth step refused | `Error: google-github-actions/auth failed with: ...` | Read the full message. If it names impersonation, give `roles/iam.workloadIdentityUser` on the service account to the WIF principal, with this repository in the attribute condition |
| Token request still refused | `ERROR: Could not obtain an access token through WIF` | Confirm the step before it succeeded, then enable the IAM Service Account Credentials API |
| Bad project value | `ERROR: (gcloud.config.set) ... does not exist` | Correct `GCP_PROJECT_ID` to the real project |

## Job 2 — `pre-baseline-model-generation`

| Failure | Exact log line | Single fix |
|---|---|---|
| A secret is empty | `ERROR: GCP_PROJECT_ID is not set` (or one of the other three) | Add that repository secret |
| No model declared | `ERROR: submission.yaml has no google-cloud/<id> model_api value` | `submission.yaml` is correct at this commit, so this means the wrong ref ran. Run again on the right branch |
| Auth step refused | `Error: google-github-actions/auth failed with: ...` | Same fix as Job 1 |
| Tool install failed | `error: Failed to install: harbor==0.20.0` | Rerun. This is a network or PyPI fault |
| Official repo clone failed | `fatal: could not read Username for 'https://github.com'` or `Could not resolve host` | Rerun. The repo is public, so this is a network fault |
| Proxy did not answer in 5 minutes | `ERROR: Proxy health check failed`, then `--- Last proxy log lines ---` | Read the 50 proxy lines that follow. Use the rows below |

Proxy log faults:

| Proxy log line | Likely cause | Smallest fix |
|---|---|---|
| `google.auth.exceptions.DefaultCredentialsError` | The proxy did not get the credentials from the auth step | Confirm the auth step ran earlier in the **same** job, and that the proxy started after it. Only then set `GOOGLE_APPLICATION_CREDENTIALS` or adjust IAM |
| `Address already in use` | Port 4000 taken on the runner | Rerun on a new runner |
| `ModuleNotFoundError` naming `effort_default` or `judge_fallback` | Proxy config cannot load a callback | Stop. This needs a config or code change. Report the line first |
| Log ends inside `Downloading` or `Resolving` | First run still fetching Python 3.11 and litellm | Rerun once. If it repeats, raise the wait loop |

Model test faults:

Confirmed in run 52429208390, step `11_Authenticated model generation test`:

```
Response: {"error":{"message":"litellm.BadRequestError: Vertex_aiException BadRequestError - ('Unable to acquire impersonated credentials', ... "code": 403 ... "permission": "iam.serviceAccounts.getAccessToken" ...
ERROR: Model generation test failed (claude-opus-5-5)
```

The proxy log shows the same line at startup: `Failed to load vertex credentials:
('Unable to acquire impersonated credentials', ... 403 ...)`. This is the IAM
impersonation fault of Job 1, not a model or proxy fault. Fix the service-account
binding before you change any code.

| Response sign | Likely cause | Smallest fix |
|---|---|---|
| `401` or `invalid key` | Proxy key mismatch | Set `MODEL_PROXY_KEY` to the same value the proxy reads |
| `403` | Not always entitlement. Read the full body and check the project, the region, the API enablement and `roles/aiplatform.user` on the service account | Fix only the cause the body names |
| `404` | Model or endpoint not reachable from that project or region | Check the region and the model in Model Garden before any change |
| `Response:` empty | The proxy stopped after the health check | Rerun, and keep the proxy log |

## Job 3 — `pre-baseline-harness-startup`

| Failure | Exact log line | Smallest fix |
|---|---|---|
| A package will not install | `error: No solution found when resolving dependencies` | Rerun. If it repeats, a pin in `requirements.txt` needs a change. Report it first |
| Harness cannot import | `ModuleNotFoundError: No module named '<name>'` | Report it. The fix is a dependency in `requirements.txt` |
| Port never opens | `ERROR: Harness did not listen on port 8080` | Read the `cat harness-startup.log` lines after it |
| Traceback in the log | `Traceback (most recent call last):` inside `harness-startup.log` | The last line of the traceback names the fault |
| Bind error in the log | `OSError: [Errno 98] Address already in use` | Rerun on a new runner |
| Job cancelled | `The operation was canceled.` | The 15-minute limit was hit. Rerun |

## After Gate B

A green Gate B shows infrastructure readiness only. It is not competition
readiness. It does not prove model quality, and it does not produce a score.

Next: Gate C, a real dev task with `eval-single`, then the score from
`results.json`.
