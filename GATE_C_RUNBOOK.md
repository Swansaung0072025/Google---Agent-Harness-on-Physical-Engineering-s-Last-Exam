# Gate C — baseline runbook

This runbook prepares the first real evaluation run (stage `eval-single`) and
the evidence that declares Gate C passed. It uses only facts in this repository:
`.github/workflows/docker-probe.yml`, `scripts/eval_shards.py`,
`scripts/merge_manifest.py`, `scripts/check_artifact_coverage.py` and
`scripts/gen_figures.py`.

State at `5197947`: Gate A is PASSED. Gate B is BLOCKED. Gate C is NOT RUN.
No `results.json`, no score and no `artifacts/` exist. Do not fill a score into
any document until the run below produces it.

## 1. Prerequisites

Do not dispatch this stage until all of these are true.

1. Gate B passed in one real run: `GCP auth: PASSED`,
   `Model generation test: PASSED (claude-opus-5-5)` and
   `Harness startup: PASSED (port 8080 listening)`.
   Gate B proves the five repository secrets work: `HF_TOKEN`, `MODEL_PROXY_KEY`,
   `GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_SERVICE_ACCOUNT`, `GCP_PROJECT_ID`.
   The `eval-single` job checks the same five secrets and prints
   `All required credentials: SET`.
2. The workflow at the chosen ref is `5197947` or later, so the import step
   merges the manifest, `eval-shard` runs a bounded matrix, each task has a
   job-level lock, and the probe checks runner resources.
3. Concurrency: the workflow-level group `ple-evaluation-pipeline` allows one
   active pipeline run, with `cancel-in-progress: false` and `queue: max` so
   up to 100 pending runs wait and no pending run replaces an older one.
   Inside that run, each evaluation job also locks one task with the group
   `ple-task-<task>`, with the same queue and cancel settings. `eval-single`
   uses `inputs.task_id`; each `eval-shard` matrix job uses `matrix.task`.
   The two stages share the same lock for the same task, and two different
   batches that include the same task share it too. Up to four matrix jobs run
   at once inside the active pipeline (`max-parallel: 4`).
4. The runner input must be a label in `config/runners.json`; the
   `runner-check` job stops an unknown or unavailable label before any probe
   or evaluation job starts. The chosen runner must also pass the resource
   check (`Runner feasibility: PASSED`) for the full set (`probe`) or for the
   selected task (`eval-single`, `eval-shard`). The standard `ubuntu-latest`
   runner (4 CPUs, 16 GB RAM, 14 GB SSD) fails the full-set check: the largest
   PLE task slot needs 6 CPUs and 16.25 GB, and a world task needs about 27 GB
   of free disk. It is also the only GitHub runner in `config/runners.json`,
   because GitHub larger runners need an organization on Team or Enterprise
   Cloud and are paid. The CircleCI Free class `circleci-linuxvm-large` is
   also listed, but it is not a GitHub label (`runner-check` ignores it),
   stops a job at 1 hour against the 360-minute task limit, and is not
   connected. No runner available under the USD 0 cloud-only rule meets the
   requirement today. Do not dispatch `eval-single` until a configured runner
   passes the resource check.

## 2. Exact dispatch

First run: one task, one trial. `roof-deck-design` is a `checks` task.

CLI (replace `<configured-runner-label>` with the label of a GitHub runner in
`config/runners.json` that passed the resource check; today `ubuntu-latest`
fails it, so this dispatch is blocked until an allowed runner exists):
```bash
gh workflow run docker-probe.yml \
  --repo Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam \
  --ref freebuff/bda7454b495014e27397c24a \
  -f stage=eval-single \
  -f task_id=roof-deck-design \
  -f run_trials=1 \
  -f runner=<configured-runner-label>
```

Actions UI: Actions -> "PLE Evaluation Pipeline" -> Run workflow -> Branch
`freebuff/bda7454b495014e27397c24a` -> stage `eval-single` -> task_id
`roof-deck-design` -> run_trials `1` -> runner `<configured-runner-label>` ->
shard_tasks and source_run_id empty.

API:
```
POST /repos/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam/actions/workflows/docker-probe.yml/dispatches
{"ref":"freebuff/bda7454b495014e27397c24a","inputs":{"stage":"eval-single","task_id":"roof-deck-design","run_trials":"1","runner":"<configured-runner-label>"}}
```

The job timeout is 340 minutes. The agent budget is 19200 s (320 minutes) from
`PLE_AGENT_TIME_BUDGET_SEC`. The run keeps 20 minutes for setup and grading.

## 3. Environment and authentication

The job sets these from repository secrets. You do not add them by hand.

| Name | Used by |
|---|---|
| `HF_TOKEN` | `eval/run.py` (gated dataset) |
| `MODEL_PROXY_KEY` | proxy start, proxy health, `kit check`, model client |
| `GCP_PROJECT_ID` | `VERTEXAI_PROJECT` for the proxy |
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | `google-github-actions/auth@v3` |
| `GCP_SERVICE_ACCOUNT` | `google-github-actions/auth@v3` |

The job sets `MODEL_PROXY_URL=http://localhost:4000` and
`PLE_AGENT_TIME_BUDGET_SEC=19200` itself. The workflow clones
`google-research/ple` to `/tmp/ple`, installs `harbor==0.20.0` with websockets,
starts `kit/model_proxy/start.sh`, and checks authenticated `/health`.

## 4. Command the job runs

Inside `/tmp/ple`:
```bash
uv run python eval/run.py "$GITHUB_WORKSPACE" \
  --tasks "roof-deck-design" --trials "1" \
  --out "$RUNNER_TEMP/ple-run"
```

`eval/run.py` exports deliverables to `$GITHUB_WORKSPACE/artifacts` unless
`--no-export` is passed. It writes `results.json` to
`$RUNNER_TEMP/ple-run/results.json`.

## 5. Expected outputs

| Path | Content |
|---|---|
| `$RUNNER_TEMP/ple-run/results.json` | task list, score, `kind`, `measured`, tokens, seconds |
| `$RUNNER_TEMP/ple-run/attempt*/jobs/dev/*/agent/` | `serve.log`, `ple-engineering-agent.txt` |
| `$GITHUB_WORKSPACE/artifacts/<task-id>/` | `files/`, `final_message.md` |
| `$GITHUB_WORKSPACE/artifacts/manifest.json` | manifest written by the kit (`format: 1`) |

The job uploads two artifacts, with 30-day retention:

- `eval-roof-deck-design` — the `artifacts/` folder only.
- `eval-roof-deck-design-logs` — `results.json` and the agent log folder.

Download both before the 30 days end.

## 6. Log lines to read

Read the whole job log. These lines decide the result.

1. `All required credentials: SET`.
2. `Proxy health: OK`.
3. `Inputs validated: task_id=roof-deck-design, run_trials=1`.
4. `Run task` step: exit 0. A non-zero exit fails the job even when files exist.
5. `results.json: PRESENT` (from the `Verify run outputs` step).
6. `artifacts/: N file(s)` with N greater than 0. An empty folder fails the job
   with "Run failed to produce graded output".
7. Both upload steps succeeded with files. A "No files were found" warning on
   `eval-roof-deck-design` means the zip will not work.
8. The `Commit:` line shows the commit you dispatched.
9. No `iam.serviceAccounts.getAccessToken` 403 and no `Model generation test
   failed`. A 403 here means the Gate B IAM binding did not hold. Stop.

## 7. Zip root checks for `eval-roof-deck-design`

The `submission-check` import step uses the zip root as its source. Check:

```bash
gh run download <run_id> --repo Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam \
  --name eval-roof-deck-design --dir /tmp/eval-check
find /tmp/eval-check -maxdepth 2
python3 -c "import json;d=json.load(open('/tmp/eval-check/manifest.json'));print(d['format'], d['harness']['tree'], d['dev_set'], list(d['tasks']))"
```

The import works when:

- The root holds the task folder `roof-deck-design/` (or one `artifacts/` folder
  that holds it), plus `manifest.json` as a file. The import skips a whole copy
  of `manifest.json` and merges it.
- `roof-deck-design/` holds `files/` and/or `final_message.md`.
- `manifest.json` has `"format": 1`, a `tasks.roof-deck-design` object,
  `harness.tree` and `dev_set`, and `tasks.roof-deck-design.tree` equals
  `harness.tree`.
- Zip size is under 512 MiB with no symlinks (competition rules).

## 8. Manifest and coverage requirements

The merge script, `scripts/merge_manifest.py`, runs once per imported run.

- It adds the run's `tasks.<id>` entry to `artifacts/manifest.json`.
- It stops if the copied folder has no entry in that run's manifest.
- It stops if `harness.tree` or `dev_set` differs from the kept manifest.
- It stops if `tasks.<id>.tree` differs from that run's `harness.tree`.
- It stops if a kept entry differs from the new one.
- A folder with no entry yet prints `warning: no manifest entry yet for: ...`.

`scripts/check_artifact_coverage.py` is the hard coverage gate. The
`submission-check` job runs it against `eval/dev_set.yaml` and needs a folder
for all 29 dev tasks. After one run, coverage fails with
`ERROR: artifacts/ is missing 28 of 29 dev tasks`. This is expected. Full
coverage needs one `eval-shard` dispatch with the other 28 task ids in
`shard_tasks`, comma-separated (`scripts/eval_shards.py` lists them):

```bash
gh workflow run docker-probe.yml \
  --repo Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam \
  --ref freebuff/bda7454b495014e27397c24a \
  -f stage=eval-shard \
  -f run_trials=1 \
  -f shard_tasks=<28 task ids, comma-separated> \
  -f runner=<configured-runner-label>
```

One run is one job per task through a matrix, at most 4 jobs at once
(`max-parallel: 4`), each on its own runner. `fail-fast: false` means one
failed task does not cancel the others. Each matrix job holds the task lock
`ple-task-<task>` shared with `eval-single` and other batches; `queue: max`
keeps up to 100 pending jobs instead of replacing them, so an overlapping
task waits for its turn and is not skipped. The `eval-plan` job stops an empty
list, a repeated id or an id that is not a dev task before any task job
starts. Each task uploads its own `eval-<task>` and `eval-<task>-logs`
artifacts, named from the matrix task, with `overwrite: true` so a rerun of
the job replaces the same artifact instead of failing on a name conflict.
`max-parallel` controls the job count, not runner CPU, RAM or disk; use a
runner that passed the resource check. The workflow-level group
`ple-evaluation-pipeline` also allows only one active pipeline run at a time.
Do not edit the dev set to make the check pass.

Note: `submission-check` imports artifacts into its own checkout, and `kit
check` tests the committed tree. A full green `submission-check` also needs
`artifacts/` committed. That needs your approval, and it does not belong to the
first Gate C run.

## 9. Import after Gate C

```bash
gh workflow run docker-probe.yml \
  --repo Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam \
  --ref freebuff/bda7454b495014e27397c24a \
  -f stage=submission-check \
  -f source_run_id=<eval-single run id>,<eval-shard run id>
```

`source_run_id` takes one run id or several comma-separated run ids. For one
matrix run, the import loops over every `eval-<task>` artifact in that run.

Expected import log:

```
Importing eval artifacts from runs <run id>
Run <run id>
  eval-roof-deck-design
    roof-deck-design: imported
manifest: roof-deck-design merged from run <run id>
manifest.json: 1 task(s) recorded in artifacts/
artifacts/: PRESENT (... files)
```

The coverage step then fails with the 28 missing tasks above. That is the
correct result for one imported run. The merge lines, the zip layout and the
manifest entry are the Gate C import evidence.

## 10. Offline regrading

The official `eval/run.py` is the only grader. Verified against
`google-research/ple` at commit `40357c9`: `--artifacts` is a supported
option. From the cloned repository:

```bash
uv run python eval/run.py --artifacts <submission dir>
```

This grades the entry's committed `artifacts/` the way the server does. The
harness does not run, even for checks tasks. `rubric` and `checks-judge`
tasks still call the judge, so it needs Docker and the judge settings from
`eval/README.md` (`JUDGE_*` or `MODEL_PROXY_*`). It writes a new run folder
named `runs/<name>-artifacts-<time>/` and prints `your run scored X` beside a
new score when `manifest.json` recorded a previous score. It is not a way to
estimate a score without a grader. Do not write a local grader that changes
scores.

## 11. Score and cost records

From `results.json` (do not estimate):

- top-level `score`
- per-task `kind`, `measured`, tokens (`input`, `output`, `cache`) and seconds

Then fill `BENCHMARK_RESULTS.md` with the run URL, commit, task id, score,
status, seconds and token totals. Fill the `[TBD]` cells in
`writeup/writeup.md` only from this file. Make the two result figures only from
this file:

```bash
python scripts/gen_figures.py --results <downloaded results.json> \
  --input-price <USD per 1M input tokens> --output-price <USD per 1M output tokens>
```

## 12. Evidence needed to declare Gate C passed

Gate C for the baseline passes only when all of these exist:

1. A run URL and its run id, on a stated commit.
2. A green `eval-single` job with the log lines in section 6.
3. `results.json` from the `-logs` artifact, with a real `score` for
   `roof-deck-design`.
4. `eval-roof-deck-design` zip with the root layout in section 7.
5. A `submission-check` run whose import prints the merge lines in section 9.
6. `BENCHMARK_RESULTS.md` updated from that file, and the gate table in
   `AGENTS.md` updated from that log.

A single-task run is the Gate C baseline. It is not full dev-set coverage, not
a competitive score, and not a submission. Do not mark Gate D or Gate E passed
from it.
