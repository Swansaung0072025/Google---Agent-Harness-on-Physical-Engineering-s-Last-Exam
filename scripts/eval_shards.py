"""Define evaluation shards for the 29 PLE dev tasks.

Each shard is the task list for one GitHub Actions job. A shard holds one task,
because the official dev set gives every task `time_limit_min: 360` and the
`eval-shard` job stops after 390 minutes. Two tasks in one shard could run to
720 minutes and lose both results when the job is canceled.

Usage:
    python scripts/eval_shards.py          # print shard commands
    python scripts/eval_shards.py --json    # output as JSON
"""

import json
import sys

# All 29 dev tasks from eval/dev_set.yaml
TASKS = [
    ("data-hall-mep-routing", "Mechanical", "checks"),
    ("fire-test-validation-memo", "Mechanical", "rubric"),
    ("data-hall-mep-routing-offset", "Mechanical", "checks"),
    ("eor-review-corrections", "Structural", "checks-judge"),
    ("foundation-strategy", "Civil", "checks-judge"),
    ("landscape-sheet-revision", "Civil", "rubric"),
    ("data-center-site-model", "Civil", "checks"),
    ("engineers-estimate-check", "Civil", "rubric"),
    ("footing-settlement-verification", "Civil", "rubric"),
    ("solar-supplemental-review", "Electrical", "rubric"),
    ("solar-witness-test-package", "Electrical", "rubric"),
    ("frame-extension-method", "Civil", "checks"),
    ("fire-solve-convergence", "Mechanical", "rubric"),
    ("les-mesh-resolution", "Mechanical", "rubric"),
    ("mv-conveyance-study", "Electrical", "checks"),
    ("data-hall-device-takeoff", "Electrical", "checks"),
    ("division-26-specifications", "Electrical", "checks"),
    ("heat-rejection-life-cycle-cost", "Mechanical", "checks"),
    ("cooling-water-flush-plan", "Mechanical", "checks"),
    ("wind-diaphragm-shear", "Structural", "checks"),
    ("seismic-diaphragm-shear", "Structural", "checks"),
    ("roof-deck-design", "Structural", "checks"),
    ("fill-compaction-acceptance", "Civil", "rubric"),
    ("shoring-design-verification", "Civil", "rubric"),
    ("emergency-spillway-check", "Civil", "rubric"),
    ("pre-application-capacity-response", "Electrical", "rubric"),
    ("permission-to-operate-memo", "Electrical", "rubric"),
    ("backfeed-energization-reply", "Electrical", "rubric"),
    ("lv-cable-sizing", "Electrical", "checks-judge"),
]

# Every task in the official eval/dev_set.yaml has `time_limit_min: 360`.
TASK_TIME_LIMIT_MIN = 360

# The `eval-shard` job in .github/workflows/docker-probe.yml sets
# `timeout-minutes: 390`. The test file checks these two stay in step.
SHARD_JOB_LIMIT_MIN = 390

# One task per shard, so a shard cannot outlast the job limit.
SHARDS = [[task] for task, _, _ in TASKS]


def shard_minutes(shard):
    """Worst-case runtime of one shard, in minutes, from the task time limit."""
    return TASK_TIME_LIMIT_MIN * len(shard)


def main():
    if "--json" in sys.argv:
        print(json.dumps({"tasks": TASKS, "shards": SHARDS}, indent=2))
        return

    print("=== Evaluation Shards ===\n")
    for i, shard in enumerate(SHARDS):
        tasks_str = ",".join(shard)
        print(f"Shard {i}: {len(shard)} task(s), up to {shard_minutes(shard)} min")
        for t in shard:
            domain = next((d for tid, d, g in TASKS if tid == t), "?")
            grading = next((g for tid, d, g in TASKS if tid == t), "?")
            print(f"  - {t} ({domain}, {grading})")
        print(f"  Command: --tasks {tasks_str}")
        print()

    print(f"Total shards: {len(SHARDS)}")
    print(f"Total tasks: {sum(len(s) for s in SHARDS)}")
    print(f"Unique tasks: {len(set(t for s in SHARDS for t in s))}")
    print(f"Job limit: {SHARD_JOB_LIMIT_MIN} min")
    over = [i for i, s in enumerate(SHARDS) if shard_minutes(s) > SHARD_JOB_LIMIT_MIN]
    if over:
        print(f"ERROR: shards over the job limit: {over}")
        sys.exit(1)
    print("Every shard fits the job limit: PASSED")


if __name__ == "__main__":
    main()
