#!/usr/bin/env bash
set -euo pipefail

LLAMAGEN_DIR="${LLAMAGEN_DIR:-$HOME/.cache/hide-the-duck/LlamaGen}"
PYTHON_BIN="${PYTHON_BIN:-python3.11}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Python 3.11 is required. Install it, then rerun this script." >&2
  exit 2
fi

if [[ ! -d "$LLAMAGEN_DIR/.git" ]]; then
  mkdir -p "$(dirname "$LLAMAGEN_DIR")"
  git clone https://github.com/FoundationVision/LlamaGen.git "$LLAMAGEN_DIR"
fi

"$PYTHON_BIN" -m venv "$LLAMAGEN_DIR/.venv"
source "$LLAMAGEN_DIR/.venv/bin/activate"
python -m pip install --upgrade pip
python -m pip install -r "$LLAMAGEN_DIR/requirements.txt"
python -m pip install torch torchvision transformers sentencepiece huggingface_hub

if command -v hf >/dev/null 2>&1; then
  HF_BIN=hf
else
  HF_BIN=huggingface-cli
fi

mkdir -p "$LLAMAGEN_DIR/pretrained_models"
"$HF_BIN" download FoundationVision/LlamaGen vq_ds16_t2i.pt --local-dir "$LLAMAGEN_DIR/pretrained_models"
"$HF_BIN" download FoundationVision/LlamaGen t2i_XL_stage1_256.pt --local-dir "$LLAMAGEN_DIR/pretrained_models"
"$HF_BIN" download google/flan-t5-xl --local-dir "$LLAMAGEN_DIR/pretrained_models/t5-ckpt"

echo "LlamaGen is installed at $LLAMAGEN_DIR"
