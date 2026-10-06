# Hide the Duck

Hide the Duck is a university Computer Vision and Deep Learning group project. It tests whether manually validated synthetic hard examples can improve a rubber-duck object detector on unseen real photographs. The assessed result is a controlled comparison between a real-only baseline and a fine-tuned detector, plus usable local and cloud inference deployments.

The project covers bounding-box detection only. Segmentation, online generation and claims of guaranteed improvement are out of scope.

## Current status

Repository and experiment scaffolding are implemented. Configuration loading, environment checks,
the detector smoke-test command and the detector-independent inference contract have tests. A local
generic YOLO smoke run and one raw sample are available in ignored local files; they do not establish
a trained rubber-duck baseline or duck-detection accuracy. Reviewed dataset collection, duck-model
training, live comparison inference and local/cloud model deployment remain **planned**. No
rubber-duck model measurements are reported yet.

The [local documentation site](app/README.md) documents the goal and the raw-image, annotation and
baseline stages, with available evidence separated from missing outputs. Follow the
[current two-week completion plan](docs/completion-plan.md) for the three-day check-in and submission.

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

The unresolved LlamaGen evidence is recorded in [the audit](experiments/llamagen-512-feasibility/audit.md). The [SDXL IP-Adapter Mac feasibility trial](docs/sdxl-ip-adapter-mac.md) has setup instructions; a Mac run was reported, but its candidate evidence and independent review are still pending in [the trial record](experiments/sdxl-image-conditioned-feasibility/results.md). Further SDXL tuning is paused until the real baseline and local demonstration work.

## Documentation

- [Start by task](docs/index.md)
- [Current two-week completion plan](docs/completion-plan.md)
- [Local documentation and evidence site](app/README.md)
- [Project plan and acceptance criteria](docs/project-plan.md)
- [Earlier eight-week delivery plan](docs/weekly-plan.md)
- [Repository guide](docs/repository-guide.md)
- [Data and annotation guide](docs/data-guide.md)
- [Experiment procedure](docs/experiments.md)
- [W&B conventions](docs/wandb.md)
- [Evaluation protocol](docs/evaluation.md)
- [Deployment plan](docs/deployment.md)
- [Related work](docs/related-work.md)

## Immediate decisions

1. Follow the [two-person completion schedule](docs/completion-plan.md): one lead handles models and the site, and one member handles collection and annotation.
2. Calibrate visible-extent annotations, assign whole scene groups to splits and run training on the first reviewed pilot batch.
3. Deliver local inference with a real-trained duck checkpoint for the check-in before resuming bounded synthetic experiments.
