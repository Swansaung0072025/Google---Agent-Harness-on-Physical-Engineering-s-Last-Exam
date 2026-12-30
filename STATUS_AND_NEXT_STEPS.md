# PLE Competition — Status & Next Steps

## Where the entry stands

The harness now runs a complete task with a scripted model and a local
directory standing in for the task container. The earlier version could not:
its WebSocket session never started a protocol reader, and every tool call
failed before it reached the container. Those defects are fixed and covered by
tests. No dev-set run has been made yet, so there are no dev scores, token
totals or failure counts.

| Check | Result |
|-------|--------|
| `pytest tests/` | Passed locally after the CircleCI accounting correction (see commit log) |
| `python scripts/smoke_local.py` (real server + fake evaluator) | PASS: done frame, deliverable written by the tool loop, logs and usage frames |
| `submission.yaml` model | `google-cloud/claude-opus-5-5` (valid sponsored id) |
| `artifacts/` | Not generated (needs Docker + HF_TOKEN) |
| `kit check` / `kit artifacts` | Not run here (needs Docker) |
| Writeup figures | One: `writeup/figures/architecture.svg`, plus the cover. No result figures until a dev run exists |
| Dev scores, token totals, failure counts | None yet: they need the dev run |

## Harness compliance fixes after 8a824b5

- `serve.py`, `ple_agent/orchestrator.py` and `ple_agent/mcp_client.py` no
  longer write the task instruction, file names, deliverable paths, model
  error text or a traceback to the trial log. Official agent guide: "Never log
  or retain copies of task content, including hidden test tasks."
- `ple_agent/model_client.py` marks the first and newest message with
  `cache_control` for Claude models, as the official guide and sample harness
  require. The stored conversation is not changed.
- `ple_agent/model_config.py` defaults to the official effort: `max` for
  Claude and GLM, `high` for the other models. `submission.yaml` no longer
  forces `high`, so the declared Claude Opus 5.5 runs at `max` unless
  `REASONING_EFFORT` overrides it.
- `_phase3_evidence` now registers a revision from every project file name
  that has a revision token, before any read or extraction skip. The old
  block was outside the loop and registered only the last extracted file. The
  revision pattern is now word-bounded, so `survey.pdf` no longer matches the
  letter `v`.
- Tests: 145 passed locally (6 new tests in 4a5f8fb plus 1 in the review fix).
  Official `kit validate` on this repo: `ok: ple-engineering-agent,
  google-cloud/claude-opus-5-5 (Claude Opus 5.5); egress none`. Local smoke
  test and CircleCI validator pass. No model call and no real evaluation were
  run.

## What changed in the harness

- `serve.py` uses `taskbridge.run`, which owns the reader task, cancellation and the `done` frame.
- The tool loop sends valid OpenAI tool messages (assistant turn with `tool_calls` first), runs calls concurrently, and never aborts on one failed call.
- Container access uses the real protocol API: `exec` results, `read_result` + base64, `write_file` size, `http` bytes.
- Missing deliverables trigger up to two explicit repair rounds. No placeholder files are ever written.
- Documents are parsed in memory from bytes read through the protocol (PDF, workbook with named ranges, text, CSV).
- MCP traffic uses bytes bodies and accepts JSON or server-sent events.
- Token usage is reported to the evaluator with each successful model call.
- Deadline handling: wrap-up starts only when less than 240 s remain and the task budget is above 480 s, so a short task is not forced into wrap-up.

## CircleCI Free expansion (after 38fce59)

State: local only. No push, no dispatch, no CircleCI run. Gates did not change.

### Verified CircleCI facts (2026-12-30, official pages)

- Free plan: 30,000 credits/month, 5 active users, 30 concurrent job runs,
  2 GB storage, 1 GB network. Pricing page Free card: no credit card
  required. Free-plan matrix lists Linux VM / Remote Docker (x86) Large as
  available. Price list: Large = 4 vCPU, 15 GB RAM, 150 GB disk,
  20 credits/min. Configuration reference: Free maximum job runtime is
  1 hour.
- Open source: the CircleCI open-source page says organizations on its
  open-source plan get up to 400,000 credits/month for Linux, Arm and Docker
  builds. The pages read do not say a separate manual request is always
  required, and do not state the exact activation path. Not verified in an
  account and not activated.
- Not verified: this repository's CircleCI eligibility, whether the 400,000
  credits arrive automatically after connecting, what happens when free
  credits run out, and actual credit use.

### Credit math (corrected)

| Allowance | Rate | Minutes | Full 60-minute jobs |
|---|---|---|---|
| 400,000 credits/month (open source) | 5 credits/min (small Docker) | 80,000 | 1,333 |
| 400,000 credits/month (open source) | 20 credits/min (Linux VM Large) | 20,000 (333.3 h) | 333 |
| 30,000 credits/month (Free default) | 20 credits/min (Linux VM Large) | 1,500 (25 h) | 25 |

The advertised 80,000 minutes is for the 5 credits/min small Docker class.
Do not report it as Linux VM Large time.

### New optional CircleCI config

`.circleci/config.yml` runs one `verify` job on the `machine` executor,
`resource_class: large`, Docker used directly. It does diagnostics, Docker
daemon check, dependency install, `pytest tests/ -q`, config/workflow
validation, local smoke test, resource measurement, task classification,
`sha256sum` integrity check and `store_artifacts`. A `serial-group` stops two
pipelines from running at once. It does **not** run `eval/run.py`: the 60-min
Free limit is below the 360-min official task limit, so a shorter run could
not be an official result. No secrets are used. The GitHub Actions workflow
is unchanged; `runner-check` accepts only `platform: github` entries.
`scripts/check_circleci_config.py` enforces these rules.

### Classification with infrastructure and runtime separated

`scripts/classify_tasks.py` now reports infrastructure eligibility (CPU, RAM,
disk, Docker) and runtime eligibility (runner max job time vs the 360-min
official task limit). Final status is NOT SUPPORTED when runtime fails.

| Runner | Infra fully | Infra partial | Infra not | Runtime supported | Final fully |
|---|---|---|---|---|---|
| `ubuntu-latest` | 0 | 15 | 14 | 29 | 0 |
| `circleci-linuxvm-large` | 0 | 29 | 0 | 0 | 0 |

On CircleCI the 150 GB disk fits every task, including world tasks. With
no exact task values, the 4 CPU / 15 GB upper bound fails every task's
infrastructure, and the 60-min limit fails runtime for all 29. A small task
with exact values can pass infrastructure but still fails runtime. No task
is fully supported for an official run on CircleCI Free.

### Other free platforms checked

None is confirmed to meet 6+ CPUs, 16.25+ GB RAM, 30+ GB disk, Docker and
6-hour jobs with no card. Azure Pipelines: Microsoft-hosted agents are 2 CPU /
7 GB / 14 GB SSD; public projects are retired; the private free tier is 60 min
per job and 1,800 min/month; 360-min jobs need paid parallel jobs (Microsoft
Learn, 2026-12-30). GitHub Codespaces: 120 hours compute time and 15 GB-month
on GitHub Free; overage is billed to the personal account (GitHub Docs).
GitLab Free: hosted Linux runners are 2 vCPU / 8 GB / 30 GB default and
4 vCPU / 16 GB / 50 GB medium; 8 vCPU / 32 GB / 100 GB is paid; 400 compute
minutes/month, no card (GitLab Docs and pricing page, 2026-12-30). Hugging
Face Spaces: free CPU Basic is 2 vCPU / 16 GB; 8 vCPU / 32 GB costs USD
22/month. Oracle Cloud
Always Free lists Arm Ampere A1 and Block Volume, needs a card for identity
checks, may suspend idle accounts after 30 days, and the USD 300 trial is
promotional and excluded; exact shape limits were not in the page text read.
Kaggle and Colab have no nested Docker. See `CLOUD_RUNNER_AUDIT.md`.

### Model and judge

Verified on 2026-12-30 from `google-research/ple` at `40357c9` and the
competition agent guide:

- For the hidden test set, the organizers serve the declared
  `google-cloud/<id>` model. `kit/models.py` says "Served by the organizers on
  Google Cloud, at their cost." The agent guide says the evaluator injects a
  per-submission key, and the serve container reaches only that model's
  endpoint.
- For local dev runs, `kit/model_proxy/start.sh` uses Vertex AI in the
  participant's own Google Cloud project, billed to that project
  (`docs/models.md`). `eval/README.md` also accepts any OpenAI-compatible
  `JUDGE_BASE_URL`/`JUDGE_API_KEY` as the local judge; `JUDGE_MODEL` defaults
  to `claude-opus-5-5`. Local-only own models are allowed for dev runs but are
  not valid submission models.

So official Stage 2 scoring does not bill participant model calls. Gate B and
Gate C are local checks: they still need a local model proxy or a local-only
model, Docker, and the Hugging Face dataset. No zero-cost local model/judge
route is verified here, so Gate B remains BLOCKED and Gate C remains NOT RUN.
No model call has been made or verified.

### CircleCI run status

NOT RUN. No CircleCI organization exists for this repository and no job has
run. First executable action: the owner connects the public repository to a
CircleCI Free-plan organization with no payment information, records the
credit balance in Plan Overview, then runs the `verify` job and reads the
`circleci-results` artifacts, including `usage.txt`. Expected charge:
USD 0.00. Stop if any card, upgrade or paid-usage prompt appears.

## Runner eligibility and global queue correction (after 5197947)

### Runner eligibility (verified)

- The GitHub API reports the repository owner `Swansaung0072025` as type
  `User`, not an organization. The repository is public.
- GitHub Docs state that larger runners are only available for organizations
  and enterprises on GitHub Team or GitHub Enterprise Cloud plans. They are
  paid. This personal account cannot use a GitHub-hosted larger runner, and
  the USD 0 rule excludes paid runners.
- GitHub Docs list the free standard public runner `ubuntu-latest` as
  4 CPUs, 16 GB RAM and 14 GB SSD, with free and unlimited use on public
  repositories. This is the only confirmed available runner.
- No self-hosted runner is configured. The cloud-only rule excludes the
  laptop, WSL2 and local Docker. No runner label is invented.
- `config/runners.json` lists `ubuntu-latest` as the only GitHub runner
  (available and confirmed). A CircleCI entry was added later; see the
  CircleCI section above. The `runner-check` job runs before `probe`,
  `eval-plan`, `eval-single` and `eval-shard`. It fails with a clear error
  when the input label is not a configured GitHub label or not available.

### Task-aware resource checks

`scripts/check_runner_resources.py` now accepts `--task <id>` (repeatable).
The task demand comes from `config/task_resources.json` when exact values are
known. Without an entry, it uses the official upper bounds: 4 task CPUs plus
2 serve CPUs, 12 GB task memory plus 4.25 GB serve and egress, and 10 GB base
disk plus 17 GB world image for `rubric` tasks. The dataset is gated, so no
`task.toml` values are recorded yet and all 29 tasks use upper bounds.
`eval-single` and `eval-shard` run this check for the selected task before
starting the run.

`scripts/classify_tasks.py --runner ubuntu-latest` reports for the 29 dev
tasks: 0 FULLY SUPPORTED, 15 PARTIALLY SUPPORTED (non-rubric: disk fits, exact
CPU and RAM are unknown and the upper bound does not fit) and 14 NOT SUPPORTED
(rubric tasks need about 27 GB disk; the official README says 12 rubric tasks
use world images, so this is conservative until exact metadata exists). The
full dev set is NOT SUPPORTED on the confirmed free runner: the largest slot
needs 6 CPUs, 16.25 GB RAM and about 27 GB free disk.

### Global concurrency

The workflow now has a workflow-level group:

```yaml
concurrency:
  group: ple-evaluation-pipeline
  cancel-in-progress: false
  queue: max
```

Only one pipeline run is active at a time. `queue: max` keeps up to 100
pending runs and does not replace an older pending run. The job-level
`ple-task-<task>` locks stay in place, so a task still cannot run twice at
once. Inside the active run, `eval-shard` still starts at most four matrix
jobs (`max-parallel: 4`). Tests cover the global group, the shared task locks
and the runner checks.

### Cost and cloud options

- GitHub Actions standard public runner: USD 0. This is the only platform
  wired into the workflow.
- CircleCI pricing page: open-source projects can get up to 400,000 credits
  per month on Linux, Arm and Docker. That is 80,000 minutes only at the
  5 credits/min small Docker class; at 20 credits/min for Linux VM Large it
  is 20,000 minutes (about 333 full 60-minute jobs). See the corrected credit
  math above. No CircleCI config has run.
- Kaggle Notebooks and Google Colab Free: no nested Docker for the official
  PLE evaluator. Colab FAQ confirms free use with up to 12-hour sessions
  depending on availability. They are for non-Docker experiments only.
- Official Stage 2 evaluation serves the declared `google-cloud` model at the
  organizers' cost (`kit/models.py`; competition agent guide). Local dev runs
  use a proxy billed to the participant's own GCP project, or a local-only
  model. A zero-cost local dev model/judge route is not verified. Do not use
  billable Vertex AI without approval.

See `CLOUD_RUNNER_AUDIT.md` for the full evidence and next actions. Gate
statuses did not change: Gate A PASSED, Gate B BLOCKED, Gate C NOT RUN. No
push, dispatch or IAM change was made.

## Pre-evaluation audit at 5197947

### Per-task concurrency

The workflow has no workflow-level concurrency group. A group keyed by
`shard_tasks` gave overlapping batches different keys, so two batches that
share a task could run it at the same time; the same applied to `eval-single`
against `eval-shard`.

Each evaluation job now has a job-level lock:

- `eval-single`: group `ple-task-${{ github.event.inputs.task_id }}`.
- `eval-shard`: group `ple-task-${{ matrix.task }}` (evaluated per matrix job).
- Both use `cancel-in-progress: false` and `queue: max`.

The lock is the same string for both stages and for any batch that contains
the task. Two overlapping batches, an `eval-single` and an `eval-shard`, and
two full-set dispatches all queue on the shared task instead of running it
twice. `queue: max` holds up to 100 pending jobs per group; the default
`single` queue replaces the older pending job, so it could silently skip a
task. `fail-fast: false` keeps other matrix jobs running when one fails.
`overwrite: true` on the eval artifact uploads lets a rerun replace the stable
per-task artifact name instead of failing on a name conflict.

Tests: `tests/test_workflow_concurrency.py` renders the lock expressions for a
single run, overlapping batches and two full-set dispatches. It checks that
the shared task maps to one group, that all 29 tasks have distinct groups,
and that `queue: max`, `fail-fast: false` and `overwrite: true` are set. No
dispatch has run since this change, so live GitHub queue behavior has no run
evidence yet.

### Runner feasibility

Official requirements from `google-research/ple` at `40357c9`
(`eval/README.md`):

- A task container uses 2 to 4 CPUs and 4 to 12 GB of memory, plus 2 CPUs and
  4.25 GB for serve and egress. The largest dev task slot is 6 CPUs and
  16.25 GB.
- About 10 GB of free disk is needed for base images, plus room for world
  images (12 rubric tasks, about 17 GB each). One eval job runs one task, so
  it needs about 27 GB of free disk.

GitHub-hosted runner specs (GitHub docs): `ubuntu-latest` has 4 CPUs, 16 GB
RAM and a 14 GB SSD. It fails all three checks. The GitHub-hosted 8-vCPU
larger runner has 8 CPUs, 32 GB RAM and a 300 GB SSD and passes all three.
`max-parallel: 4` sets the number of jobs; it does not add resources to a
runner.

The `probe` stage now measures CPU, RAM, free disk on the Docker root and
Docker daemon availability, writes `probe-results/checks.txt`, and fails with
`Runner feasibility: INSUFFICIENT` when the runner is too small. The workflow input `runner` (default `ubuntu-latest`) selects the runner for
`probe`, `eval-single` and `eval-shard`.

The probe has NOT RUN on GitHub yet, so actual runner values are unmeasured.
Do not start a full-set dispatch before `probe` passes on the chosen runner.
The script is tested locally with the documented standard and larger runner
values (`tests/test_runner_resources.py`).

### Static validation

- actionlint 1.7.12 with shellcheck 0.12.0 reports 0 errors on
  `.github/workflows/docker-probe.yml` with one targeted ignore:
  `unexpected key "queue" for "concurrency" section`. GitHub documents
  `queue: max`, but actionlint 1.7.12 does not list the key yet.
- All 47 `run:` blocks pass `bash -n`.
- Shellcheck issues in existing steps are fixed: `echo | grep -q` under
  `pipefail` now uses here-strings, unused loop counters are `_`, and
  `$GITHUB_WORKSPACE` is quoted.
- `git diff --check` passes.

### Official documentation corrected

Verified from `google-research/ple` at `40357c9`:

- `docs/models.md` lists 12 Google-sponsored models, not 11. `AGENTS.md` now
  says 12.
- `uv run python eval/run.py --artifacts <submission dir>` is a supported
  offline artifact grader. The harness does not run; rubric and checks-judge
  tasks still call the judge. `TOP1_STRATEGY.md` and `GATE_C_RUNBOOK.md` now
  give the exact command.

Gate statuses did not change: Gate A PASSED, Gate B BLOCKED, Gate C NOT RUN.

## Artifact manifest merge in submission-check (commit de0d9da)

The `Import artifacts from eval runs` step no longer keeps the first run's
`artifacts/manifest.json` and skips the rest. That old behavior dropped the
entries of every later run, so a merged `artifacts/` would hold task folders
with no manifest entry.

The step now skips a whole copy of `manifest.json` and calls
`scripts/merge_manifest.py` once for each imported run. The script merges the
`tasks.<id>` entries of that run into `artifacts/manifest.json`.

Rules the merge enforces:

- Every task folder copied from a run must have a `tasks.<id>` entry in that
  run's `manifest.json`. If it does not, the merge stops and the workflow fails.
- `harness.tree` must match the kept value. A different value fails the merge
  and prints `ERROR: harness.tree differs: kept X, run N has Y`.
- `dev_set` must match the kept value. A different value fails the merge and
  prints `ERROR: dev_set differs: kept X, run N has Y`.
- `tasks.<id>.tree` must equal that run's `harness.tree`. If it does not, the
  merge stops.
- A task that is already recorded is kept when its entry is identical. A
different entry fails the merge and leaves the file unchanged.
- A task folder with no entry yet prints `warning: no manifest entry yet for:
  ...`. This is a warning, not an error, because one eval run covers one task
  and merges are incremental. `scripts/check_artifact_coverage.py` stays the
  hard gate on full dev-set coverage.
- A run with task folders but no `manifest.json` stops the import.

A successful merge prints `manifest.json: N task(s) recorded in artifacts/`, or
`manifest.json: unchanged (N task(s) recorded)` when every entry was already
there.

Tests: `tests/test_merge_manifest.py` has 9 tests. The full suite passed 88
tests at `de0d9da`. The workflow YAML parses and `bash -n` on the import step
passes. No eval run has been imported, so this merge has no live GitHub Actions
evidence yet. No gate status changes.

## Official PLE audit results (Dec 27, 2026)

Official repo cloned at /tmp/ple-official (google-research/ple).

### Submission validation
- submission.yaml: PASSES official spec validation.
- taskbridge.py: IDENTICAL to official sample.
- requirements.txt: all 8 package versions exist on PyPI.
- LICENSE: Apache 2.0 confirmed.
- All 20+ Python modules import cleanly.

### Environment audit
- Docker: NOT available. No sudo, no root. Cannot install.
- HF_TOKEN: NOT set. Dataset is gated (auto). Access requires request + token.
- MODEL_PROXY_URL/KEY: NOT set. No model credentials.
- gcloud: NOT configured. No Google Cloud project.
- Pre-downloaded tasks: NONE found.
- Harbor: NOT installed (uv tool install harbor==0.20.0 --with websockets).

### What is blocked
- kit check (requires Docker daemon)
- eval/run.py (requires Docker + HF_TOKEN + model proxy)
- Model benchmarking (requires model proxy)
- Artifact generation (requires eval/run.py)

### What can proceed without external access
- Code audit against official protocol (done)
- Research documents (done)
- Unit tests (61 pass)
- Smoke test (5/5 pass)

## Capability status — verified integration matrix (be23225)

The earlier text in this file said some modules were both integrated and not
integrated. That was wrong. This table comes from a code read of
`ple_agent/orchestrator.py` at `be23225`. "Called" means a call exists in the
orchestrator code path, not only an import or a constructor call.

| Module | Implemented | Called from orchestrator | Tested independently | Tested end-to-end with a real model | Shown to raise a PLE score |
|---|---|---|---|---|---|
| `orchestrator.py` 8-phase loop | Yes | Entry point | Yes, scripted model (`tests/test_orchestrator_loop.py`) | No | No |
| `model_client.py` | Yes | Yes, through `_call_model` | Yes, mocked endpoint | No | No |
| `document_intelligence.py` | Yes | Yes, Phase 3 | Yes | No | No |
| `verification/` (`run_all`) | Yes | Yes, Phase 7 | Yes | No | No |
| `verification/safety_gate.py` | Yes | Yes, Phase 7 | Yes | No | No |
| `verification/quality_review.py` | Yes | Yes, Phase 7 adversarial review | Yes | No | No |
| `verification/constraints.py` | Yes | Constraints added, then marked unverified | Yes | No | No |
| `verification/numerical.py` | Yes | Fixed self-checks only, not task values | Yes | No | No |
| `verification/geometry.py` | Yes | Yes, `.ifc`, `.dxf`, `.step` in inventory | Yes | No | No |
| `engineering/structural.py` | Yes | Fixed self-checks in Phase 7 only | Yes | No | No |
| `engineering/civil.py`, `electrical.py`, `mechanical.py` | Yes | No, tests only | Yes | No | No |
| `failure_taxonomy.py` | Yes | Yes: `classify` on missing deliverables, failed constraints and safety; summary logged | Yes | No | No |
| `revision_intelligence.py` | Yes | `register_revision` on file names with a rev token; summary logged; output does not change later phases | Yes | No | No |
| `generalization_test.py` | Yes | No, constructor only | Yes | No | No |
| `knowledge_base.py` | Yes | `save()` at the end only; `add` and `search` are not called | Yes | No | No |
| `difficulty_scorer.py` | Yes | `score` in Phase 1, logged only; it does not change reasoning depth or budget | Yes | No | No |

Open gaps this audit confirms, with no score evidence yet:

- Constraint verification is not task-specific. Constraints are marked
  unverified, so a constraint pass rate from a real run will not measure them.
- Adaptive reasoning effort is not wired. The difficulty score is logged only.
- The civil, electrical and mechanical helpers are not called in a task run.
- GeneralizationTester and the knowledge base add/search path are dead code in
  the orchestrator.
- No module has real-model or score evidence. Do not claim any performance
  gain before a Gate C run.

### Removed or deferred
- Task 6: Graceful degradation (partial-file writing removed from orchestrator)
- Task 10: Checkpoint and resume (phase-skipping removed; module deleted)

### Awaiting Docker/credentials and real evaluation
- Smoke test: pass at `be23225` (local scripted model, real server and fake evaluator)
- Unit tests: 97 pass at `be23225`
- Kit check (requires Docker)
- Dev-set artifacts via eval/run.py (requires Docker + HF_TOKEN)
- 29 public dev tasks end-to-end
- Model proxy credentials (MODEL_PROXY_URL, MODEL_PROXY_KEY)

## Policy note

The earlier operating rule was "no implementation until Docker, credentials, and
baseline evidence are available." Commit `d1c0a67` changed this to allow
unmeasured, locally testable development. The new modules are implemented and
tested locally but are not competition-validated. `a0fde09` remains the
pre-expansion checkpoint.

## Remaining blockers (outside this machine)

Gate C preparation is in `GATE_C_RUNBOOK.md`: the exact `eval-single` dispatch,
log lines, zip root checks, manifest merge, coverage rule, offline regrade note
and the evidence needed to declare Gate C passed.

1. **Hugging Face dataset access** — request it at
   https://huggingface.co/datasets/google/physical-engineerings-last-exam
   then create a read token and set `HF_TOKEN`.
2. **Docker** — needed by `kit check` and `eval/run.py`.
3. **Dev-set run** — from a checkout of `google-research/ple`:

   ```bash
   uv run python -m kit check /path/to/this-repo
   uv run python eval/run.py /path/to/this-repo     # writes artifacts/
   uv run python -m kit artifacts /path/to/this-repo
   ```

   The figure script needs matplotlib. It is not in `requirements.txt`, so the
   submission build never installs it. Install the dev tools first:

   ```bash
   uv pip install -r requirements-dev.txt
   python scripts/gen_figures.py --results runs/<run>/results.json \
       --input-price <USD per 1M input tokens> --output-price <USD per 1M output tokens>
   ```

   The script writes `score_vs_cost.png` only when it has `results.json` with
   token counts and both prices, and writes `failure_breakdown.png` only when
   at least one task has a non-ok `kind`. It writes no placeholder figure.
   `results.json` has no price field, so you must pass the prices.

4. **Fill the `[TBD]` fields** in `writeup/writeup.md` from that run. Do not
   estimate them: the rules void entries with invented data.
5. **Commit and push.** `artifacts/` must be committed (it is no longer in
   `.gitignore`).
6. **Submit on Kaggle** — the writeup, the repository link, and the 40-character
   commit SHA.

## Quick commands

```bash
uv pip install -r requirements-dev.txt  # adds matplotlib for the figures only
python -m pytest tests/ -q            # unit + end-to-end loop tests
python scripts/smoke_local.py         # full server smoke test, no model needed
python scripts/mock_model_server.py   # fake OpenAI-compatible endpoint on :11434
```

## Do not break these rules

- No hardcoded answers, and no reading your own `artifacts/` at run time.
- No API keys in the repository or in `submission.yaml`.
- Telemetry stays metadata-only: counts, tokens, durations, failure categories.
