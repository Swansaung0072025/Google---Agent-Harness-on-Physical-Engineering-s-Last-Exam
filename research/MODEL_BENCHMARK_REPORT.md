# Model Benchmark Report — BEAM 1.0

No model benchmarking has been performed. Requires evaluation access.

## Candidate models (12 google-cloud/<id>)
| Model | API | Status |
|-------|-----|--------|
| gemini-4-argon | OpenAI/Gemini | Not tested |
| gemini-4-carbon | OpenAI/Gemini | Not tested |
| gemini-4-neon | OpenAI/Gemini | Not tested |
| gemini-4-hydrogen | OpenAI/Gemini | Not tested |
| gemini-helium | OpenAI/Gemini | Not tested |
| gemini-3.8-flash | OpenAI/Gemini | Not tested |
| gemini-3.1-pro-preview | OpenAI/Gemini | Not tested |
| claude-opus-5-5 (current) | OpenAI/Anthropic | Not tested |
| gpt-oss-120b | OpenAI | Not tested |
| glm-5.2 | OpenAI | Not tested |
| gemma-4-26b | OpenAI | Not tested |
| llama-4-maverick | OpenAI | Not tested |

## Benchmark plan
1. Select representative subset (2-3 tasks per discipline, ~8-12 tasks).
2. Run each candidate model on same subset with same harness version.
3. Measure: mean score, discipline scores, hard safety failures, missing deliverables, timeouts, tool errors, tokens, latency, cost.
4. Select top 2-3 candidates for full 29-task run.
5. Final selection based on full run results.

## Current submission model
google-cloud/claude-opus-5-5 (reasoning_effort=max, the official default for Claude; max_tokens=32000; not benchmarked)