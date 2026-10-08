# First-time setup

This page owns environment setup. Paths in configuration are resolved from the repository root, regardless of the current working directory.

## Assumptions and pending decisions

- Supported development Python: 3.10 to 3.12. The team should standardise one minor version, preferably 3.11.
- The baseline uses YOLO11n pretrained weights and Ultralytics 8.4.157. Follow the
  [baseline guide](baseline.md) for Apple Silicon, reviewed data and training.
- `PENDING`: select a visual autoregressive generator only after its licence, input modes, target quality, VRAM and run time are checked.
- PyTorch installation varies by operating system and accelerator. Use the [official selector](https://docs.pytorch.org/get-started/locally/) rather than copying a CUDA command from another machine.

## Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

If script execution is blocked, use a process-local policy and try activation again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## macOS or Linux

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
cp .env.example .env
```

## Dependencies

The editable install is required by the `src/` package layout. Dependency groups are deliberately separate:

| Need | Command | Status |
| --- | --- | --- |
| Configuration and package | `python -m pip install -e .` | working |
| Tests and linting | `python -m pip install -e ".[dev]"` | working |
| Baseline and W&B | `python -m pip install -e ".[baseline,tracking]"` | optional online/offline tracking implemented |
| Real-only baseline | `python -m pip install -e ".[baseline,dev]"` | import, training, validation and local inference implemented |
| Interface | `python -m pip install -r requirements/app.txt` | install works; interface planned |

Install the correct PyTorch build first using the official selector, then install the training group. Dependency ranges are guidance, not a lock file. Record `python --version`, `python -m pip freeze` and GPU details with each important run.

The baseline runner needs no W&B login. It records settings and environment
versions locally. External tracking is disabled by default. Install the tracking
extra, authenticate below and pass `--tracking online` to enable W&B; use
`--tracking offline` to record a W&B run locally for later synchronisation.

## GPU checks

After installing PyTorch:

```powershell
python -c "import torch; print('torch', torch.__version__); print('CUDA', torch.cuda.is_available()); print('MPS', hasattr(torch.backends, 'mps') and torch.backends.mps.is_available())"
```

On an NVIDIA system also run `nvidia-smi`. `torch.cuda.is_available()` is the documented CUDA availability check. A false result means CPU execution unless the PyTorch build, driver or environment is corrected.

## W&B authentication

For personal machines, authenticate interactively:

```powershell
wandb login
```

Copy `.env.example` to `.env`, then set `WANDB_ENTITY`, `WANDB_PROJECT`, `HIDE_DUCK_DATA_DIR` and `HIDE_DUCK_OUTPUT_DIR`. Keep `WANDB_API_KEY` commented unless a non-interactive job requires it. Never commit `.env`.

Project entry points call `load_environment()` or `load_config()` from `src/hide_duck/config.py`. Python does not load `.env` by itself. Shell environment variables take precedence because loading uses `override=False`.

## Verify the scaffold

```powershell
hide-duck-config configs/baseline.yaml
pytest
```

Expected result: resolved absolute runtime paths are printed and tests pass. This verifies configuration only, not detection, generation or deployment.

## Troubleshooting

| Symptom | Check | Action |
| --- | --- | --- |
| `hide-duck-config` not found | Virtual environment and editable install | Reactivate it and rerun `python -m pip install -e .` |
| Import resolves outside this repository | `python -c "import hide_duck; print(hide_duck.__file__)"` | Reinstall editable package in the active environment |
| CUDA false | PyTorch build and `nvidia-smi` | Reinstall from the official PyTorch selector; do not guess a CUDA wheel |
| W&B 401 or wrong workspace | `wandb status`, entity and project | Run `wandb login` and correct `.env` |
| Data written inside Git | Resolved `runtime.data_dir` | Set `HIDE_DUCK_DATA_DIR` to approved storage and check `.gitignore` |
| Out of GPU memory | batch size, resolution and other processes | Reduce batch size first; record the change rather than silently changing the comparison |

Sources: [PyTorch local installation](https://docs.pytorch.org/get-started/locally/), [CUDA availability API](https://docs.pytorch.org/docs/main/generated/torch.cuda.is_available.html), [Python Packaging guidance on `src` layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/), and [W&B CLI reference](https://docs.wandb.ai/ref/cli/wandb-login/).

