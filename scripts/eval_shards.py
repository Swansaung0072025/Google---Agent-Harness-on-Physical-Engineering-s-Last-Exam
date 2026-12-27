"""Define evaluation shards for the 29 PLE dev tasks.

Each shard is a small group of tasks that can run in one GitHub Actions job.
Tasks are grouped by discipline and resource demand.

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

# Shards: 1-2 tasks each to fit in 6-hour limit and runner resources
SHARDS = [
    # Shard 0: mechanical checks (no judge)
    ["data-hall-mep-routing", "data-hall-mep-routing-offset"],
    # Shard 1: mechanical checks 2
    ["heat-rejection-life-cycle-cost", "cooling-water-flush-plan"],
    # Shard 2: mechanical rubric
    ["fire-test-validation-memo", "fire-solve-convergence"],
    # Shard 3: mechanical rubric 2
    ["les-mesh-resolution"],
    # Shard 4: structural checks-judge
    ["eor-review-corrections"],
    # Shard 5: civil checks-judge
    ["foundation-strategy"],
    # Shard 6: civil rubric
    ["landscape-sheet-revision", "data-center-site-model"],
    # Shard 7: civil rubric 2
    ["engineers-estimate-check", "footing-settlement-verification"],
    # Shard 8: electrical rubric
    ["solar-supplemental-review", "solar-witness-test-package"],
    # Shard 9: civil checks
    ["frame-extension-method"],
    # Shard 10: electrical checks
    ["mv-conveyance-study", "data-hall-device-takeoff"],
    # Shard 11: electrical checks 2
    ["division-26-specifications"],
    # Shard 12: structural checks
    ["wind-diaphragm-shear", "seismic-diaphragm-shear"],
    # Shard 13: structural checks 2
    ["roof-deck-design"],
    # Shard 14: civil rubric 3
    ["fill-compaction-acceptance", "shoring-design-verification"],
    # Shard 15: civil rubric 4
    ["emergency-spillway-check"],
    # Shard 16: electrical rubric 2
    ["pre-application-capacity-response", "permission-to-operate-memo"],
    # Shard 17: electrical rubric 3
    ["backfeed-energization-reply"],
    # Shard 18: electrical checks-judge
    ["lv-cable-sizing"],
]


def main():
    if "--json" in sys.argv:
        print(json.dumps({"tasks": TASKS, "shards": SHARDS}, indent=2))
        return

    print("=== Evaluation Shards ===\n")
    for i, shard in enumerate(SHARDS):
        tasks_str = ",".join(shard)
        print(f"Shard {i}: {len(shard)} task(s)")
        for t in shard:
            domain = next((d for tid, d, g in TASKS if tid == t), "?")
            grading = next((g for tid, d, g in TASKS if tid == t), "?")
            print(f"  - {t} ({domain}, {grading})")
        print(f"  Command: --tasks {tasks_str}")
        print()

    print(f"Total shards: {len(SHARDS)}")
    print(f"Total tasks: {sum(len(s) for s in SHARDS)}")
    print(f"Unique tasks: {len(set(t for s in SHARDS for t in s))}")


if __name__ == "__main__":
    main()
