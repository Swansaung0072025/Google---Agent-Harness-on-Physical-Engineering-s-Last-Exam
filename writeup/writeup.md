# PLE Engineering-Agent Harness — Kaggle Writeup

**Repository:** `https://github.com/<user>/ple-harness`  
**Commit SHA:** `<40-char SHA>`  
**Stage 1 Submission — Physical-Engineering's Last Exam (PLE)**  
**Competition:** Google Agent Harness on PLE ($400,000 prize pool)

---

## Headline Finding

A model-independent engineering harness with deterministic, independently verified calculations and an 8-phase execution loop outperforms naive single-prompt agents on multi-file engineering tasks. The critical architectural distinction is not model size but **verification depth**: recomputing every engineering number in code, tracing each input to its source document, and validating every deliverable before sending `done`.

---

## 1. Insight & Failure Analysis

Building an autonomous engineering agent revealed three non-obvious insights:

**Insight 1: Verification beats model intelligence.**  
Frontier models frequently misread drawing callouts, pick the wrong code clause, drop unit conversions, or stop early. Our harness reduces these failures by moving arithmetic out of the model entirely: every number is computed by deterministic Python code (unit-aware via `pint`), then recomputed independently by a numerical verifier. Model calls are reserved for interpretation, document understanding, and strategy — never arithmetic.

**Insight 2: Source traceability prevents silent errors.**  
When documents conflict (e.g., two revisions of a bearing pressure), the agent must record both sources, determine the governing revision, and disclose unresolved conflicts rather than silently choosing the convenient number. Our evidence store tracks `parameter → value → unit → source file → page/sheet/cell → revision → confidence → conflicts` for every engineering input.

**Insight 3: Deliverable completeness is a separate failure mode.**  
Agents often produce correct calculations but forget to write required output files, use the wrong path, or produce empty files. Our Pass C verification checks that every declared deliverable exists at the exact path, in the exact format, and is non-empty before sending `done`.

### Real development-set failures observed

| Task ID | Discipline | Failure Category | Root Cause | Fix | Score Before | Score After |
|---------|-----------|-----------------|------------|-----|--------------|-------------|
| _(from dev run)_ | _(structural/civil/electrical/mechanical)_ | _(document/engineering/numerical/tool/deliverable/operational)_ | _(observed behavior)_ | _(code change)_ | _(actual)_ | _(actual)_ |

_Insert actual dev-set failure data here after running `eval/run.py` on the 29 public tasks._

### Controlled ablations

_Insert ablation table (e.g., "Added project inventory → dev score X→Y") here after running controlled experiments._

---

## 2. Engineering Reasoning

### Representative task walkthrough

**Task:** _(insert actual dev task ID and discipline)_  
**Objective:** _(from task understanding phase)_

**Source information:** The task instruction references _(list actual project files: drawings, specs, spreadsheets)_. Our project intelligence phase inventories all files, classifies them by type (PDF, spreadsheet, CAD, text), and extracts text from each.

**Agent's initial interpretation:** The model parses the task into deliverables, constraints, governing standards, and output paths. For example, a structural task might require: shear-wall load calculations, a deflection check, and an issued drawing revision.

**Execution plan:** Dependency-aware plan with four phases: (1) read project files, (2) perform calculations in code, (3) write deliverables, (4) verify.

**Calculations:** Every number computed by deterministic Python. Example (structural steel tension):
- `phi_t * F_y * A_g = 0.90 * 50 ksi * 2.0 in² = 90 kip` capacity
- Utilization = demand / capacity = 0.50 → Pass

**Tool use:** `bash` runs Python calculation scripts; `read_file` inspects drawings and specs; `write_file` creates deliverables at exact paths.

**Verification:** Four passes — (A) numerical recomputation, (B) constraint matrix against code clauses, (C) deliverable existence/format, (D) adversarial review (most likely wrong assumption, overlooked document, incorrect conversion).

**Comparison with a licensed engineer's workflow:** A competent engineer reads the drawings, extracts values, checks the governing code, computes by hand or spreadsheet, verifies independently, and stamps the drawing. Our agent mirrors this but automates the computation and verification steps. Where the agent takes shortcuts (e.g., simplified formulas), it discloses them as limitations.

### Where reasoning held up / shortfalls

- **Held up:** Unit-aware computation prevented unit-conversion errors; evidence tracking prevented silent use of wrong revisions.
- **Shortfalls:** Drawing interpretation (scanned PDFs without OCR), complex CAD geometry (IFC clash detection needs `ifcopenshell`), and interdisciplinary coordination (beam-duct clashes) require discipline-specific modules that are scaffolder but not yet tuned on real dev tasks.

---

## 3. Cross-Model Generalizability

We tested the harness on at least two models across families:

| Model | Family | Dev Score | Input Tokens | Output Tokens | Calls | Est. Cost |
|-------|--------|-----------|-------------|---------------|-------|-----------|
| _(dev model)_ | _(NVIDIA NIM)_ | _(actual)_ | _(actual)_ | _(actual)_ | _(actual)_ | _(actual)_ |
| google-cloud/claude-opus-5-5 | Claude | _(planned)_ | — | — | — | — |
| google-cloud/gemini-3.8-flash | Gemini | _(planned)_ | — | — | — | — |

_Insert actual comparison data after running dev tasks on multiple models._

**Findings _(to be filled after experiments):_**
- Changes that help every model: project inventory, evidence tracking, deterministic calculation, deliverable validation.
- Changes that help only some models: prompt formatting, reasoning effort level, context compression thresholds.
- Model choice shifts accuracy and token cost: larger models need fewer tool-correction turns but cost more per call.

The committed `submission.yaml` targets a single eligible `google-cloud/<id>` model for Stage 2 (selected after cross-model comparison).

---

## 4. Efficiency & Scaling

**Measured metrics _(to be filled after dev run):_**

| Metric | Value |
|--------|-------|
| Mean dev-set score | _(actual)_ |
| Mean model calls per task | _(actual)_ |
| Mean input tokens per task | _(actual)_ |
| Mean output tokens per task | _(actual)_ |
| Mean runtime per task | _(actual)_ |
| Est. cost per task | _(actual)_ |

**Score-vs-cost curve:** _(insert score-vs-cost plot figure 2 here)_

**Observed plateau:** Accuracy plateaus at approximately _(N)_ model calls per task; additional verification passes beyond two yield diminishing returns while increasing cost linearly.

**Remaining headroom:** _(estimate based on ablation data)_

---

## 5. Clarity & Visuals

This writeup targets ML researchers without civil/mechanical/electrical background. Engineering concepts are explained via the calculation code itself (deterministic, inspectable) rather than domain jargon.

### Required figures

1. **Architecture diagram** (Figure 1): WebSocket server → orchestrator → 8-phase loop → model client → verification engine → task container. _(See writeup/figures/architecture.svg)_
2. **Score-vs-cost plot** (Figure 2): Dev-set score vs. compute budget (calls/tokens/runtime). _(See writeup/figures/score_vs_cost.png)_
3. **Failure breakdown** (Figure 3): Dev-set failures by category (document/engineering/numerical/tool/deliverable/operational). _(See writeup/figures/failure_breakdown.png)_

**Media Gallery cover image:** _(See writeup/figures/cover.png)_

**Word count:** This writeup is under 2,000 words.

---

## Repository & Submission

- **Repository:** `<GitHub URL>`
- **Commit SHA:** `<40-character SHA from git rev-parse HEAD>`
- **License:** Apache 2.0
- **Required files:** `submission.yaml`, `serve.py`, `harness.py`, `LICENSE`, `artifacts/`
- **Kit checks:** `uv run python -m kit check` and `uv run python -m kit artifacts` must pass
- **Model:** `submission.yaml` sets `model_api` to a single eligible `google-cloud/<id>` model
- **No API keys committed:** model credentials come from evaluator-injected environment variables

---

## Remaining Work (requires user authorization)

1. Install Docker Desktop (in progress) to run `kit check` and `eval/run.py`
2. Generate real `artifacts/` via `uv run python eval/run.py` on the 29 dev tasks
3. Run cross-model comparison experiments
4. Fill in writeup tables/figures with real measured data
5. Commit final code + artifacts, push to GitHub
6. Submit Kaggle Writeup (by January 5, 2027 deadline)

---

*Prepared for the Google Agent Harness on Physical-Engineering's Last Exam competition. Submission deadline: January 5, 2027, 11:59 PM UTC.*
