#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LLAMAGEN_DIR="${LLAMAGEN_DIR:-$HOME/.cache/hide-the-duck/LlamaGen-512}"
PYTHON_BIN="${PYTHON_BIN:-$LLAMAGEN_DIR/.venv/bin/python}"
OUTPUT_DIR="${OUTPUT_DIR:-$REPO_ROOT/outputs/generator/llamagen-xl-stage2-512}"
PRETRAINED="$LLAMAGEN_DIR/pretrained_models"
export PYTORCH_ENABLE_MPS_FALLBACK="${PYTORCH_ENABLE_MPS_FALLBACK:-1}"

if [[ ! -f "$PRETRAINED/t2i_XL_stage2_512.pt" || ! -f "$PRETRAINED/vq_ds16_t2i.pt" ]]; then
  echo "Run bash scripts/setup_llamagen_512_mac.sh first." >&2
  exit 2
fi

echo "Requested device: ${LLAMAGEN_DEVICE:-auto}"
echo "PYTORCH_ENABLE_MPS_FALLBACK=$PYTORCH_ENABLE_MPS_FALLBACK (unsupported MPS operations may run on CPU)"
"$PYTHON_BIN" "$REPO_ROOT/scripts/llamagen_512_mac_runner.py" \
  --device "${LLAMAGEN_DEVICE:-auto}" \
  --llamagen-dir "$LLAMAGEN_DIR" \
  --vq-ckpt "$PRETRAINED/vq_ds16_t2i.pt" \
  --gpt-ckpt "$PRETRAINED/t2i_XL_stage2_512.pt" \
  --t5-path "$PRETRAINED" \
  --output-dir "$OUTPUT_DIR" \
  --prompts-file "$REPO_ROOT/experiments/llamagen-512-feasibility/prompts.json"
