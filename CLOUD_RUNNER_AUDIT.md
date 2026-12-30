# Cloud runner audit and zero-cost strategy

State: local work after `38fce59`. No push, no workflow dispatch, no IAM
change, no cloud job run. Gate A PASSED, Gate B BLOCKED, Gate C NOT RUN.
Official scoring evidence: NOT AVAILABLE.

## 1. GitHub Actions runner eligibility

Verified on 2026-12-30:

| Check | Result | Source |
|---|---|---|
| Account type | `User` (personal account) | GitHub API `/users/Swansaung0072025` |
| Repository | public, owner `Swansaung0072025` | GitHub API `/repos/...` |
| GitHub-hosted larger runners | organizations and enterprises on GitHub Team or Enterprise Cloud only; paid | GitHub Docs, Larger runners |
| Standard public Linux runner | 4 CPUs, 16 GB RAM, 14 GB SSD; free and unlimited on public repositories | GitHub Docs, GitHub-hosted runners |
| GitHub job limit | 360 minutes | GitHub Docs |
| Self-hosted runner | none configured | repository state |

`ubuntu-latest` is the only confirmed, configured, USD 0 GitHub runner.
`config/runners.json` holds this entry. No larger runner label is invented.

## 2. CircleCI Free (new, verified on 2026-12-30)

Official pages read on 2026-12-30:

- `https://circleci.com/pricing/`
- `https://circleci.com/pricing/price-list/`
- `https://circleci.com/docs/guides/execute/using-linuxvm/`
- `https://circleci.com/docs/reference/configuration-reference/`

| Claim | Verified result |
|---|---|
| Free plan | Yes. 30,000 credits/month, 5 active users, 30 concurrent job runs for Linux VM/Docker, 2 GB storage |
| Open-source allowance | Pricing page: organizations on the Free plan can access up to 400,000 credits/month (about 80,000 build minutes) on Linux, Arm and Docker. CircleCI says to contact them for a bigger open-source project. Eligibility rules and activation are not in the pages read. **Not activated. Do not assume it.** |
| Linux VM `large` class | Yes: 4 vCPUs, 15 GB RAM, 150 GB disk (Gen1). Gen2 `large.gen2` is 4 vCPU, 16 GiB, 150 GB |
| Free-plan availability of Linux VM Large | Yes. The pricing matrix marks Linux VM / Remote Docker (x86) Large as available on Free, Performance and Scale |
| Paid classes on Free | X-large and larger are not available on Free. Never select them |
| Cost per minute | Price list: Linux VM / Remote Docker (x86) Large = 20 credits/min |
| Maximum job runtime | Configuration reference: 1 hour (Free), 3 h (Performance), 5 h (Scale) |
| Docker | Machine executor gives full Docker access. `docker` executor and remote Docker are a different mode and are not used here |
| Network and storage | Free plan: 1 GB network, 2 GB storage. Pricing FAQ: use beyond the plan thresholds costs 420 credits per GB |
| Payment method / billing account | Not verified for the Free plan. No card, billing account or upgrade is requested or added |
| Repository eligibility on CircleCI | **Not verified.** The repository is not connected to CircleCI. No CircleCI organization exists for it |
| Credits activated | Only the plan default (30,000/month) applies if the repo is connected. The 400,000 open-source allowance is **not activated** |

Result: CircleCI Free Linux VM `large` is a real, confirmed Free-plan class.
It solves the disk limit: 150 GB is more than the ~27 GB a world task needs.
It does **not** solve the 6-hour budget: the Free plan stops a job at 1 hour,
and every official dev task has `time_limit_min: 360`.

## 3. Execution modes and what each can do

| Mode | Available | Resources | Fits full PLE set? | Cost |
|---|---|---|---|---|
| A. GitHub-hosted `ubuntu-latest` | Yes | 4 CPU, 16 GB RAM, 14 GB SSD, 360-min job cap | No: largest slot needs 6 CPU, 16.25 GB RAM, about 27 GB disk | USD 0 |
| B. GitHub-hosted larger runner | No: personal account, paid | e.g. 8 CPU, 32 GB RAM, 300 GB SSD | Yes | Paid; excluded |
| C. Self-hosted x86-64 Linux | No configured runner | needs 6 CPU, 16.25 GB RAM, 27 GB+ free disk, Docker | Yes if built | Hardware and power cost; cloud-only rule excludes laptop and WSL2 |
| D. CircleCI Free Linux VM `large` | Class confirmed on Free plan; **repo not connected, no run** | 4 vCPU, 15 GB RAM, 150 GB disk, **60-min job cap**, Docker | No for an official task: CPU/RAM upper bound and 60-min cap. Fits disk. Good for sub-hour experiments and CI | USD 0 on Free plan while credits last |

Division of work (do not fake official results):

| Platform | Best use |
|---|---|
| GitHub Actions | Long-running CI, tests, probe, and the only platform wired for official evaluation when an allowed runner exists |
| CircleCI Free | Docker diagnostics, large-disk sub-hour experiments, unit/CI checks. Not an official 6-hour evaluator |
| Kaggle | Engineering research and non-Docker model experiments |
| Colab Free | Optional non-Docker experiments |

## 4. Task classification, two separate questions

Run `python3 scripts/classify_tasks.py --runner <label>`.

The task dataset is gated, so no `task.toml` CPU or memory values are known.
The check uses the official upper bounds (4 task CPUs, 12 GB task memory,
plus 2 CPUs and 4.25 GB for serve and egress). A `rubric` task is treated as
a world task (17 GB image) until exact metadata says otherwise.

**Infrastructure** = CPU, RAM, disk, Docker. **Runtime** = the runner's
maximum job time against the official 360-minute task limit. Final status is
`NOT SUPPORTED` when runtime fails.

### GitHub `ubuntu-latest`

| Class | Count | Meaning |
|---|---|---|
| FULLY SUPPORTED | 0 | No task confirmed to fit |
| PARTIALLY SUPPORTED | 15 | `checks` / `checks-judge`: disk fits; exact task CPU and RAM unknown and the upper bound does not fit |
| NOT SUPPORTED | 14 | `rubric`: about 27 GB disk needed, 14 GB available |
| Runtime SUPPORTED | 29 | 360-min GitHub job cap meets the 360-min task limit (the workflow still gives a 340-min job / 320-min agent budget, so its results are time-limited, as already documented) |

### CircleCI Free Linux VM `large`

| Class | Count | Meaning |
|---|---|---|
| Infrastructure FULLY SUPPORTED | 0 | Upper bounds need 6 CPU / 16.25 GB; 4 CPU / 15 GB is short |
| Infrastructure PARTIALLY SUPPORTED | 29 | Disk 150 GB fits every task, including world tasks. Exact task CPU and RAM are unknown; a task with `cpus <= 2` and `memory_mb <= 6912` would fit infrastructure |
| Infrastructure NOT SUPPORTED | 0 | No task fails disk on CircleCI |
| Runtime SUPPORTED | 0 | 60-min job cap < 360-min task limit |
| Runtime NOT SUPPORTED | 29 | Every task can only be a **time-limited experiment** here, never an official full-budget result |
| Final NOT SUPPORTED | 29 | Because runtime eligibility fails for all 29 |

No task is fully supported on CircleCI Free under official conditions. With
exact task values a small `checks` task can be fully supported by
infrastructure, but it still fails runtime. That shows the disk problem is
solved and the time-budget problem is not.

## 5. CircleCI integration (optional, local only)

New file `.circleci/config.yml`:

- Workflow `verify`, one job on the `machine` executor, `image: default`,
  `resource_class: large`, Docker used directly (no `docker` executor, no
  remote Docker service).
- Steps: checkout; environment diagnostics; Docker daemon verification
  (`docker info`, `docker run --rm hello-world`); dependency install; full
  unit tests (`pytest tests/ -q`); workflow/config validation
  (`check_circleci_config.py`, `check_runner_choice.py`, `eval_shards.py`,
  `eval_plan.py`, GitHub workflow YAML parse); local protocol smoke test;
  resource measurement and task classification for both runners; artifact
  integrity (`sha256sum` of key files, artifact file list, checkpoint tar);
  `store_artifacts` to `circleci-results`.
- One-hour limit: no step asks for more than 30 minutes without output; the
  job never runs `eval/run.py`; no task budget is shortened and no score is
  claimed.
- Duplicate execution protection: workflow job has
  `serial-group: ple-evaluation-pipeline`, so two pipelines in the
  organization run in series. Note: CircleCI docs say `store_artifacts` does
  not run when a job hits its runtime timeout.
- No secrets are used. The GitHub Actions workflow is unchanged and its
  `runner-check` ignores CircleCI entries, because a CircleCI class is not a
  GitHub `runs-on` label.

`scripts/check_circleci_config.py` enforces these rules. No CircleCI job has
run, so none of this has live CircleCI evidence yet.

## 6. Zero-cost provider review

| Provider | Verified free facts | Usable for official PLE? | Signup |
|---|---|---|---|
| GitHub Actions | Standard public runners free and unlimited; `ubuntu-latest` 4 CPU / 16 GB / 14 GB; 360-min job cap | Orchestration, tests, probe, static checks. Not the full set | https://github.com/join |
| CircleCI | Free plan: 30,000 credits/month, Linux VM large 4 vCPU / 15 GB / 150 GB, 20 credits/min, 1-hour job cap; open-source 400,000 credits/month on request, not activated | No for official 360-min tasks. Yes for diagnostics and sub-hour experiments | https://circleci.com/signup/ |
| Kaggle Notebooks | User-provided specs: 4 CPU, 30 GB RAM, 12 h sessions; no nested Docker | No for the Docker evaluator; non-Docker experiments only | https://www.kaggle.com/ |
| Google Colab Free | FAQ: free of charge, up to 12 h depending on availability; no Docker; no persistent server or proxy | No for the official evaluator; optional experiments only | https://colab.research.google.com/ |

Cost so far: USD 0.00. No card, billing account, paid plan or trial was added.
GitHub and CircleCI credits have not been purchased or refilled.

## 7. Model and judge cost

The declared model is `google-cloud/claude-opus-5-5` and the leaderboard judge
is Claude Opus 5.5 through the model proxy (Vertex AI), per `eval/README.md`.
No permanently free judge or equivalent Google-sponsored model tier is
verified. A successful model generation test only shows the request works; it
does not show the call is free. Under the USD 0 rule, official grading stays
blocked unless the existing project setup is confirmed non-billable. Local
models or a free Gemini API tier are not the official judge and cannot
produce official scores. Do not use billable Vertex AI without approval.
Official evaluation, local alternative-model evaluation and scripted tests
must stay separate.

## 8. Implemented changes

- `.circleci/config.yml`: optional CircleCI Free verification job (new).
- `scripts/check_circleci_config.py`: validates the CircleCI config, Free
  resource class, 1-hour limit, serial group and artifact export (new).
- `config/runners.json`: added `circleci-linuxvm-large` (4 CPU, 15360 MB
  RAM, 153600 MB disk, 60-min max job, 20 credits/min, Free-plan class
  confirmed, repo not connected, open-source credits not activated) and
  `max_job_minutes: 360` on `ubuntu-latest`; entries now carry `platform`.
- `scripts/check_runner_choice.py`: accepts only `platform: github` entries.
- `scripts/classify_tasks.py`: separates infrastructure eligibility from
  runtime eligibility and reports `official_budget_comparable`.
- `config/task_resources.json`: note on the official 360-min task limit;
  task map still empty.
- Tests: new `tests/test_circleci_config.py`; updated
  `tests/test_runner_choice.py`.
- Earlier commit `38fce59`: workflow-level `queue: max`, `runner-check`,
  task resource checks, task-aware `check_runner_resources.py`.

## 9. What must happen next

1. Owner reviews and pushes the local commits, then dispatches only what the
   USD 0 rule allows. A live dispatch is needed to validate `queue: max` and
   the new jobs on GitHub.
2. Owner decides whether to connect this repository to CircleCI on the Free
   plan (no card, no upgrade), then asks CircleCI about the 400,000-credit
   open-source allowance. Do not assume it is active. First run: the optional
   `verify` job, read its logs and artifacts.
3. To run official PLE tasks, one allowed environment must meet CPU, RAM,
   disk **and** the 360-minute task limit. CircleCI Free fixes only disk.
   Under the USD 0 cloud-only rule, no such environment is confirmed.
4. Record exact `task.toml` values in `config/task_resources.json` after a
   gated dataset download, then re-run `scripts/classify_tasks.py` for both
   runners.
5. Resolve Gate B IAM per `GATE_B_IAM_REPAIR.md` and confirm that model and
   judge calls do not create charges before any evaluation run.
