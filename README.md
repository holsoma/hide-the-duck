# Hide the Duck

Hide the Duck is a university Computer Vision and Deep Learning group project. It compares the saved real-trained baseline (B0) with that checkpoint fine-tuned on 55 approved synthetic images (SF55) and on 100 approved synthetic images (SF100). Both fine-tuning runs start independently from the saved baseline. The 55-image collection is a fixed subset of the 100-image collection. Both runs use the same 50 approved synthetic validation images; new real photographs supply the sealed final test, with occluded ducks as the target condition. Local and cloud inference deployments are separate deliverables.

The project covers bounding-box detection only. Segmentation, online generation and claims of guaranteed improvement are out of scope.

## Current status

The baseline implementation imports browser annotation exports, checks grouped
splits and independent reviews, trains YOLO11n, records validation results and
runs image/folder inference. The saved duck checkpoint is included at
`checkpoints/baseline-20261006.pt`. After installing the baseline dependencies,
start the local website upload demo from the repository root:

```bash
python app/serve.py --checkpoint checkpoints/baseline-20261006.pt --device auto
```

See the [Apple Silicon baseline guide](docs/baseline.md) and
[checkpoint source and checksum](checkpoints/README.md).

The reviewed real pilot contains 55 photographs: 45 for training and 10 for
validation. The first YOLO11n baseline has completed training, with validation
metrics and plots saved in the website assets. This small validation split does
not establish performance on unseen scenes. Hard-example comparisons,
sealed-test evaluation and cloud deployment remain planned.

The [published project notebook](https://holsoma.github.io/hide-the-duck/) documents the goal,
raw images, draft annotation, recorded detector output and generator galleries.
Its [batch annotation workspace](https://holsoma.github.io/hide-the-duck/annotator.html)
supports multiple boxes per image, local browser storage, project backups and YOLO
dataset export. Annotation completion still requires an independent review.
Website source in `app/site/` and the public evidence files are kept on `main`. The
[Pages workflow](.github/workflows/pages.yml) exports and deploys website changes
after they reach `main`; pull requests check the export without deploying.
See the [site README](app/README.md) to run it locally or preview the export. Follow the
[current occluded-duck experiment protocol](docs/occlusion-experiment.md) for the
B0, SF55 and SF100 comparison. The earlier completion plan records the previous schedule.

The [full Mac batch](docs/flux2-klein-mac.md#generate-the-occlusion-experiment-collection)
now plans 150 candidates in one pool. Revision `occlusion-v6` combines varied
occlusion and visible body parts, rotated, balanced and wedged poses,
backgrounds, clutter and non-duck distractors. It includes central placements,
all four edges and corners, and five target sizes from extreme close-ups to
extreme wide views. Ten original training references supply labelled-duck
crops with 15% padding. Review the actual images, select and freeze 55, then
add 45 from the same pool to reach 100. Keep all 55 images, labels and groups
unchanged inside the 100-image collection. A 150-candidate pool allows
rejections but does not guarantee 100 suitable images.

The [first pilot review](experiments/flux2-occlusion-pilot-20261022-review/results.md)
records earlier occlusion failures. Those historical images remain unreviewed;
they do not automatically join the new collection. The preserved
[probe profiles](docs/flux2-klein-mac.md#controlled-occlusion-probe) remain
available for optional diagnostics. Prompt intentions and software checks do
not establish image quality or annotation approval.
No additional real images enter either fine-tuning run. The [synthetic fine-tuning guide](docs/synthetic-finetuning.md)
provides preparation, independent-review audits, a plan command and the
SF55/SF100 training commands. Both runs must start from the saved baseline;
no synthetic fine-tuning result is claimed yet.

Generate a separate 75-candidate validation batch and select 50 approved images
before either training run. The [training and comparison guide](docs/synthetic-finetuning.md)
provides generation, dataset preparation, independent training, real-test
evaluation and final CoreWeave/W&B report commands. Synthetic validation selects
checkpoints; only the sealed real test measures transfer to real photographs.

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

## Immediate decisions

1. Reserve new real capture groups for the sealed test. Generate and review a separate synthetic validation collection of 50 images, then freeze it for both fine-tuning runs.
2. Inspect the full 150-candidate plan and generate it on the Mac. Review actual edge placement, target sizes, truncation, occlusion, visible body parts, poses, clutter, distractors and backgrounds. Record rejected cases and any missing coverage before selecting the collections.
3. Prepare and independently review the collections, then use the synthetic fine-tuning plan and training commands. Keep the 55 images fixed within the 100-image collection and start both SF55 and SF100 independently from B0.
