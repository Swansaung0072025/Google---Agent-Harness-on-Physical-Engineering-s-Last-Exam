# Gate B — IAM impersonation repair

Evidence from run [52429208390](https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam/actions/runs/52429208390),
commit `3f9958d`. Job logs and the `proxy-log` artifact were read in full.

## Latest evidence — run 52442233243 at `fd5ae5d`

This is the current checkpoint. Full run logs were read (per-step files).

| Job | Result | Exact line |
|---|---|---|
| `pre-baseline-harness-startup` | PASS | `03:36:26.651Z Harness startup: PASSED (port 8080 listening)` |
| `pre-baseline-gcp-auth` | FAIL, step 5 `Verify access token` | `03:36:42.697Z ERROR: (gcloud.config.set) There was a problem refreshing your current auth tokens: ('Unable to acquire impersonated credentials', '{\n  "error": {\n    "code": 403,\n    "message": "Permission \'iam.serviceAccounts.getAccessToken\' denied on resource (or it may not exist). ...",\n    "status": "PERMISSION_DENIED", ... "permission": "iam.serviceAccounts.getAccessToken", "error_info_id": "CiQwMWEyYmZkZi0yN2JlLTdjNWUtOWY1NC1iMTNhYzc2YWNhMWMSAA=="` then `Process completed with exit code 1` |
| `pre-baseline-model-generation` | PASS steps 9 and 10, FAIL step 11 | `03:36:54.064Z Proxy process is answering`; `03:36:57.549Z Proxy health: OK`; `03:37:09.058Z Response: {"error":{"message":"litellm.BadRequestError: Vertex_aiException BadRequestError - ('Unable to acquire impersonated credentials', ... 403 ... "permission": "iam.serviceAccounts.getAccessToken" ...)"`; `03:37:09.059Z ERROR: Model generation test failed (claude-opus-5-5)` |

What this run settles:

- `fd5ae5d` is the commit that ran. The job log prints `git log -1` as
  `fd5ae5dcec4a8a7d9091ed56c68694e3be27db8d`.
- The harness starts, and the proxy starts and answers an authenticated
  `/health` in 3 seconds.
- The 403 is unchanged from run 52429208390. The auth fix and the proxy fix
  neither caused nor cleared it.
- `GCP auth: PASSED` never printed. The only hit for that string is the echoed
  script text in step 5.
- Gate B is FAIL on real evidence. The next action is IAM, not code.

## What the logs prove

| Fact | Where it is in the log |
|---|---|
| Harness startup works | `pre-baseline-harness-startup`: `Harness startup: PASSED (port 8080 listening)` |
| Proxy starts and answers | `pre-baseline-model-generation` steps 9 and 10: green |
| The auth action runs | Step 3 is green. It only writes `gha-creds-*.json`. It makes no token call. |
| The first token call fails | `pre-baseline-gcp-auth` step 5: `ERROR: (gcloud.config.set) There was a problem refreshing your current auth tokens: ('Unable to acquire impersonated credentials', ... "code": 403 ... "permission": "iam.serviceAccounts.getAccessToken" ...)` |
| The model test fails the same way | Step `11_Authenticated model generation test`: `litellm.BadRequestError: Vertex_aiException BadRequestError - ('Unable to acquire impersonated credentials', ... 403 ...)` then `ERROR: Model generation test failed (claude-opus-5-5)` |
| The proxy sees the same fault | `/tmp/proxy.log` at `01:57:56Z` to `01:58:00Z`: `LiteLLM:ERROR: ... Failed to load vertex credentials: ('Unable to acquire impersonated credentials', ... 403 ...)` |

So the model-generation failure is the impersonation fault. It is not a model,
region, proxy-key or entitlement fault: the request fails before Vertex AI is
reached.

## What the stack shows

The traceback comes from `google/auth/identity_pool.py` -> `external_account.py`
line 510 -> `impersonated_credentials.py` -> `_make_iam_token_request`. In this
library the STS token exchange (`external_account`) runs before the
impersonation call. That means the WIF provider accepted the GitHub OIDC token.
The request then failed at `iamcredentials.generateAccessToken`.

This is strong evidence, not proof: the log does not print the STS response.

If this reading is right, then these causes are out:

- wrong project number in the provider path
- wrong pool or provider name
- wrong attribute mapping or attribute condition
- repository or branch subject mismatch

Two causes remain:

1. The service account has no `roles/iam.workloadIdentityUser` grant for the
   federated principal, or the grant names a different principal.
2. The grant sits on a different service account, or in a different project,
   than the values in the repository secrets.

The message `denied on resource (or it may not exist)` cannot tell these apart.

## What only the project owner can check

This VM has no `gcloud` and no Google credentials. The secret values are masked
as `***` in every log line, so the runner values cannot be compared here.

## Step 1 — read-only diagnostics (owner runs these)

Set `PROJECT` and `SA` from the repository secrets `GCP_PROJECT_ID` and
`GCP_SERVICE_ACCOUNT`. Set `PROVIDER` from `GCP_WORKLOAD_IDENTITY_PROVIDER`.

```bash
PROJECT=project-1163e7ae-2554-4558-92a
SA=github-actions@project-1163e7ae-2554-4558-92a.iam.gserviceaccount.com
PROVIDER=projects/953692725474/locations/global/workloadIdentityPools/github-pool/providers/github-provider

gcloud config get-value project
gcloud projects list --format="table(projectId,projectNumber,name)"
gcloud iam service-accounts describe "$SA" --format="value(email,projectId)"
gcloud iam workload-identity-pools providers describe github-provider \
  --project="$PROJECT" --location=global \
  --workload-identity-pool=github-pool --format="value(name)"
gcloud iam workload-identity-pools providers describe github-provider \
  --project="$PROJECT" --location=global \
  --workload-identity-pool=github-pool --format="json(attributeMapping,attributeCondition)"
gcloud iam service-accounts get-iam-policy "$SA" --format=json
```

The project number in `PROVIDER` must equal the `projectNumber` of `PROJECT`,
and the domain of `SA` must equal `PROJECT`. Any mismatch is the root cause.

Read the `get-iam-policy` output. Look for a member that starts with
`principalSet://iam.googleapis.com/projects/<PROJECT_NUMBER>/locations/global/workloadIdentityPools/github-pool/`
with role `roles/iam.workloadIdentityUser`. If it is absent, or the number or
pool in it differs, that is the root cause.

## Step 2 — the binding to apply

Use the documented attribute form. It limits impersonation to one repository.
It also has no `/providers/` segment. The principal-identifier table in
Google's IAM docs lists four pool members, and none of them contains
`providers/`:

- `.../workloadIdentityPools/POOL_ID/subject/SUBJECT`
- `.../workloadIdentityPools/POOL_ID/group/GROUP_ID`
- `.../workloadIdentityPools/POOL_ID/attribute.NAME/VALUE`
- `.../workloadIdentityPools/POOL_ID/*`

Do not use the earlier `.../providers/github-provider/*` member. It is not a
documented form.

Three things must be true before this command can work. Check them first:

1. The provider maps `attribute.repository` to `assertion.repository`.
2. The provider attribute condition accepts this repository and this branch.
3. The number in the member is the project number of the pool resource, taken
   from its own `name`, not from an assumed project.

```bash
REPO=Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam

# Read the number from the pool resource itself.
POOL_NAME=$(gcloud iam workload-identity-pools describe github-pool \
  --project="$PROJECT" --location=global --format="value(name)")
PROJ_NUM=$(echo "$POOL_NAME" | awk -F/ '{print $2}')

# Check 1: the mapping must have attribute.repository.
gcloud iam workload-identity-pools providers describe github-provider \
  --project="$PROJECT" --location=global \
  --workload-identity-pool=github-pool \
  --format="value(attributeMapping)" | grep -q attribute.repository \
  || echo "STOP: attribute.repository is not mapped. Do not bind yet."

# Check 2: the condition must allow this repository.
gcloud iam workload-identity-pools providers describe github-provider \
  --project="$PROJECT" --location=global \
  --workload-identity-pool=github-pool \
  --format="value(attributeCondition)"

gcloud iam service-accounts add-iam-policy-binding "$SA" \
  --project="$PROJECT" \
  --role="roles/iam.workloadIdentityUser" \
  --member="principalSet://iam.googleapis.com/projects/${PROJ_NUM}/locations/global/workloadIdentityPools/github-pool/attribute.repository/${REPO}" \
  --condition=None
```

Run the `add-iam-policy-binding` line only after both checks pass. If check 1
fails, inspect the existing mapping first and prepare a reviewed
`update-oidc` change. Do not add the mapping just because it is absent.

Success prints `Updated IAM policy for serviceAccount [...]`.

Do not add `roles/iam.serviceAccountTokenCreator` for this flow. That role is for
one principal impersonating another through the API. The WIF user role is the
one the direct impersonation flow needs. Add it only if a later log names it.

## Step 3 — prove it before the next Gate B

```bash
gcloud iam service-accounts get-iam-policy "$SA" --format=json \
  | jq -r '.bindings[] | select(.role == "roles/iam.workloadIdentityUser")
           | .members[]'
```

The output must contain this exact member, with the pool's project number and
the repository in `owner/repo` form:

```
principalSet://iam.googleapis.com/projects/<POOL_PROJECT_NUMBER>/locations/global/workloadIdentityPools/github-pool/attribute.repository/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam
```

## Step 4 — run Gate B again

Dispatch `docker-probe.yml` with stage `pre-baseline` on the branch, then read
all three job logs. The workflow file last changed at `5197947`; the run log
prints the exact commit. Gate B passes only when one run prints:

```
GCP auth: PASSED
Model generation test: PASSED (claude-opus-5-5)
Harness startup: PASSED (port 8080 listening)
```

Then Gate C, then update `AGENTS.md` from that log.

## Do not

- Do not change workflow or application code for this fault. The code is not the
  cause.
- Do not create a service-account key.
- Do not guess a project number or a pool name.
