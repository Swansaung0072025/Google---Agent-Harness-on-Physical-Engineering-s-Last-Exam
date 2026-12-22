# HF_TOKEN Setup Required for PLE Dev-Set Benchmark

To run `uv run python eval/run.py` on the 29 public dev tasks and generate real
`artifacts/`, you need a Hugging Face read token with access to the PLE dataset.

## What to do

1. **Request dataset access** at:
   https://huggingface.co/datasets/google/physical-engineerings-last-exam
   (or the dataset linked from https://ple-bench.com/competition)

2. **Create a HF read token** at:
   https://huggingface.co/settings/tokens
   Select "Read" access. Copy the token (starts with `hf_`).

3. **Set it in your environment** before running eval:
   ```bash
   export HF_TOKEN=hf_your_token_here
   # Windows (MSYS):
   export HF_TOKEN="hf_your_token_here"
   ```

4. **Run the dev-set benchmark** (inside WSL2 where Docker is running):
   ```bash
   cd /root/ple-official
   export PATH="$HOME/.local/bin:$PATH"
   export HF_TOKEN="hf_your_token_here"
   export MODEL_API_KEY="nvapi-..."   # from your Hermes .env
   uv run python eval/run.py /root/ple-harness
   ```

5. **Validate artifacts**:
   ```bash
   uv run python -m kit artifacts /root/ple-harness
   ```

## What I cannot do

I cannot create a Hugging Face account or generate an HF_TOKEN for you — that
requires your personal HF account credentials. Once you provide the token (or
set it in your environment), I can run `eval/run.py` and `kit artifacts` for you.

## Current blocker summary

| Item | Status | Needs |
|------|--------|-------|
| Model endpoint | Testing NIM models | A working OpenAI-compatible endpoint with tool calling |
| HF_TOKEN | Not available | Your HF read token |
| artifacts/ | Not generated | `eval/run.py` with model + HF_TOKEN |
| kit check model stage | FAIL | Working model endpoint (evaluator injects in Stage 2) |
