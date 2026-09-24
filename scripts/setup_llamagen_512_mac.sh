#!/usr/bin/env bash
set -euo pipefail

LLAMAGEN_DIR="${LLAMAGEN_DIR:-$HOME/.cache/hide-the-duck/LlamaGen-512}"
PYTHON_BIN="${PYTHON_BIN:-python3.11}"
UPSTREAM_REVISION="${LLAMAGEN_REVISION:-}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Python 3.11 is required. Install it, then rerun this script." >&2
  exit 2
fi

if [[ ! -d "$LLAMAGEN_DIR/.git" ]]; then
  mkdir -p "$(dirname "$LLAMAGEN_DIR")"
  git clone https://github.com/FoundationVision/LlamaGen.git "$LLAMAGEN_DIR"
fi

if [[ -n "$UPSTREAM_REVISION" ]]; then
  git -C "$LLAMAGEN_DIR" checkout "$UPSTREAM_REVISION"
fi

"$PYTHON_BIN" -m venv "$LLAMAGEN_DIR/.venv"
source "$LLAMAGEN_DIR/.venv/bin/activate"
python -m pip install --upgrade pip
# Install the Mac PyTorch wheels separately from upstream's minimal requirements.
python -m pip install torch torchvision
python -m pip install 'transformers>=4.38,<5' accelerate sentencepiece huggingface_hub ftfy beautifulsoup4

if command -v hf >/dev/null 2>&1; then
  HF_BIN=hf
else
  HF_BIN=huggingface-cli
fi

PRETRAINED="$LLAMAGEN_DIR/pretrained_models"
mkdir -p "$PRETRAINED"
"$HF_BIN" download peizesun/llamagen_t2i vq_ds16_t2i.pt --local-dir "$PRETRAINED"
"$HF_BIN" download peizesun/llamagen_t2i t2i_XL_stage2_512.pt --local-dir "$PRETRAINED"
# LlamaGen's T5Embedder appends /flan-t5-xl to --t5-path when local_cache=True.
"$HF_BIN" download google/flan-t5-xl --local-dir "$PRETRAINED/flan-t5-xl"

echo "LlamaGen 512 setup is installed at $LLAMAGEN_DIR"
echo "Upstream revision: $(git -C "$LLAMAGEN_DIR" rev-parse HEAD)"
echo "Downloads are in $PRETRAINED"
