# Hide the Duck

On 23 November 2026 B0 detected 41 of 75 labelled ducks in the 80-image diagnostic v2 set
at confidence 0.25. It detected 3 of the 7 digitally recoloured blue ducks in Library 1.
Independent annotation review is pending.
See the [Mac B0/B1 instructions](docs/diagnostic-mac.md),
[diagnostic results](https://holsoma.github.io/hide-the-duck/diagnostic.html) and
[dataset and evaluation record](experiments/diagnostic-v2/release-notes.md).

Hide the Duck investigates diagnostic-led retraining for rubber-duck detection.
Changing real-world images reveal detector weaknesses. Those findings guide
synthetic image selection and generation; people review the images and labels
before a candidate model is trained and evaluated on real data.

The end goal is an automated pipeline with human review, versioned datasets,
validation-based deployment decisions and rollback. Automatic orchestration is
planned, not currently running on GitHub Pages.

- [Published project website](https://holsoma.github.io/hide-the-duck/)
- [Collection archive](https://holsoma.github.io/hide-the-duck/timeline.html#capture)
- [Current workflow and comparison](docs/diagnostic-workflow.md)
- [Exact collection targets and shot lists](docs/collection-plan.md)
- [Generation rationale guide](docs/generation-rationale.md)

## Current evidence and next experiment

B0 is the saved YOLO11n checkpoint trained on 45 real photographs, selected with
ten real validation photographs. The 100 existing synthetic images have label
files, but still need the recorded review and metadata checks. No B1 or synthetic
improvement has been measured.

Collect 300 new photographs across 45 new capture groups. The resulting
targets are 125 training, 80 diagnostic, 50 validation and 100 sealed test images.
The first B1 release contains 111 real training photos and all 50 real validation
photos. The other 14 newly labelled images are synthetic. Train on the released
data with the [Mac instructions](docs/diagnostic-mac.md#train-b1-and-update-the-report).
Train the broader real-only baseline B1, diagnose its remaining weaknesses and
compare two independent 40-image synthetic continuations: general versus
targeted. Both use the same real validation set and matched training budgets.

Earlier LlamaGen, SDXL and FLUX.2 trials, the original baseline and the
[SF55/SF100 protocol](docs/occlusion-experiment.md) remain historical evidence.
The older fine-tuning/comparison commands still enforce that design and must be
adapted before running the new experiment. Existing synthetic images must not
be described as having been generated in response to later diagnostic findings.

The project covers bounding-box detection only. The browser annotator supports
separate diagnostic exports and condition tags. The website presents the
workflow, collection details and current team progress. Progress is updated
through website publications; automatic training remains planned. GitHub Actions exports and deploys website changes
from main. See [the site guide](app/README.md).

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

For the Mac baseline, install `python -m pip install -e '.[baseline,dev]'` and follow
the [collection-to-detector commands](docs/baseline.md). Dataset review and grouped
split checks are enforced before training. W&B is optional and disabled in this
baseline runner. General environment guidance is in [first-time setup](docs/setup.md).

For the Week 1 generator feasibility spike on an Apple Silicon Mac, follow [the LlamaGen setup](docs/llamagen-mac.md). The separate stage-two 512 px follow-up is documented in [the LlamaGen 512 px Mac trial guide](docs/llamagen-512-mac.md).

The [generator evidence guide](docs/generator-evidence.md) inventories the uploaded batches. Both LlamaGen 512 px prompt batches and both completed SDXL retries now have five images and a manifest each; independent reviews remain pending. The original SDXL directory has an incomplete manifest and no images. The remaining LlamaGen review and provenance checks are recorded in [the audit](experiments/llamagen-512-feasibility/audit.md), and the SDXL settings and changed reference hashes are recorded in [the trial record](experiments/sdxl-image-conditioned-feasibility/results.md). Further SDXL tuning is paused until the real baseline and local demonstration work.

## Documentation

- [Start by task](docs/index.md)
- [Current occluded-duck experiment protocol](docs/occlusion-experiment.md)
- [Generate the synthetic collection on the Mac](docs/flux2-klein-mac.md#generate-the-occlusion-experiment-collection)
- [Prepare and run synthetic-only fine-tuning](docs/synthetic-finetuning.md)
- [Earlier two-week completion plan](docs/completion-plan.md)
- [Local documentation and evidence site](app/README.md)
- [Uploaded generator evidence and review status](docs/generator-evidence.md)
- [Project plan and acceptance criteria](docs/project-plan.md)
- [Earlier eight-week delivery plan](docs/weekly-plan.md)
- [Repository guide](docs/repository-guide.md)
- [Data and annotation guide](docs/data-guide.md)
- [Working real-image baseline on Apple Silicon](docs/baseline.md)
- [Experiment procedure](docs/experiments.md)
- [W&B conventions](docs/wandb.md)
- [Evaluation protocol](docs/evaluation.md)
- [Deployment plan](docs/deployment.md)
- [Related work](docs/related-work.md)

## Historical SF55/SF100 preparation decisions

1. Reserve new real capture groups for the sealed test. Generate and review a separate synthetic validation collection of 50 images, then freeze it for both fine-tuning runs.
2. Inspect the full 150-candidate plan and generate it on the Mac. Review actual edge placement, target sizes, truncation, occlusion, visible body parts, poses, clutter, distractors and backgrounds. Record rejected cases and any missing coverage before selecting the collections.
3. Prepare and independently review the collections, then use the synthetic fine-tuning plan and training commands. Keep the 55 images fixed within the 100-image collection and start both SF55 and SF100 independently from B0.
