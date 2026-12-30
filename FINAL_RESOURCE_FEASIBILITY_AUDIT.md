# Final Resource Feasibility Audit — Google PLE Gate C

Date: 2026-12-30
Commit audited: d8750e2 (branch freebuff/bda7454b495014e27397c24a)
Evidence run: https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam/actions/runs/52761517655 (conclusion: success)

## 1. Audit of the resource requirements

Thresholds come from `scripts/check_runner_resources.py`, sourced from
`google-research/ple` commit `40357c9`, `eval/README.md`:

| Requirement | Value | Nature |
|---|---|---|
| Task container CPUs | 2-4 | Official range (task.toml [environment] cpus) |
| Task container memory | 4-12 GB | Official range (task.toml memory_mb) |
| Serve + egress CPUs | 2 | Official (kit/stack.py CPUS = "2") |
| Serve + egress memory | 4.25 GB | Official (kit/stack.py MEMORY 4g + EGRESS_MEMORY 256m) |
| Largest dev task slot | 6 CPUs, 16.25 GB | Official upper bound (4 + 2 CPUs, 12 + 4.25 GB) |
| Base images disk | ~10 GB | Official estimate |
| World image disk (12 rubric tasks) | ~17 GB each | Official estimate |
| One world task disk | ~27 GB | Official estimate (10 + 17) |
| Per-task time limit | 360 min | Official (eval/dev_set.yaml, task.toml) |

Classification of thresholds:
- CPU/RAM per task container: official range, not project-defined.
- Serve/egress 2 CPUs + 4.25 GB: official (kit/stack.py), not project-defined.
- 6 CPUs / 16.25 GB largest slot: official upper bound, used as the preflight
  worst case. Project code uses this as MIN_CPUS / MIN_RAM_MB.
- 10 GB base + 17 GB world = 27 GB disk: official estimate ("about"). Project
  code uses this as MIN_DISK_MB. Not a hard code check in eval/run.py; the
  runner just needs the free space.
- 360-min time limit: official.

The project thresholds are conservative preflight checks against official upper
bounds. They are not falsified or lowered. No threshold was modified to force
a PASS.

## 2. GitHub runner measurement (run 52761517655)

Single job on `ubuntu-latest`, before and after removing preinstalled software
(dotnet, Android SDK, GHC, hostedtoolcache, apt/pip caches, Docker prune,
/tmp). Third-party actions were not used; cleanup was inline bash.

| Resource | Before cleanup | After cleanup | Required (PLE slot) | Result |
|---|---|---|---|---|
| CPUs | 4 | 4 | >= 6 | FAIL |
| RAM | 15700 MB (15.33 GiB) | 15700 MB | >= 16640 MB (16.25 GB) | FAIL |
| Free disk | 91427 MB (~89 GB) | 122970 MB (~120 GB) | >= 27648 MB (~27 GB) | PASS |
| Docker daemon | available | available | available | PASS |
| Reclaimed disk | - | ~31543 MB (~31 GB) | - | - |
| Max job time | 360 min | 360 min | 360 min | PASS |

Measured machine: Intel Xeon 6975P-C, 4 CPUs (2 cores x 2 threads), 15.33 GiB
RAM, 145 GB total disk (/dev/mapper/cow-root), Ubuntu 26.04.1, Docker 29.4.2.
Docker root dir /var/lib/docker on the root filesystem.

check_runner_resources.py output on the runner:
```
Runner feasibility: INSUFFICIENT
(full dev set, largest slot) CPU check: FAIL (have 4, need >= 6 (task 4 + serve 2))
(full dev set, largest slot) RAM check: FAIL (have 15700 MB, need >= 16640 MB (task 12288 + serve and egress 4352))
(full dev set, largest slot) Disk check: PASS (have 122970 MB free, need >= 27648 MB (10 GB base images, 17 GB world image))
(full dev set, largest slot) Docker check: PASS (daemon answers)
FINAL: FAIL
```

## 3. Disk reclamation conclusion

Disk is NOT the blocker. The runner already had ~90 GB free before cleanup and
~120 GB after. The published "14 GB SSD" figure is outdated or refers to a
different image; the measured free space is ~6.5x the ~27 GB a world task
needs. Reclaiming preinstalled software freed ~31 GB more, but this is
unnecessary for PLE. Disk reclamation cannot fix CPU or RAM.

## 4. CPU and RAM analysis

- CPU: 4 available, 6 required. Docker caps `--cpus` at the daemon's NCPU (4).
  A task needing 4 task CPUs plus 2 serve CPUs cannot be scheduled on this
  runner. Cleanup does not add CPUs.
- RAM: 15700 MB available, 16640 MB required. Gap ~940 MB. The serve stack
  (4.25 GB) comes from the official kit (kit/stack.py) and cannot be reduced
  without changing evaluation semantics. Cleanup does not add RAM.
- Sharding: the workflow already runs one task per job on separate runners
  (eval-shard matrix). Sharding parallelizes tasks but does not increase the
  resources of a single runner, so a single large task still cannot run.
- CircleCI Free: Linux VM Large has 4 vCPU / 15 GB RAM / 150 GB disk and a
  60-min job cap. It fails CPU (4<6), RAM (15<16.25) and time (60<360). It
  solves only disk.
- Official evaluation permits artifact aggregation (merge_manifest.py), but
  per-task execution still needs a runner big enough for that task.

## 5. Decisive determination

OUTCOME B — FREE EXECUTION PROVEN INSUFFICIENT.

Free GitHub (and CircleCI) runners cannot run the full PLE dev set because:
- CPU: 4 < 6 (hard, not fixable by cleanup or sharding).
- RAM: 15.7 GB < 16.25 GB (hard, ~940 MB short; serve stack is official).
Disk is abundant (90-120 GB free) and Docker is available, so those two are
not blockers. Time limit (360 min) is also satisfied on GitHub.

A runner with >= 6 CPUs, >= 16.25 GB RAM, Docker and >= 6 h job time is
required. Under the USD 0 constraint and personal-account GitHub, no such free
runner is confirmed available:
- GitHub larger runners: org/enterprise on Team/Enterprise Cloud, paid.
- Self-hosted: hardware/power cost; cloud-only rule excludes laptop/WSL2.
- CircleCI Free: 4 vCPU / 15 GB / 60-min cap (fails CPU, RAM, time).

Partial path: tasks whose task.toml declares <= 2 CPUs and <= ~4 GB memory
(total <= 4 CPUs / ~8.25 GB) could run on the free runner as time-limited
experiments, but these are not official full-budget results and the largest
tasks still cannot run. The 29-task dev set includes tasks needing up to 4 CPUs
and 12 GB.

## 6. Next executable step

Owner action required (one of):
1. Provide a runner with >= 6 CPUs, >= 16.25 GB RAM, Docker, >= 6 h job time
   (paid GitHub larger runner on an org with Team/Enterprise Cloud, or a
   self-hosted Linux runner outside the cloud-only exclusion).
2. Or accept time-limited, partial dev-set evidence on the free runner for the
   small tasks only, clearly labeled as non-official.

Separately (unchanged, owner-side):
- Gate B IAM repair per GATE_B_IAM_REPAIR.md (roles/iam.workloadIdentityUser
  binding). Required before any model call.
- Gate C cannot run until an allowed runner exists.

No code, threshold, model or test changes were made to force a pass. The
existing 18ea41e implementation is intact (plus the diagnostic workflow stage
and a runners.json note). All 145 tests pass.
