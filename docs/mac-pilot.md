# Train the 55-image pilot on an Apple Silicon Mac

The `feat/baseline-detector` branch includes `data/real-pilot-55/` with the
photographs, YOLO labels, portable `data.yaml`, annotation metadata and
`reviews.csv`. Pulling the branch supplies the prepared dataset. You do not need
to import the three original exports again or download a separate ZIP.

| Split | Photographs | Duck boxes | No-duck photographs |
|---|---:|---:|---:|
| Training | 45 | 40 | 5 |
| Validation | 10 | 7 | 3 |
| Total | 55 | 47 | 8 |

No-duck photographs have empty label files. Keep these files in the dataset.
The recorded review assignments supplied by the user are `zh` for the 25
photographs annotated by Amos and `amos` for the 30 annotated by Zh. All 55
statuses are `approved`; none has the original annotator as its reviewer.
Dataset validation passed on 7 October 2026.

The source exports remain unchanged. The combined copy records one metadata
correction: `IMG_0324.jpeg` had no visibility category, and image inspection
identified its duck as unobscured. Its annotation notes record this correction.

## Pull and install

In Terminal, change into your existing repository, then run:

```bash
git fetch origin
git switch feat/baseline-detector
git pull --ff-only origin feat/baseline-detector

python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[baseline]'
python -c "import torch; print('MPS available:', torch.backends.mps.is_available())"
```

Use Python 3.11 for this environment. If `.venv` already contains the baseline
environment, activate it and run the installation command to update dependencies.
If MPS is unavailable, check that Terminal is using the Apple Silicon Python
environment. The commands also accept `--device cpu`.

Validate the dataset before training:

```bash
python -m hide_duck.data.dataset validate data/real-pilot-55/data.yaml
```

This should report 45 training images, 10 validation images and 55 approved
reviews. No test images are included.

## Check training, then train the baseline

First run two epochs to check that loading, GPU execution and saving work:

```bash
python -m hide_duck.detection.baseline train \
  --data data/real-pilot-55/data.yaml \
  --device mps --epochs 2 --batch 4 \
  --output outputs/pilot
```

The first run may download the generic pretrained `yolo11n.pt` weights. It then
fine-tunes a detector with one class, `duck`. Keep the Mac connected to power.
If memory is insufficient, rerun with `--batch 2`.

After the two-epoch run succeeds, start a separate 50-epoch baseline from the
original pretrained weights:

```bash
python -m hide_duck.detection.baseline train \
  --data data/real-pilot-55/data.yaml \
  --device mps --epochs 50 --batch 4 \
  --output outputs/baseline
```

Each run prints its checkpoint path and saves training logs, validation results
and the run settings. Use the full baseline's `best.pt` for inference. The
two-epoch run checks the software; it does not establish detector accuracy.

## Start the local detector page

The repository includes the trained baseline. After installing the dependencies,
run from the repository root:

```bash
python app/serve.py \
  --checkpoint checkpoints/baseline-20261006.pt \
  --device mps
```

For a new training run, replace the checkpoint path with
`outputs/baseline/<run>/train/weights/best.pt`, using the run directory printed by
the training command.

Open <http://127.0.0.1:8000/detector.html> and try validation photographs.
GitHub Pages hosts the documentation and [annotator](https://holsoma.github.io/hide-the-duck/annotator.html); the Python server runs
inference on your Mac.

## Optional Weights & Biases logging

Install the tracking extra and authenticate on your Mac:

```bash
python -m pip install -e '.[baseline,tracking]'
wandb login
```

Add `--tracking online` to a new training run:

```bash
python -m hide_duck.detection.baseline train \
  --data data/real-pilot-55/data.yaml \
  --device mps --epochs 50 --batch 4 \
  --tracking online --wandb-project hide-the-duck \
  --output outputs/baseline
```

Use `--wandb-entity` if you want a particular team or personal workspace.
The project defaults to `hide-the-duck`; the entity defaults to W&B's authenticated
workspace unless specified in the command or `.env`. A placeholder entity copied
from `.env.example` must be replaced or removed.

W&B records epoch metrics, settings, dataset/review fingerprints, final validation
metrics, `best.pt`, `last.pt`, `results.csv` and supported evaluation plots. Local
outputs remain available. The local run report records the W&B URL and exact
uploaded artefact versions when their lookup succeeds.

For training without a network connection, use `--tracking offline`. After the
run, `run.json` gives its `tracking.sync_directory`. Pass that directory to
`wandb sync` to upload it later. Offline artefact versions are assigned on sync.
See [W&B conventions](wandb.md) for details.

## Limits of this pilot

If an earlier run printed `No module named 'faster_coco_eval'`, it skipped an
optional COCO-format evaluation after computing the standard detector metrics.
That warning does not discard the trained weights or native precision, recall
and mAP. Check that the run's `run.json` has `status: complete`.

The current baseline uses native detector validation and writes `validation.json`
with the metrics. It does not request COCO prediction JSON export or require
`faster-coco-eval`. Metric plots and W&B logging remain enabled when requested.

The validation export has one recorded capture group and no heavily occluded
examples. Automatic group IDs represent the groups assigned in the annotator;
they do not prove that scenes are independent. Use this pilot to get the detector
running, then expand validation across separate scenes and occlusion levels.
Keep the held-out real test photographs separate from training and model selection.

Only this prepared pilot directory is deliberately tracked despite the general
data ignore rule. Original exports, the local ZIP and training outputs are not
included in this update.
