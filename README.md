# Hide the Duck

## FLUX.2 Klein Mac trial (this branch)

For reference-image generation with FLUX.2 Klein 4B on Apple Silicon, use
[the FLUX.2 Mac guide](docs/flux2-klein-mac.md). It has a separate `.venv-flux` environment,
pinned 4-bit weights, low-memory editing mode, five scene instructions and a run manifest.
SDXL remains available separately. This adds offline generation, not detector training
or a live generation website. Existing project-wide status below still applies.

Hide the Duck is a university Computer Vision and Deep Learning group project. It tests whether manually validated synthetic hard examples can improve a rubber-duck object detector on unseen real photographs. The assessed result is a controlled comparison between a real-only baseline and a fine-tuned detector, plus usable local and cloud inference deployments.

The project covers bounding-box detection only. Segmentation, online generation and claims of guaranteed improvement are out of scope.

## Current status

Repository and experiment scaffolding are implemented. Configuration loading, environment checks,
the detector smoke-test command and the detector-independent inference contract have tests. The
hardware-dependent Week 1 checks remain open. Dataset collection, detector integration, offline
generator selection, training, the comparison interface and deployment are **planned, not
implemented**. No model measurements are reported yet.

## Quick start

The following commands work with the current scaffold and do not train or download models.

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
hide-duck-config configs/baseline.yaml
pytest
```

### macOS or Linux

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
cp .env.example .env
hide-duck-config configs/baseline.yaml
pytest
```

For GPU, W&B and training dependencies, continue with [first-time setup](docs/setup.md). Do not run planned training commands until the dataset, model and configuration decisions marked `PENDING` are resolved.

For the Week 1 generator feasibility spike on an Apple Silicon Mac, follow [the LlamaGen setup](docs/llamagen-mac.md). The separate stage-two 512 px follow-up is documented in [the LlamaGen 512 px Mac trial guide](docs/llamagen-512-mac.md).

The unresolved LlamaGen evidence is recorded in [the audit](experiments/llamagen-512-feasibility/audit.md). A separate, unrun [SDXL IP-Adapter Mac feasibility trial](docs/sdxl-ip-adapter-mac.md) has setup and run instructions.

## Documentation

- [Start by task](docs/index.md)
- [Project plan and acceptance criteria](docs/project-plan.md)
- [Eight-week delivery plan](docs/weekly-plan.md)
- [Repository guide](docs/repository-guide.md)
- [Data and annotation guide](docs/data-guide.md)
- [Experiment procedure](docs/experiments.md)
- [W&B conventions](docs/wandb.md)
- [Evaluation protocol](docs/evaluation.md)
- [Deployment plan](docs/deployment.md)
- [Related work](docs/related-work.md)

## Immediate decisions

1. Assign the four roles in the [weekly plan](docs/weekly-plan.md) and select the annotation tool.
2. Run the detector smoke test and time-box the generator feasibility check before choosing checkpoints.
3. Approve the collection protocol, condition labels and scene-grouped split policy before collecting data.
