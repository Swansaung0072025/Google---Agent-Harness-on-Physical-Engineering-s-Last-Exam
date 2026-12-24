# PLE Competition — Status & Next Steps

## 📍 Current State

**GitHub Repo:** `https://github.com/Swansaung0072025/Google---Agent-Harness-on-Physical-Engineering-s-Last-Exam`  
**Remote SHA:** `2dcbc4cbcab408b103ed09fdae95ae04e70a6ea5`  
**Writeup SHA:** `893993482e31573b899bd651c13169850ffc2f40`  
**Competition Deadline:** January 5, 2027, 11:59 PM UTC  

## ✅ Completed

| Item | Status |
|------|--------|
| Harness code (serve.py, orchestrator, verification, MCP client, etc.) | Written, committed, pushed |
| 38 unit tests | All passing |
| `kit validate` | PASSES |
| `kit check` — submission.yaml | PASS |
| `kit check` — Docker build | PASS (143 MiB bundle) |
| `kit check` — model connectivity | PASS (with mock model via `--model-base-url`) |
| `submission.yaml` | `model_api: google-cloud/claude-opus-5-5` (Stage 2 eligible) |
| LICENSE | Apache 2.0 |
| Kaggle Writeup | Drafted, all 5 rubric criteria, <2,000 words |
| 3 required figures | Generated (architecture.svg, cover.png, failure_breakdown.png, score_vs_cost.png) |
| Proof-carrying execution engine | SHA-256 evidence tracking for all tool/model/file/verification actions |

## ❌ Blocked — Needs Your Action

### 1. WSL2 + Docker (CRITICAL BLOCKER)

WSL2 disk image got corrupted. No Linux distribution is installed. Docker Engine was running inside WSL2 and is needed for `kit check` and `eval/run.py`.

**What to do:**
1. Open PowerShell as Administrator
2. Run: `wsl.exe --install` (installs WSL2 + Ubuntu)
3. Restart if prompted
4. Open Ubuntu, install Docker:
   ```bash
   sudo apt-get update
   sudo apt-get install -y ca-certificates curl gnupg
   install -m 0755 -d /etc/apt/keyrings
   curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
   echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
   sudo apt-get update
   sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
   sudo dockerd &
   ```
5. Copy harness files from Windows to WSL2:
   ```bash
   cp -r "/mnt/c/Users/NYAN SWAN SAUNG/ple-harness" ~/
   cd ~/ple-official  # clone google-research/ple here first
   git clone --depth 1 https://github.com/google-research/ple.git
   ```

### 2. Hugging Face Dataset Access (REQUIRED FOR eval/run.py)

The PLE dev dataset is gated on Hugging Face. You need to request access.

**What to do:**
1. Go to https://huggingface.co/datasets/google/physical-engineerings-last-exam
2. Click "Request access to this repository"
3. Wait for approval (usually quick)
4. Create a read token at https://huggingface.co/settings/tokens
5. Set it as `HF_TOKEN` environment variable

### 3. Generate Real artifacts/ and Dev-Set Scores

Once WSL2 + Docker + HF access are ready:

```bash
# In WSL2 Ubuntu
cd /root/ple-official
export PATH="$HOME/.local/bin:$PATH"
export HF_TOKEN="YOUR_HF_TOKEN_HERE"

# Run kit check (full validation with Docker)
uv run python -m kit check ~/ple-harness --env-file ~/ple-harness/local.env --model-base-url http://172.23.20.122:11434/v1 --no-smoke

# Run dev-set benchmark (generates artifacts/)
uv run python eval/run.py ~/ple-harness

# Validate artifacts
uv run python -m kit artifacts ~/ple-harness

# Regenerate figures with real data
uv run python scripts/gen_figures.py --results runs/<run-dir>/results.json --out writeup/figures/
```

### 4. Fill in Writeup with Real Data

Replace all `[TBD]` markers in `writeup/writeup.md` with real measured values from the dev run.

### 5. Commit and Push (YOUR AUTHORIZATION NEEDED)

I will NOT push to GitHub without your explicit "go ahead."

Once you authorize:
```bash
git add -A
git commit -m "Final submission with real dev-set results"
git push origin main
```
Record the new 40-char SHA and update the writeup.

### 6. Submit Kaggle Writeup (YOUR AUTHORIZATION NEEDED)

I cannot automate Kaggle website submission. You need to:

1. Go to https://www.kaggle.com/competitions/physical-engineerings-last-exam/writeups
2. Click "New Writeup"
3. Paste content from `writeup/writeup.md`
4. Add GitHub repo link under Project Links
5. Paste 40-char commit SHA at the top
6. Upload the 3 figures from `writeup/figures/`
7. Click Submit

## 📋 Writeup Sections (Ready)

The writeup at `writeup/writeup.md` covers all 5 rubric criteria:

1. **Insight & Failure Analysis** (25 pts) — 3 non-obvious insights, failure table, ablations
2. **Engineering Reasoning** (25 pts) — Task walkthrough vs. licensed engineer workflow
3. **Cross-Model Generalizability** (15 pts) — Model comparison table
4. **Efficiency & Scaling** (20 pts) — Score-vs-cost curve, plateau analysis
5. **Clarity & Visuals** (15 pts) — 3 required figures + cover image

All `[TBD]` markers need real data from `eval/run.py`.

## 🛠 Quick Reference Commands

```bash
# Validate submission (no Docker needed)
uv run python -m kit validate /path/to/ple-harness

# Full kit check (needs Docker)
uv run python -m kit check /path/to/ple-harness --env-file /path/to/local.env --model-base-url http://<host-ip>:11434/v1 --no-smoke

# Run dev-set benchmark (needs Docker + HF_TOKEN + model endpoint)
uv run python eval/run.py /path/to/ple-harness

# Validate artifacts
uv run python -m kit artifacts /path/to/ple-harness

# Get commit SHA
git rev-parse HEAD
```

## 🎯 Priority Order

1. Fix WSL2 + Docker (blocker for everything else)
2. Request HF dataset access
3. Run kit check → confirm "ready to submit"
4. Run eval/run.py → generate artifacts/ + real scores
5. Update writeup with real data
6. Commit + push (authorize me)
7. Submit Kaggle Writeup (you do this manually)

---

**I will not push to GitHub or submit to Kaggle without your explicit authorization.** Once you've completed steps 1-5 above, tell me "go ahead" and I'll handle the commit, push, and walk you through the Kaggle submission.
