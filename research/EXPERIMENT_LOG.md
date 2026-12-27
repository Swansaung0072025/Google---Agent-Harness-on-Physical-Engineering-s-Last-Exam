# Experiment Log — BEAM 1.0

No experiments have been run yet. This file records the format and will hold results once evaluation access is available.

## Baseline (not yet run)
- Commit: ffbf6f8
- Model: google-cloud/claude-opus-5-5
- Tasks: 0/29 run
- Score: unmeasured

## Experiment format
For each experiment, record:
- Experiment ID
- Date
- Hypothesis
- Changed files
- Affected tasks
- Baseline score
- New score
- Score delta
- Cost delta
- Latency delta
- Failure rate delta
- Decision: keep / revise / revert
- Evidence (command, log, results.json path)

## Planned experiments (pending evaluation access)
1. Baseline 29-task run with claude-opus-5-5.
2. Model benchmark: gemini-3.1-pro-preview vs claude-opus-5-5 on representative subset.
3. Model benchmark: gemma-4-26b vs claude-opus-5-5 on representative subset.
4. Ablation: orchestrator without document intelligence.
5. Ablation: orchestrator without independent verification.
6. Ablation: orchestrator without safety gate.