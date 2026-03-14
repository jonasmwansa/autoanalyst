#!/bin/bash
set -e

echo "=== AutoAnalyst Local LLM Quick Setup ==="

if ! command -v python >/dev/null 2>&1; then
  echo "Python not found. Install Python 3.11+ and rerun."
  exit 1
fi

echo "Installing llama-cpp-python..."
python -m pip install --upgrade pip
python -m pip install llama-cpp-python

MODEL_DIR="$(pwd)/models"
mkdir -p "$MODEL_DIR"
MODEL_FILE="$MODEL_DIR/llama-2-7b-q4_0.bin"

if [ -f "$MODEL_FILE" ]; then
  echo "Local model already exists: $MODEL_FILE"
else
  echo "Please download a quantized LLaMA 2 7B q4_0 model and place it at:"
  echo "  $MODEL_FILE"
  echo "Suggested: https://huggingface.co/eachadea/llama-2-7b-ggml"
  echo "(Requires HF account + accepted license)"
fi

echo "\nUpdate backend/.env with LOCAL_LLM_MODEL_PATH=$MODEL_FILE"
echo "Then run pipeline with ai_model=local-llama"
