# Top-1 Strategy

## Optimization target

Maximize mean score across the 29 public dev tasks and 56 hidden test tasks. Scoring is 0 to 1 per task; constraint-and-objective tasks use `s = 0.4 p + 0.6 G O'`. A task with no usable artifacts scores 0.

## Priority order

1. Get real evidence. Run Gate A, Gate B, then Gate C on one dev task. Without a score, no optimization is grounded.
2. Fix the first real failure mode shown by Gate C logs and results.json.
3. Generate artifacts for all 29 dev tasks and run `kit artifacts` and `uv run python eval/run.py --artifacts <entry>` (verified offline artifact grading at google-research/ple 40357c9; needs Docker and judge settings).
4. Fill writeup `[TBD]` fields from real results only.
5. Submit one commit with harness and artifacts together.

## Differentiators already present

- Provider-independent model client; can swap models without code change.
- Deadline-aware wrap-up so tasks send done before the job is killed.
- Repair rounds for missing deliverables.
- Safety gate rejects unsafe designs.
- Telemetry for cost and failure tracking.

## Differentiators not yet implemented (need evidence first)

- Task-specific constraint verification instead of fixed self-checks.
- Adaptive reasoning depth based on difficulty score.
- Model routing by measured task performance.
- Ablation experiments to prove which changes help.

## Non-goals

- Do not fabricate scores, logs, or artifacts.
- Do not hardcode answers or read own artifacts at run time.
- Do not manipulate graders or exploit evaluator bugs.
- Do not add complexity without a measured benefit.