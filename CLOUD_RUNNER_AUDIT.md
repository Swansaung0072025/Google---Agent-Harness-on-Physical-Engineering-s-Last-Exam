# Cloud runner audit and zero-cost strategy

State: local work after `5197947`. No push, no workflow dispatch, no IAM
change, no cloud job run. Gate A PASSED, Gate B BLOCKED, Gate C NOT RUN.

## 1. Runner eligibility

Verified on 2026-12-30:

| Check | Result | Source |
|---|---|---|
| Account type | `User` (personal account) | GitHub API `/users/Swansaung0072025` |
| Repository | public, owner `Swansaung0072025` | GitHub API `/repos/...` |
| GitHub-hosted larger runners | organizations and enterprises on GitHub Team or Enterprise Cloud only; paid | GitHub Docs, Larger runners |
| Standard public Linux runner | 4 CPUs, 16 GB RAM, 14 GB SSD; free and unlimited on public repositories | GitHub Docs, GitHub-hosted runners |
| Confirmed workflow labels | `ubuntu-latest`, `ubuntu-24.04`, `ubuntu-22.04`, `ubuntu-26.04` (same specs) | GitHub Docs, GitHub-hosted runners |
| Self-hosted runner | none configured | repository state |
| Billing, spending limit, runner groups | not visible without owner access; not needed while all paid runners are excluded | — |

The only confirmed, configured, USD 0 runner is `ubuntu-latest`.
`config/runners.json` holds this entry. No larger runner label is invented.

## 2. Execution modes

| Mode | Available | Resources | Fits full PLE set? | Cost |
|---|---|---|---|---|
| A. Standard GitHub-hosted `ubuntu-latest` | Yes | 4 CPU, 16 GB RAM, 14 GB SSD | No: largest slot needs 6 CPU, 16.25 GB RAM, about 27 GB disk | USD 0 |
| B. GitHub-hosted larger runner | No: personal account, paid | e.g. 8 CPU, 32 GB RAM, 300 GB SSD | Yes | Paid; excluded by the USD 0 rule |
| C. Self-hosted x86-64 Linux | No configured runner | needs 6 CPU, 16.25 GB RAM, 27 GB+ free disk, Docker | Yes if built | Hardware and power cost; the cloud-only rule excludes the laptop and WSL2 |

No mode that is both allowed and confirmed meets the full requirement.

## 3. Task classification on `ubuntu-latest`

Run `python3 scripts/classify_tasks.py --runner ubuntu-latest`.

The task dataset is gated, so no `task.toml` CPU or memory values are known.
The check uses the official upper bounds (4 task CPUs, 12 GB task memory,
plus 2 CPUs and 4.25 GB for serve and egress). A `rubric` task is treated as
a world task (17 GB image) until exact metadata says otherwise.

| Class | Count | Meaning |
|---|---|---|
| FULLY SUPPORTED | 0 | No task can be confirmed to fit `ubuntu-latest` |
| PARTIALLY SUPPORTED | 15 | `checks` and `checks-judge` tasks: disk fits; exact task CPU and RAM are unknown and the upper bound does not fit |
| NOT SUPPORTED | 14 | `rubric` tasks: about 27 GB disk needed, 14 GB available |

Full dev set: NOT SUPPORTED (largest slot exceeds CPU, RAM and disk).
The official README says 12 rubric tasks use world images; the audit marks all
14 rubric tasks as world tasks to stay conservative.

## 4. Zero-cost provider review

| Provider | Verified free facts | Usable for official PLE? | Signup |
|---|---|---|---|
| GitHub Actions | Standard public runners free and unlimited; `ubuntu-latest` 4 CPU / 16 GB / 14 GB | Orchestration, tests, probe, static checks. Not the full set. | https://github.com/join |
| CircleCI | Pricing page: open-source projects up to 400,000 credits per month (about 80,000 Linux/Arm/Docker minutes); Free plan 30,000 credits | Not confirmed: repository eligibility, free Docker class limits, and no run yet | https://circleci.com/signup/ |
| Kaggle Notebooks | User-provided specs: 4 CPU, 30 GB RAM, 12 h sessions; no nested Docker | No for the Docker evaluator; yes for non-Docker experiments and Python tests | https://www.kaggle.com/ |
| Google Colab Free | FAQ: free of charge, up to 12 h depending on availability; no Docker; no persistent server or proxy | No for the official evaluator; optional experiments only | https://colab.research.google.com/ |

Cost so far: USD 0.00. No credit card or billing account was added.

## 5. Model and judge

The declared model is `google-cloud/claude-opus-5-5` and the leaderboard judge
is Claude Opus 5.5 through the model proxy (Vertex AI), per `eval/README.md`.
No permanently free judge or equivalent Google-sponsored model tier is
verified. Under the USD 0 rule, official grading stays blocked unless the
existing project setup is confirmed non-billable. Local models or a free
Gemini API tier are not the official judge and cannot produce official
scores. Do not use billable Vertex AI without approval.

## 6. Implemented changes

- `.github/workflows/docker-probe.yml`: workflow-level concurrency group
  `ple-evaluation-pipeline` (`cancel-in-progress: false`, `queue: max`) plus
  the per-task `ple-task-<task>` job locks; `runner-check` job before probe
  and evaluation; task resource check in `eval-single` and `eval-shard`.
- `config/runners.json`: only `ubuntu-latest`, confirmed available.
- `config/task_resources.json`: empty; holds exact task values when read from
  the gated dataset.
- `scripts/check_runner_choice.py`: rejects a label that is not configured or
  not available, with a clear error.
- `scripts/check_runner_resources.py`: task-aware checks with exact values or
  official upper bounds.
- `scripts/classify_tasks.py`: classification of the 29 dev tasks for a
  configured runner.
- Tests: `tests/test_workflow_concurrency.py`, `tests/test_runner_resources.py`,
  `tests/test_runner_choice.py`.

## 7. What must happen next

1. Owner reviews and pushes the local commits, then dispatches only what the
   USD 0 rule allows. A live dispatch is needed to validate `queue: max` and
   the new jobs on GitHub.
2. To run official PLE tasks, one allowed environment must meet the resource
   check. Under the USD 0 cloud-only rule, no such environment is confirmed.
3. Record exact `task.toml` values in `config/task_resources.json` after a
   gated dataset download, then re-run `scripts/classify_tasks.py`.
4. Resolve Gate B IAM per `GATE_B_IAM_REPAIR.md` and confirm that model and
   judge calls do not create charges before any evaluation run.
