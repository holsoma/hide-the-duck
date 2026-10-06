#!/usr/bin/env bash
# Dedicated environment; does not activate or modify the SDXL environment.
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_dir"
if [[ "$(uname -s)" != "Darwin" || "$(uname -m)" != "arm64" ]]; then
  echo "This setup requires an Apple Silicon Mac." >&2
  exit 1
fi
python3.11 -m venv .venv-flux
.venv-flux/bin/python -m pip install -r requirements/flux2-mac.txt
.venv-flux/bin/python -m pip install --no-deps -e .
.venv-flux/bin/python -m pip check
.venv-flux/bin/python -m pytest
.venv-flux/bin/python -c 'import mlx.core as mx; assert mx.metal.is_available(); print("MLX GPU ready:", mx.default_device())'
echo "Setup complete. Activate with: source .venv-flux/bin/activate"
echo "See docs/flux2-klein-mac.md. Weights download only when generation starts."
