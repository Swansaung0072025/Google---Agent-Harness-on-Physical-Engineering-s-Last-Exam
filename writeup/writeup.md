# PLE Engineering-Agent Harness — Kaggle Writeup

**Repository:** `https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam`
**Commit SHA:** `<FILL IN: git rev-parse HEAD of the submitted commit>`
**Model:** `google-cloud/claude-opus-5-5` (eligible `google-cloud/<id>` model)

---

## Headline finding

In our own work, the failures that zeroed tasks were not reasoning failures. They were *plumbing* failures: the loop never ran the tool, the file was never written, the number was never recomputed, or the run ended before the deliverable existed. Our harness makes each of those failure modes impossible to hide, and it can be checked locally: 61 tests plus a WebSocket smoke test that runs a full task through the real server and checks that a deliverable was written by the tool loop.

## 1. Insight & Failure Analysis (25 points)

### Three non-obvious insights

**Insight 1: The execution loop is the score.**
We found four defects that silently zeroed every task while the unit tests stayed green: the server created a `Session` without starting its protocol reader, so every container request blocked forever; the tool dispatcher referenced `time` and `asyncio` without importing them, so every tool call returned `error: name 'time' is not defined`; the assistant tool-call turn was never appended before the tool results, which the API rejects on the next turn; and the dispatcher used a return-value shape the protocol never returns (`read_file` gives bytes and raises, `write_file` gives an int). A harness can only be trusted once a real task runs end to end. Ours now does, and the smoke test checks it on demand.

**Insight 2: Verification must be independent of the model's claim.**
A model saying "done" is not evidence. Files are checked inside the container (`test -f` plus `wc -c`), and if a required deliverable is missing the loop is not allowed to end: the harness names each missing path and forces up to two repair rounds. We never write a placeholder file, because a placeholder is graded as an answer.

**Insight 3: Units and sources are where engineering answers die.**
Unit conversion uses `pint`, so an incompatible dimension raises instead of producing a plausible wrong number. Each checked constraint is stored with an id, its text, the source file, the location and the revision (or `-` when the run found none). The record does not yet detect a conflict between two revisions; that is a known gap.

### Failure table (dev set)

| Task ID | Discipline | Failure category | Root cause | Score before | Score after |
|---------|-----------|-----------------|------------|--------------|-------------|
| `[TBD — fill from eval/run.py]` | | | | | |

*This table needs the 29 dev tasks, which need `HF_TOKEN` and Docker. It is deliberately left unfilled rather than estimated.*

### Controls and their failure signal

The harness has no switch to turn one control off, so an ablation cannot be run. Instead
`results.json` records, for every task, which stage failed in the `kind` field. This
table maps each control to the signal it raises, and gives the count from the dev run.

| Control | Failure signal it raises | Dev tasks with this signal |
|---------|--------------------------|----------------------------|
| Deliverable check + repair rounds | `kind = harness` (a required deliverable was still missing after the repair rounds) | `[TBD]` |
| Deterministic unit-aware calculation | `kind = checks failed` (a graded check disagreed with the answer) | `[TBD]` |

Both counts come from `results.json` (`tasks[].kind`), not from a separate experiment.

### Ideas that did not work

- Extra LLM subagents: more cost, no measurable gain; the bottleneck was plumbing, not parallel thinking.
- LLM-as-judge for numbers: slower and less reliable than recomputation in code.

## 2. Engineering Reasoning (25 points)

The loop has 8 phases: understand → inventory → evidence → plan → execute → deliverables → verify → finalize.

**What the task asked:** `[TBD — insert a dev task]`

**Source information.** Phase 2 lists every file in the container. Phase 3 reads each readable file through the protocol (base64 over WebSocket) and parses it in memory: PDFs with PyPDF2, workbooks with openpyxl (including named ranges and row numbers), text and CSV directly. A per-task character budget keeps the prompt bounded.

**Execution.** The model gets three tools (`bash`, `read_file`, `write_file`) plus any MCP tools the task declares. Tool calls in one turn run concurrently under a semaphore, each result is fed back with the remaining minutes, and the transcript is compacted when it grows too large. The prompt tells the model to compute each number by running code in the container, never by hand.

**Verification.** Pass A runs the calculation helpers on fixed sample inputs and compares each result with a hand-computed value, so a broken helper fails the check. Pass B lists the constraints the run understood, each marked unverified until the execution notes cover it. Pass C checks that each required deliverable exists in the container and has a non-zero size. Pass D records a fixed list of adversarial questions ("which unit conversion could be wrong?") with a standing note to re-check anything the summary lists as uncertain. These passes check the harness and the deliverables. They do not re-derive the task's own numbers.

**Compared with a licensed engineer,** the agent does the same steps: read the governing documents, extract values, check the clause, compute, verify independently, then produce the deliverable. It differs in that simplified formulas must be disclosed as limitations, not hidden.

**Shortfalls:** scanned drawings need OCR (not integrated); IFC clash detection needs `ifcopenshell` (not installed); the discipline helpers cover common checks, not every code clause.

## 3. Cross-Model Generalizability (15 points)

The model layer reads only `MODEL_BASE_URL`, `MODEL_API_KEY`, `MODEL_NAME`, so the same harness runs on any sponsored model without code change. Nothing in the loop depends on provider-specific features; no streaming is used; tool schemas are plain JSON Schema.

| Model | Dev score | Measured tasks | Tasks with `kind = ok` |
|-------|-----------|----------------|------------------------|
| `google-cloud/claude-opus-5-5` (declared in `submission.yaml`) | `[TBD]` | `[TBD]` | `[TBD]` |

These three values come from `results.json`: the top-level `score`, the count of
`tasks[].measured` that is true, and the count of `tasks[].kind` that is `"ok"`.

We ran one model. This writeup makes no score claim for any other model. The
supporting evidence is the interface itself: a second run needs a different
`MODEL_NAME` and nothing else. A second model row would cost a second full dev run.

The plumbing fixes in Section 1 sit above the model call, so they apply to every model. How many turns a task needs will differ per model; we have not measured that.

## 4. Efficiency & Scaling (20 points)

| Metric | Value |
|--------|-------|
| Mean dev-set score (`score`) | `[TBD]` |
| Measured tasks / all dev tasks (`measured`) | `[TBD]` |
| Tasks with `kind = ok` | `[TBD]` |
| Mean input / output tokens per task (`tokens.input`, `tokens.output`) | `[TBD]` |
| Mean runtime per task, seconds (`seconds`) | `[TBD]` |
| Estimated cost per task (tokens × published prices) | `[TBD]` |

`results.json` does not store a count of model calls, so we do not report one.
Token counts and runtime are the cost measures the file does give.

Budget control is explicit: the loop stops starting new work 240 s before the task deadline, caps model turns at 60, caps tool calls at 8 per turn and 4 concurrently, and compacts the transcript above 400k characters instead of failing on context overflow. A failed model call backs off and retries; it does not abort the task.

## 5. Clarity & Visuals (15 points)

Text and the figure target readers without a civil or mechanical background: engineering checks are short, inspectable Python functions with inputs, formula and result, and a utilization ratio where the check has one.

1. **Figure 1 — architecture:** `writeup/figures/architecture.svg`. It shows the parts of the harness and the data that moves between them.
2. **Cover:** `writeup/figures/cover.png`. This is the Media Gallery cover, not a writeup figure.

The writeup has one figure, below the limit of three. We do not show a score-vs-cost figure or a failure-breakdown figure, because both need the dev run and we have not run it. `scripts/gen_figures.py` makes both from `results.json` when a run exists.

## What is verified and what is not

Verified on this machine:

- `pytest tests/` → 61 passed, including an end-to-end loop test with a scripted model and a local directory standing in for the task container.
- `python scripts/smoke_local.py` → starts `serve.py`, connects a fake evaluator over WebSocket, receives `done`, confirms the tool loop wrote the deliverable, confirms progress logs and token usage frames.

Not verified here:

- `uv run python -m kit check` and `eval/run.py` need Docker and `HF_TOKEN`, which this environment does not have.
- Every `[TBD]` above needs the dev-set run. Do not fill them by estimate: committed numbers must come from `eval/run.py`.
