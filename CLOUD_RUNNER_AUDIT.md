# Cloud runner audit and zero-cost strategy

State: local work after `965f606`. No push, no workflow dispatch, no IAM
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

## 2. CircleCI Free (verified on 2026-12-30)

Official pages read on 2026-12-30:

- `https://circleci.com/pricing/`
- `https://circleci.com/pricing/price-list/`
- `https://circleci.com/open-source/`
- `https://circleci.com/docs/guides/execute/using-linuxvm/`
- `https://circleci.com/docs/reference/configuration-reference/`

| Claim | Verified result |
|---|---|
| Free plan | Yes. 30,000 credits/month, 5 active users, 30 concurrent job runs for Linux VM/Docker, 2 GB storage, 1 GB network |
| No credit card | Pricing page Free card: "No credit card required." |
| Open-source plan | Open-source page: "Organizations on our open source plan get up to 400,000 credits per month for Linux, Arm, and Docker open source builds" (30,000 for macOS/Windows). Pricing page also says to contact CircleCI for a bigger open-source project. The pages read do **not** say that a separate manual request is always required, and they do not state the exact activation path. |
| Linux VM `large` class | Yes: 4 vCPUs, 15 GB RAM, 150 GB disk (Gen1). Gen2 `large.gen2` is 4 vCPU, 16 GiB, 150 GB |
| Free-plan availability of Linux VM Large | Yes. The pricing matrix marks Linux VM / Remote Docker (x86) Large as available on Free, Performance and Scale |
| Paid classes on Free | X-large and larger are not available on Free. Never select them |
| Cost per minute | Price list: Linux VM / Remote Docker (x86) Large = 20 credits/min |
| Maximum job runtime | Configuration reference: 1 hour (Free), 3 h (Performance), 5 h (Scale) |
| Docker | Machine executor gives full Docker access. `docker` executor and remote Docker are a different mode and are not used here |
| Payment method / billing account | Free plan says no credit card. No card, billing account or upgrade is requested or added |
| Repository eligibility on CircleCI | **Not verified.** The repository is not connected to CircleCI. No CircleCI organization exists for it |
| Credits activated | Only the plan default (30,000/month) applies if the repo is connected. Any open-source entitlement (400,000/month) is **not verified** in an account |

### Credit math (corrected)

The 400,000-credit allowance buys different minutes at different resource
class rates. The advertised "80,000 build minutes" is the small Docker class
rate (5 credits/min), not Linux VM Large.

| Allowance | Rate | Minutes | Full 60-minute jobs |
|---|---|---|---|
| 400,000 credits/month (open source) | 5 credits/min (small Docker) | 80,000 | 1,333 |
| 400,000 credits/month (open source) | 20 credits/min (Linux VM Large) | **20,000 (333.3 h)** | **333** |
| 30,000 credits/month (Free default) | 20 credits/min (Linux VM Large) | 1,500 (25 h) | 25 |

Do **not** report 80,000 minutes as available on Linux VM Large.

Result: CircleCI Free Linux VM `large` is a real, confirmed Free-plan class.
It solves the disk limit: 150 GB is more than the ~27 GB a world task needs.
It does **not** solve the 6-hour budget: the Free plan stops a job at 1 hour,
and every official dev task has `time_limit_min: 360`.

What still needs account-level verification (not done; no account exists):

- whether connecting this public repository on a Free-plan organization
  enables the 400,000-credit open-source allowance automatically or needs
  CircleCI support;
- the credit balance shown in Plan Overview before and after a job;
- what happens when free credits run out: confirm there is no automatic paid
  upgrade and no paid usage without a card. Do not connect or run if any
  card or paid-plan prompt appears.

## 3. Execution modes and what each can do

| Mode | Available | Resources | Fits full PLE set? | Cost |
|---|---|---|---|---|
| A. GitHub-hosted `ubuntu-latest` | Yes | 4 CPU, 16 GB RAM, 14 GB SSD, 360-min job cap | No: largest slot needs 6 CPU, 16.25 GB RAM, about 27 GB disk | USD 0 |
| B. GitHub-hosted larger runner | No: personal account, paid | e.g. 8 CPU, 32 GB RAM, 300 GB SSD | Yes | Paid; excluded |
| C. Self-hosted x86-64 Linux | No configured runner | needs 6 CPU, 16.25 GB RAM, 27 GB+ free disk, Docker | Yes if built | Hardware and power cost; cloud-only rule excludes laptop and WSL2 |
| D. CircleCI Free Linux VM `large` | Class confirmed on Free plan; **repo not connected, no run** | 4 vCPU, 15 GB RAM, 150 GB disk, **60-min job cap**, Docker | No for an official task: CPU/RAM upper bound and 60-min cap. Fits disk. Good for sub-hour CI and experiments | USD 0 on Free plan while credits last |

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

CircleCI Linux VM Large is 4 CPU, 15 GB RAM, 150 GB disk. The largest PLE
slot needs 6 CPU, 16.25 GB RAM, about 27 GB disk. CircleCI is short on CPU
and RAM, fits disk, and is capped at 1 hour against 6 hours. No task is fully
supported on CircleCI Free under official conditions. With exact task values
a small `checks` task can pass infrastructure, but still fails runtime. That
shows the disk problem is solved and the time-budget problem is not.

## 5. CircleCI integration (optional, local only)

New file `.circleci/config.yml`:

- Workflow `verify`, one job on the `machine` executor,
  `image: ubuntu-2404:current`, `resource_class: large`, Docker used directly
  (no `docker` executor, no remote Docker service).
- Steps: checkout; environment diagnostics with start time; Docker daemon
  verification (`docker info`, `docker run --rm hello-world`); dependency
  install (`requirements.txt`, `pyyaml`, `pytest`); full unit tests
  (`pytest tests/ -q`); workflow/config validation (`check_circleci_config.py`,
  `check_runner_choice.py`, `eval_shards.py`, `eval_plan.py`, GitHub workflow
  YAML parse); local protocol smoke test; resource measurement and task
  classification for both runners; artifact integrity (`sha256sum` of key
  files, artifact file list, `usage.txt` with elapsed time and estimated
  credits); `store_artifacts` to `circleci-results`.
- One-hour limit: no step asks for more than 30 minutes without output; the
  job never runs `eval/run.py`; no task budget is shortened and no score is
  claimed.
- No model API calls and no secrets: no model proxy, GCP, Vertex or HF token
  is used. The validator checks for those tokens.
- Duplicate execution protection: workflow job has
  `serial-group: ple-evaluation-pipeline`, so two pipelines in the
  organization run in series. CircleCI docs say `store_artifacts` does not
  run when a job hits its runtime timeout.
- Cost evidence: the job writes elapsed seconds and estimated credits
  (ceil(minutes) x 20) to `usage.txt`. Exact usage and remaining allowance
  come from the CircleCI Plan Overview page. No run exists yet.
- The GitHub Actions workflow is unchanged and its `runner-check` ignores
  CircleCI entries, because a CircleCI class is not a GitHub `runs-on` label.

`scripts/check_circleci_config.py` enforces these rules. No CircleCI job has
run, so none of this has live CircleCI evidence yet.

## 6. Other permanently free cloud options considered

Checked for 6+ CPUs, 16.25+ GB RAM, 30+ GB disk, Docker, 6-hour jobs, no card.
None is confirmed to meet all of these.

| Provider | Verified free facts | Gap | Signup |
|---|---|---|---|
| GitHub Actions | Standard public runners free; `ubuntu-latest` 4 CPU / 16 GB / 14 GB; 360-min cap | CPU, RAM, disk | https://github.com/join |
| CircleCI Free | 30,000 credits/month, Linux VM large 4 vCPU / 15 GB / 150 GB, 1-hour cap; open-source 400,000 credits/month described, not verified | CPU, RAM, 60-min cap | https://circleci.com/signup/ |
| GitHub Codespaces | GitHub Free personal accounts: 120 hours compute time and 15 GB-month storage per month; "Any usage beyond the included amounts is billed to the personal account" (GitHub Docs, 2026-12-30) | Storage quota is below 27 GB; overage is billed; no 6-hour CI job model; machine specs not in the billing page | https://github.com/codespaces |
| GitLab Free | Hosted Linux runners (GitLab Docs, 2026-12-30): default small 2 vCPU / 8 GB / 30 GB; medium 4 vCPU / 16 GB / 50 GB; large 8 vCPU / 32 GB / 100 GB is Premium/Ultimate only (paid). Free tier: 400 compute minutes per top-level group per month; no credit card required (pricing page) | Free runner classes fail CPU (4 max) and RAM (16 GB max < 16.25 GB); large is paid; 400 min/month is below one 6-hour task | https://gitlab.com/-/trial_registrations/new |
| Azure Pipelines | Microsoft-hosted Linux/Windows agents: 2 core CPU, 7 GB RAM, 14 GB SSD, at least 10 GB free disk (Microsoft Learn, 2026-12-30). Public projects are retired and cannot be created. Private free tier: 1 parallel job, up to 60 min per job, 1,800 min/month. Jobs up to 360 min need paid parallel jobs | Fails CPU, RAM and disk; free job limit is 60 min; 6-hour jobs are paid; public project is not available | https://azure.microsoft.com/products/devops/pipelines |
| Hugging Face Spaces | CPU Basic: 2 vCPU, 16 GB RAM, free; CPU Upgrade 8 vCPU / 32 GB is USD 22/month (HF pricing page) | 2 vCPU is too small; free 8 vCPU is not offered; disk, Docker and 6-hour runs not verified | https://huggingface.co/join |
| Oracle Cloud Always Free | Free Tier page lists Arm Ampere A1 Compute and Block Volume as Always Free. Card required for identity checks; idle accounts may be suspended after 30 days; USD 300 / 30-day trial is promotional and excluded | Exact A1 shape limits not shown in the page text read (no number claimed); ARM CPU vs x86 images; no-ci job semantics; needs card; not verified | https://www.oracle.com/cloud/free/ |
| Kaggle Notebooks | User-provided specs: 4 CPU, 30 GB RAM, 12 h sessions; no nested Docker | No nested Docker for the evaluator | https://www.kaggle.com/ |
| Google Colab Free | FAQ: free of charge, up to 12 h depending on availability; no Docker; no persistent server or proxy | No Docker, no stable 6-hour service | https://colab.research.google.com/ |

Cost so far: USD 0.00. No card, billing account, paid plan, trial or
promotional credit was added. Paid overage and auto-upgrade paths are
excluded. No container-nesting or quota workaround was used.

## 7. Model and judge cost

Corrected on 2026-12-30 from `google-research/ple` at `40357c9` and
`https://ple-bench.com/competition/agents`:

- **Stage 2 hidden evaluation: organizers pay.** `kit/models.py` says the 12
  `google-cloud` models are "Served by the organizers on Google Cloud, at
  their cost". The agent guide says entries run on Google-sponsored models
  only and the evaluator injects a per-submission key. The serve container
  reaches only that model's endpoint. Participant API keys and model servers
  are not accepted.
- **Local dev evaluation: participant side.** `kit/model_proxy/start.sh`
  serves the same model names through Vertex AI in the participant's own
  Google Cloud project, billed to that project (`docs/models.md`).
  `eval/README.md` accepts any OpenAI-compatible `JUDGE_BASE_URL` with
  `JUDGE_API_KEY` as the local judge, and `JUDGE_MODEL` defaults to
  `claude-opus-5-5`. Local-only models of your own are allowed for dev runs
  and are not valid submission models.

Implication: official Stage 2 scoring does not bill participant model calls.
Gate B and Gate C remain local checks: `kit check`, `eval/run.py`, the dev
set and local judge still need Docker, the gated dataset, and a model proxy
or local-only model. No zero-cost local dev route has been verified, and no
model call has been run here. Do not use billable Vertex AI without approval.
Official evaluation, local alternative-model evaluation and scripted tests
must stay separate.

## 8. Implemented changes

- `.circleci/config.yml`: optional CircleCI Free verification job (new).
- `scripts/check_circleci_config.py`: validates the CircleCI config, Free
  resource class, 1-hour limit, serial group, artifact export, test
  dependencies, no model/cloud credential tokens, and the class-specific
  credit math (new).
- `config/runners.json`: added `circleci-linuxvm-large` (4 CPU, 15360 MB
  RAM, 153600 MB disk, 60-min max job, 20 credits/min, Free-plan class
  confirmed, repo not connected, credits not verified) with the corrected
  credit fields; `ubuntu-latest` has `max_job_minutes: 360`; entries carry
  `platform`.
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

1. Owner action (first executable step): connect this public repository to a
   CircleCI Free-plan organization, entering no payment information. Open
   Plan Overview and record the credit balance (30,000 or 400,000) and
   whether any card or upgrade prompt appears. If any paid prompt appears,
   stop.
2. Owner runs the `verify` job once. Check these lines and artifacts:
   runner provisioning, Docker daemon PASSED, dependency install, 132 tests
   passed (number may grow), smoke test, resource report, `SHA256SUMS`,
   `usage.txt` elapsed time and credits. Compare with Plan Overview. Expected
   charge: USD 0.00. Do not call this passed until a real CircleCI run shows
   it.
3. Owner reviews and pushes the local commits, then dispatches only what the
   USD 0 rule allows. A live GitHub dispatch is needed to validate
   `queue: max` and the new jobs.
4. To run official PLE tasks, one allowed environment must meet CPU, RAM,
   disk **and** the 360-minute task limit. CircleCI Free fixes only disk.
   Under the USD 0 cloud-only rule, no such environment is confirmed.
5. Record exact `task.toml` values in `config/task_resources.json` after a
   gated dataset download, then re-run `scripts/classify_tasks.py` for both
   runners.
6. Resolve Gate B IAM per `GATE_B_IAM_REPAIR.md` for local dev checks. The
   official Stage 2 evaluator serves the declared model at the organizers'
   cost (verified 2026-12-30). Gate B/C still need a no-charge local model
   proxy or local-only model and judge; no model call has been verified.
