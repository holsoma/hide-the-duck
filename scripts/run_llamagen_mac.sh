#!/usr/bin/env bash
set -euo pipefail

LLAMAGEN_DIR="${LLAMAGEN_DIR:-$HOME/.cache/hide-the-duck/LlamaGen}"
PYTHON_BIN="${PYTHON_BIN:-$LLAMAGEN_DIR/.venv/bin/python}"
OUTPUT_DIR="${OUTPUT_DIR:-outputs/generator/llamagen-xl-256}"
mkdir -p "$OUTPUT_DIR"

if [[ ! -f "$LLAMAGEN_DIR/pretrained_models/t2i_XL_stage1_256.pt" ]]; then
  echo "Run scripts/setup_llamagen_mac.sh first." >&2
  exit 2
fi

export PYTORCH_ENABLE_MPS_FALLBACK=1
"$PYTHON_BIN" scripts/llamagen_mac_runner.py --device "${LLAMAGEN_DEVICE:-auto}" --llamagen-dir "$LLAMAGEN_DIR" --vq-ckpt "$LLAMAGEN_DIR/pretrained_models/vq_ds16_t2i.pt" --gpt-ckpt "$LLAMAGEN_DIR/pretrained_models/t2i_XL_stage1_256.pt" --t5-path "$LLAMAGEN_DIR/pretrained_models/t5-ckpt" --output-dir "$OUTPUT_DIR" --prompts-file docs/generator-prompts.txt
