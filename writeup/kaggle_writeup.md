# PLE Engineering-Agent Harness: The tool loop is the score

- Repo: https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam
- Commit SHA: bc0a99c23f982391737dfa1288aeabe99eb8eb39 (docs-only commits after this one add writeup text only)
- Primary model_api: google-cloud/gemini-4-neon
- Other models tested: none
- Dev score (29 tasks): NOT RUN | NOT RUN $/task | NOT RUN min/task

**Why these fields say NOT RUN.** The dev run needs three things this build machine does not have: Docker (the task containers), the gated Hugging Face dataset token, and a model endpoint with billing enabled (Google Cloud returned `403 BILLING_DISABLED` for `aiplatform.googleapis.com`). We have no money to enable billing, and actual spend must stay at USD 0.00. We did not estimate any number. Every table cell below that needs the run says NOT RUN.

## 1. Insights & Failures (25 pts)

- **The loop is the score.** Four defects silently zeroed every task while the unit tests stayed green: a `Session` with no protocol reader, a tool dispatcher missing `time` and `asyncio` imports, a missing assistant tool-call turn before tool results, and a wrong return-value shape for `read_file` and `write_file`. A scripted-model smoke test now runs a full task over WebSocket and fails if the tool loop did not write the deliverable.
- **Verification must not trust the model.** "Done" is not evidence. The harness checks each required file inside the container (`test -f` and `wc -c`). If a file is missing, it names the missing path and forces up to two repair rounds. It never writes a placeholder, because a placeholder is graded as an answer.
- **Units and sources are where answers die.** Unit conversion uses `pint`, so an incompatible dimension raises instead of giving a plausible wrong number. Each constraint keeps its id, text, source file, location and revision.

### 1.1 Failure Breakdown

Figure 1 (failures by discipline and type): NOT RUN. `scripts/gen_figures.py` builds it from `results.json` when a dev run exists. `results.json` records the failure stage per task in `kind` (`harness`, `checks failed`, `model`, `timeout`).

| Task ID | Discipline | Failure type | Root cause | Before | After |
|:-|:-|:-|:-|:-:|:-:|
| NOT RUN | | | | | |

### 1.2 Ablations

| Config | Dev (29) | Str (4) | Civ (9) | Elec (9) | Mech (7) | $/task |
|:-|:-:|:-:|:-:|:-:|:-:|:-:|
| Baseline (pi/claude-code/agy) | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| + tool-loop and protocol fixes | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| + deliverable check and repair rounds | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| + unit-aware calculation helpers | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| **Submitted** | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |

The harness has no switch to disable one control, so a true ablation needs a code change and a second full run. Each control does leave a signal in `results.json` (`tasks[].kind`), and the counts would go in this table after a run.

- **What failed:** extra LLM subagents added cost and gave no gain. The bottleneck was plumbing, not parallel thinking. LLM-as-judge for numbers was slower and less reliable than recomputing in code.
- **What surprised us:** the harness could pass every unit test and still score zero, because no test ran a real task through the server.

## 2. Architecture & Reasoning (25 pts)

Figure 2: `writeup/figures/architecture.svg` (PNG copy: `architecture.png`). It shows the parts of the harness and the data between them.

- **Control loop:** 8 phases: understand, inventory, evidence, plan, execute, deliverables, verify, finalize.
- **Tools:** `bash`, `read_file` and `write_file` over the evaluator protocol (base64 over WebSocket), plus any MCP tools a task declares. PDFs parse with PyPDF2; workbooks with openpyxl, including named ranges and row numbers.
- **Timeout and cancel:** the loop stops starting new work 240 s before the task deadline, caps model turns at 60, caps tool calls at 8 per turn and 4 at once, and backs off and retries a failed model call instead of aborting the task.
- **Context compaction:** the transcript compacts above 400k characters (and a per-task evidence budget keeps the prompt bounded), so a 6 h run does not fail on context overflow.
- **Verification passes:** A checks the calculation helpers on fixed sample inputs against hand-computed values. B lists the constraints the run understood, marked unverified until the notes cover them. C checks that each required deliverable exists and is non-empty. D records a fixed list of adversarial questions to re-check anything the summary lists as uncertain. These passes check the harness and the deliverables. They do not re-derive the task's own numbers.

**One task compared with a practicing engineer.** The task walkthrough (MEP coordination, LV cable sizing, foundation strategy or roof deck) needs the dev run and is NOT RUN. The steps the loop follows match an engineer's: read the governing documents, extract values, check the clause, compute by running code in the container, verify independently, then write the deliverable. It differs in that simplified formulas must be disclosed as limits, not hidden. Known shortfalls: scanned drawings need OCR (not integrated); IFC clash detection needs `ifcopenshell` (not installed); the helpers cover common checks, not every code clause.

## 3. Cross-Model Generalizability (15 pts)

We ran one model, so the comparison table has one row. No score claim is made for any other model.

| model_api | Baseline | Yours | Delta | Tokens in/out/cached | $/task |
|:-|:-:|:-:|:-:|:-:|:-:|
| google-cloud/gemini-4-neon | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN |

The model layer reads only `MODEL_BASE_URL`, `MODEL_API_KEY` and `MODEL_NAME`. A second model needs a different `MODEL_NAME` and nothing else: no streaming is used, tool schemas are plain JSON Schema, and no provider-specific feature is in the loop. The plumbing fixes in Section 1 sit above the model call, so they apply to every model. Turn counts per model are not measured.

## 4. Efficiency & Scaling (20 pts)

Figure 3 (score vs cost): NOT RUN. `results.json` would give the mean score, mean input and output tokens per task, and mean runtime per task. It does not store a model-call count, so we do not report one. Budget control: the 240 s stop margin, 60-turn cap, 8 tool calls per turn and 4 at once, and compaction above 400k characters keep a task inside the 6 h limit. Where the curve plateaus is NOT RUN.

## 5. Reproducibility (15 pts)

- **`uv run python -m kit check` and `uv run python -m kit artifacts`: NOT RUN here.** This build machine has no Docker, no gated dataset token and no `kit` package in this repo, and `uv run python -m kit check` fails at the hatchling build step. The submission SHA is not claimed to pass them.
- **What we did verify here (145 tests and the smoke test):** `pytest tests/` passed 145 tests, including an end-to-end loop test with a scripted model and a local directory standing in for the task container. `python scripts/smoke_local.py` started `serve.py`, connected a fake evaluator over WebSocket, received `done`, and confirmed the tool loop wrote the deliverable, plus progress logs and token usage frames. `writeup/figures/evidence_verified.png` shows this real output from Jan 2, 2027.
- **For judges reviewing the repo:** `STATUS_AND_NEXT_STEPS.md` lists verified facts and blockers. `GATE_C_RUNBOOK.md` gives the exact run commands, the log lines to look for, and the manifest and coverage rules. `config/eligible_tasks.json` lists the 12 dev tasks that fit an `ubuntu-latest` runner (the other 17 need 6 CPUs). `config/task_resources.json` lists the CPU and memory for all 29 tasks. There is no `artifacts/` directory and no `results.json`, because no eval run happened.
- **Rerun path:** install the gated dataset, start the model endpoint, run `eval/run.py` (or dispatch the `eval-shard` workflow with the 12 eligible task IDs), then `scripts/gen_figures.py`. Every NOT RUN cell above fills from that `results.json`.

## Form fields (copy into Kaggle)

**Title:** PLE Engineering-Agent Harness: The tool loop is the score

**Subtitle (85 chars):** An engineering-agent harness that checks its own tool loop, units, and deliverables.

**Submission Track:** Main Track

**Card / Thumbnail (560 x 280):** upload `writeup/figures/cover.png` (1120 x 560, 2:1).

**Media gallery (upload in this order):**
1. `writeup/figures/architecture.png` (also `architecture.svg`)
2. `writeup/figures/evidence_verified.png`
3. `writeup/figures/status_verified_vs_not_run.png`
4. Video: upload `writeup/media/harness_walkthrough.mp4` (28 s, 1280 x 720) to YouTube, then add the YouTube link to the gallery.

**Project links:**
- Code: https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam/tree/freebuff/bda7454b495014e27397c24a
- Status and blockers: https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam/blob/freebuff/bda7454b495014e27397c24a/STATUS_AND_NEXT_STEPS.md
- Eval runbook: https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam/blob/freebuff/bda7454b495014e27397c24a/GATE_C_RUNBOOK.md
- Original writeup: https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam/blob/freebuff/bda7454b495014e27397c24a/writeup/writeup.md
