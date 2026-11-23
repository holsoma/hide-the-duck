#!/usr/bin/env bash
# Run from any directory. Keeps detector packages separate from FLUX/MLX.
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_dir"
if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "This wrapper is for macOS. Elsewhere use python -m hide_duck.detection.diagnostic." >&2
  exit 1
fi
mode="${1:-b0}"
if [[ $# -gt 0 ]]; then shift; fi
case "$mode" in
  setup)
    "${PYTHON:-python3.11}" -m venv .venv-diagnostic
    .venv-diagnostic/bin/python -m pip install -e '.[baseline,reports]'
    .venv-diagnostic/bin/python -m pip check
    exit 0
    ;;
  b0|b1|b1-release|report|audit) ;;
  *) echo "Usage: bash scripts/run_diagnostic_mac.sh setup|audit|b0|b1|b1-release|report [arguments]" >&2; exit 2 ;;
esac
python_bin="$project_dir/.venv-diagnostic/bin/python"
if [[ ! -x "$python_bin" ]]; then
  echo "First run: bash scripts/run_diagnostic_mac.sh setup" >&2
  exit 1
fi
export PYTORCH_ENABLE_MPS_FALLBACK=1
if [[ "$mode" == b1-release || "$mode" == report ]]; then
  export WANDB_ENTITY="${WANDB_ENTITY:-monkeyyey-singapore-institute-of-technology}"
  export WANDB_PROJECT="${WANDB_PROJECT:-hide-the-duck}"
fi
case "$mode" in
  b1-release)
    if [[ ! -f data/b1-labelled-175-v1/data.yaml ]]; then
      "$python_bin" scripts/download_diagnostic.py --b1
    fi
    if [[ ! -f data/diagnostic/v2/data.yaml ]]; then
      "$python_bin" scripts/download_diagnostic.py
    fi
    exec "$python_bin" -m hide_duck.detection.diagnostic train-b1 --released --allow-pending-review "$@"
    ;;
  audit) exec "$python_bin" -m hide_duck.detection.diagnostic audit "$@" ;;
  b0) exec "$python_bin" -m hide_duck.detection.diagnostic evaluate --role B0 "$@" ;;
  b1) exec "$python_bin" -m hide_duck.detection.diagnostic train-b1 "$@" ;;
  report) exec "$python_bin" -m hide_duck.detection.diagnostic report "$@" ;;
esac
