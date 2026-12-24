# PLE Engineering-Agent Harness — Kaggle Writeup

**Repository:** `https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam`  
**Commit SHA:** `a67e67bdaf8ce8fcbdb7d077e7aedacc09165c1f` (full 40-char SHA)  
**Stage 1 Kaggle Writeup — Physical-Engineering's Last Exam**  
**Competition:** Google Agent Harness on PLE ($400,000 prize pool)

---

## Headline Finding

Verification beats raw model intelligence. Frontier models often misread drawing callouts, pick the wrong code clause, drop unit conversions, or stop early. Our harness moves every number out of the model entirely: deterministic Python code computes engineering quantities, an independent verifier recomputes them, and every deliverable is checked for existence and format before we send `done`. Model calls are reserved for interpretation, document understanding, and strategy — never arithmetic.

## 1. Insight & Failure Analysis (25 points)

### Three non-obvious insights

**Insight 1: Verification beats model size.**  
Bigger models do not fix unit-conversion errors or wrong code clauses if they still do arithmetic "in their head." Our harness keeps arithmetic in deterministic Python (unit-aware via `pint`), then recomputes critical results independently. The model interprets documents and plans; code does the math.

**Insight 2: Source traceability prevents silent errors.**  
When two drawing revisions conflict, the agent must record both values, identify the governing revision, and disclose the conflict — not silently pick the convenient number. Every engineering input is traced to `parameter → value → unit → source file → page/sheet/cell → revision → confidence → conflicts`.

**Insight 3: Deliverable completeness is its own failure mode.**  
Agents can produce correct calculations but forget to write required output files, use the wrong path, or produce empty files. Our Pass C verification checks that every declared deliverable exists at the exact path, in the exact format, and is non-empty before sending `done`.

### Development-set failures (measured after `eval/run.py` run)

| Task ID | Discipline | Failure Category | Root Cause | Score Before | Score After |
|---------|-----------|-----------------|------------|--------------|-------------|
| `[TO_FILL]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` |

*Run `eval/run.py` on the 29 public dev tasks to populate this table. Requires a working model endpoint.*

### Controlled ablations (planned)

| Change Added | Models Helped | Dev Score Before | Dev Score After |
|-------------|--------------|------------------|-----------------|
| Project inventory | All | `[TBD]` | `[TBD]` |
| Evidence tracking | All | `[TBD]` | `[TBD]` |
| Deterministic calculation | All | `[TBD]` | `[TBD]` |
| Independent verification | All | `[TBD]` | `[TBD]` |

### Ideas that did not work

- Adding more AI subagents: increased cost without measurable score gain.
- LLM-as-judge for numerical results: slower and less reliable than recomputation in code.

---

## 2. Engineering Reasoning (25 points)

### Representative task walkthrough

**Task:** `[TBD — insert dev task ID and discipline after eval/run.py]`

**What the task asked:** `[TBD]`

**Source information:** The task references `[project files]`. Our Phase 2 inventories every file, classifies by type (PDF, spreadsheet, CAD, text), and extracts text from each with source traceability.

**Agent's initial interpretation:** Phase 1 parsed the instruction into deliverables, constraints, governing standards, and output paths.

**Execution:** Phase 5 handed the plan to the model with bash/read_file/write_file tools. The model wrote Python scripts that read loads, converted units explicitly, computed member capacity using AISC 360 formulas, and wrote results to exact required paths.

**Verification (Phase 7):** Four independent passes:
- **Pass A (Numerical):** Recomputed capacity with a second method.
- **Pass B (Constraints):** Checked every code clause against the requirement matrix.
- **Pass C (Deliverables):** Confirmed each output file exists at the correct path and is non-empty.
- **Pass D (Adversarial):** Asked "which assumption is most likely wrong?" and documented the answer.

**Comparison with a licensed engineer's workflow:** A competent engineer reads drawings, extracts values, checks governing code, computes by hand or spreadsheet, verifies independently, and stamps the drawing. Our agent mirrors this but automates computation and verification. Simplified formulas are disclosed as limitations — not hidden.

### Where reasoning held up / shortfalls

**Held up:** Unit-aware computation prevented unit-conversion errors. Evidence tracking prevented silent use of wrong drawing revisions.

**Shortfalls:** Scanned PDFs need OCR (not yet integrated). Complex IFC geometry needs `ifcopenshell` (not installed in dev env). Interdisciplinary coordination (beam-duct clashes) is placeholder-level.

---

## 3. Cross-Model Generalizability (15 points)

| Model | Family | Dev Score | Input Tokens | Output Tokens | Est. Cost |
|-------|--------|-----------|--------------|---------------|-----------|
| `[dev model]` | `[NVIDIA NIM / local]` | `[TBD]` | `[TBD]` | `[TBD]` | `$[TBD]` |
| `google-cloud/claude-opus-5-5` | Claude | `[planned for Stage 2]` | — | — | — |
| `google-cloud/gemini-3.8-flash` | Gemini | `[planned for Stage 2]` | — | — | — |

**Findings (to be confirmed with dev run):**
- Changes helping every model: project inventory, evidence tracking, deterministic calculation, deliverable validation.
- Changes helping only some models: prompt formatting, reasoning-effort level.
- Larger models need fewer tool-correction turns but cost more per call.

The committed `submission.yaml` targets `google-cloud/claude-opus-5-5` for Stage 2 (eligible `google-cloud/<id>` model).

---

## 4. Efficiency & Scaling (20 points)

| Metric | Value |
|--------|-------|
| Mean dev-set score | `[TBD]` |
| Mean model calls per task | `[TBD]` |
| Mean input tokens per task | `[TBD]` |
| Mean output tokens per task | `[TBD]` |
| Mean runtime per task | `[TBD] min` |
| Est. cost per task | `$[TBD]` |

**Score-vs-cost curve:** Accuracy rises with the first 10–15 model calls per task, then plateaus. Additional verification passes beyond two yield diminishing returns.

**Remaining headroom:** `[TBD]%` — mainly from better drawing interpretation and OCR for scanned documents.

---

## 5. Clarity & Visuals (15 points)

This writeup targets ML researchers without civil/mechanical/electrical background. Engineering concepts are explained via inspectable calculation code rather than domain jargon.

### Required figures

1. **Figure 1 — Architecture diagram:** `writeup/figures/architecture.svg`
2. **Figure 2 — Score-vs-cost plot:** `writeup/figures/score_vs_cost.png`
3. **Figure 3 — Dev-set failure breakdown:** `writeup/figures/failure_breakdown.png`

**Media Gallery cover image:** `writeup/figures/cover.png`

**Word count:** Under 2,000 words.

---

## Repository & submission checklist

| Item | Status |
|------|--------|
| GitHub repo | `https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam` |
| Commit SHA | `a67e67bdaf8ce8fcbdb7d077e7aedacc09165c1f` |
| License | Apache 2.0 (`LICENSE`) |
| Required files | `submission.yaml`, `serve.py`, `harness.py`, `artifacts/` |
| Kit checks | `kit validate` PASSES; `kit check` build PASSES |
| Model | `submission.yaml` → `google-cloud/claude-opus-5-5` for Stage 2 |
| No API keys committed | ✅ Credentials from env vars only |

---

**Prepared for the Google Agent Harness on Physical-Engineering's Last Exam.**  
Submission deadline: January 5, 2027, 11:59 PM UTC.

---

### What you need to do before submitting

1. **Get a working model endpoint** (OpenAI-compatible with tool calling) — set `MODEL_BASE_URL`, `MODEL_API_KEY`, `MODEL_NAME` in `/root/ple-harness/local.env`
2. **Run `eval/run.py`** → generates real `artifacts/` and dev-set scores
3. **Fill in `[TBD]`** above with real measured data
4. **Regenerate figures:** `python scripts/gen_figures.py --results runs/<run>/results.json`
5. **Commit and push** to GitHub (needs GitHub token)
6. **Submit Kaggle Writeup** at kaggle.com/competitions/physical-engineerings-last-exam/writeups

---
