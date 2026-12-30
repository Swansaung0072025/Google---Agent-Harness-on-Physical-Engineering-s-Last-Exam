#!/usr/bin/env bash
# Source this file to point the harness at NVIDIA NIM for local testing:
#   source scripts/use_nvidia_nim.sh
#
# Prerequisite: get a free API key from https://build.nvidia.com
#   export NVIDIA_API_KEY="nvapi-..."   # do this before sourcing
#
# Default model: meta/llama-3.1-70b-instruct
# Change NIM_MODEL to try another model.

if [ -z "${NVIDIA_API_KEY:-}" ]; then
  echo "ERROR: set NVIDIA_API_KEY first (get one at https://build.nvidia.com)" >&2
  return 1 2>/dev/null || exit 1
fi

export MODEL_NAME="${NIM_MODEL:-meta/llama-3.1-70b-instruct}"
export MODEL_BASE_URL="https://integrate.api.nvidia.com/v1"
export MODEL_API_KEY="$NVIDIA_API_KEY"
export REASONING_EFFORT="${REASONING_EFFORT:-high}"
export MAX_OUTPUT_TOKENS="${MAX_OUTPUT_TOKENS:-4096}"

echo "Configured for NVIDIA NIM:"
echo "  MODEL_NAME=$MODEL_NAME"
echo "  MODEL_BASE_URL=$MODEL_BASE_URL"
echo "  MODEL_API_KEY=*** (set)"