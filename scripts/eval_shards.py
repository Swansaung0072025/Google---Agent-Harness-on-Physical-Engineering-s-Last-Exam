"""Define evaluation shards for the 29 PLE dev tasks.

Each shard is the task list for one GitHub Actions job. A shard holds one task,
because the official dev set gives every task `time_limit_min: 360` and one
GitHub-hosted job stops after 360 minutes. Two tasks in one shard could run to
720 minutes and lose both results when the job is canceled.

Known limit: the agent budget (360 min) equals the platform cap, so a task that
uses its whole budget cannot also fit the setup steps of the job that runs it.
The job timeout is set below the cap to leave room for setup, and a task that
runs longer than that room is cut off. Watch the first real runtimes.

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

# Every task in the official eval/dev_set.yaml has `time_limit_min: 360`, and
# kit/spec.py forces the same 360-minute agent budget into every task.
TASK_TIME_LIMIT_MIN = 360

# GitHub stops one hosted job at 6 hours, whatever `timeout-minutes` says.
GITHUB_JOB_CAP_MIN = 360

# Minutes the job spends outside the agent budget: checkout, uv, harbor, clone
# of the official repo, GCP auth, proxy start, image build and grading. This is
# an allowance, not a measurement.
SETUP_MARGIN_MIN = 20

# The `eval-shard` job in .github/workflows/docker-probe.yml sets this as
# `timeout-minutes`. The test file checks the two stay in step, and that this
# value plus the setup margin stays under the platform cap.
SHARD_JOB_LIMIT_MIN = GITHUB_JOB_CAP_MIN - SETUP_MARGIN_MIN

# The eval jobs set this variable. taskbridge.Session reads it and lowers the
# evaluator budget to it, so the agent finishes and reports before GitHub
# cancels the job. Without it the agent could run the full 360 min and lose
# every result when the job hits its timeout.
AGENT_BUDGET_ENV = "PLE_AGENT_TIME_BUDGET_SEC"

# Minutes one task can really use inside a job: the job limit less setup.
TASK_BUDGET_MIN = SHARD_JOB_LIMIT_MIN - SETUP_MARGIN_MIN

# One task per shard, so a shard cannot outlast the job limit.
SHARDS = [[task] for task, _, _ in TASKS]


def task_budget_minutes():
    """Minutes the harness gives one task; never more than the task limit."""
    return min(TASK_TIME_LIMIT_MIN, TASK_BUDGET_MIN)


def shard_minutes(shard):
    """Worst-case runtime of one shard, in minutes, inside its job."""
    return task_budget_minutes() * len(shard)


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
    print(
        f"Job limit: {SHARD_JOB_LIMIT_MIN} min "
        f"({GITHUB_JOB_CAP_MIN} min platform cap less {SETUP_MARGIN_MIN} min setup)"
    )
    print(
        f"Task budget: {task_budget_minutes()} min "
        f"({AGENT_BUDGET_ENV}={task_budget_minutes() * 60} in the workflow)"
    )
    over = [
        i
        for i, s in enumerate(SHARDS)
        if shard_minutes(s) + SETUP_MARGIN_MIN > SHARD_JOB_LIMIT_MIN
    ]
    if over:
        print(f"ERROR: shards over the job limit with setup: {over}")
        sys.exit(1)
    print("Every shard fits the job limit with setup: PASSED")


if __name__ == "__main__":
    main()
