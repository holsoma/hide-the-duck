# Fine-tune the baseline on 55 and 100 synthetic images

> Historical plan or procedure. On 29 October 2026 the main project direction changed to [diagnostic-led retraining](diagnostic-workflow.md). Use the [collection and execution plan](collection-plan.md) for current work. The records and older commands below are retained; SF55/SF100 commands do not implement the new B1 comparison.

These commands run the [occlusion experiment](occlusion-experiment.md):

| Run | Starting weights | Training images |
| --- | --- | --- |
| B0 | Saved `checkpoints/baseline-20261006.pt` | No additional training |
| SF55 | Exact B0 checkpoint bytes, fresh optimiser | 55 approved synthetic images |
| SF100 | Exact B0 checkpoint bytes, fresh optimiser | The same 55 images plus 45 approved synthetic images |

Run SF55 and SF100 independently. Do not initialise SF100 from SF55. The
original baseline was trained on 45 real photographs with 10 real validation
photographs. Neither original nor new real photographs enter these fine-tuning
training batches. Both runs use the same 50 approved synthetic validation images.
New real photographs are reserved for the sealed final test.

The commands are available for prepared, independently reviewed datasets. No
SF55 or SF100 training result is claimed by this guide. Generating images,
finishing annotations and passing the plan audit do not establish detector
improvement.

## Use the detector environment

From the repository root, activate the detector environment and install the
baseline dependencies. This is separate from the generator's `.venv-flux`:

```bash
source .venv/bin/activate
python -m pip install -e '.[baseline,dev]'
```

If this environment does not exist, use the setup in
[the baseline guide](baseline.md#install-on-the-mac). `--device auto` chooses an
available accelerator or CPU. On Apple Silicon, `--device mps` explicitly
requires the Apple GPU. Use the same device and dependency versions for both
fine-tuning runs.

## Prepare the fixed synthetic collections

Generate one pool of 150 candidates using
[the Mac workflow](flux2-klein-mac.md#generate-the-occlusion-experiment-collection):
`python scripts/generate_occlusion_batch.py --stage full --run` in the separate
`.venv-flux` environment on the Mac. The full plan includes varied occlusion,
visible body parts, poses, backgrounds, clutter, distractors, edge and corner
placements, and five target sizes. These are prompt intentions; review the
actual images and record failures. Select 55 images from this pool, freeze
their images, labels and capture groups, then add 45 from the same pool for
SF100. Generating 150 candidates does not guarantee 100 suitable images.

Select images without viewing detector scores, using the predeclared order,
acceptance rules and these image quotas:

| Main condition | SF55 | SF100 |
| --- | ---: | ---: |
| Partial occlusion | 16 | 30 |
| Heavy occlusion | 16 | 30 |
| Multiple ducks | 11 | 20 |
| No duck | 6 | 10 |
| Ordinary | 6 | 10 |
| Total | 55 | 100 |

These are image counts, not box counts. Keep overlapping object-level tags
separately. SF100 preserves every SF55 image, label and capture group. Add
14 partial, 14 heavy, nine multi-duck, four negative and four ordinary images.
Retain the original generator manifests, reference checksums and selection log.
The trainer audits collection size and labels, but does not enforce these
condition quotas or establish that an image shows the requested difficulty.
Keep that check in the human selection and review record.

Use baseline-assisted annotation after candidate selection. Check all visible
ducks and explicitly confirm negatives; a model returning no boxes does not
establish that no duck is present. Assign the selected synthetic groups to
**train** in the annotation workspace. Export the first 55 as a YOLO ZIP and
freeze its project backup and original images. Later export all 100, retaining
the first 55 unchanged. The workspace can export a single split even when it
does not produce a `data.yaml`; preparation below creates that file.

Prepare each export in a new directory:

```bash
python -m hide_duck.data.dataset prepare \
  ~/Downloads/synthetic-55.zip \
  --output data/synthetic-55 \
  --source-kind synthetic --required-splits train

python -m hide_duck.data.dataset prepare \
  ~/Downloads/synthetic-100.zip \
  --output data/synthetic-100 \
  --source-kind synthetic --required-splits train
```

If the additional 45 images have their own export, construct the 100 from
both exports instead of exporting them again. Run this alternative only when
`data/synthetic-100` has not already been prepared:

```bash
python -m hide_duck.data.dataset prepare ~/Downloads/synthetic-55.zip ~/Downloads/synthetic-extra-45.zip --output data/synthetic-100 --source-kind synthetic --required-splits train
```

The importer accepts one or more export ZIPs or extracted directories. It
creates `data.yaml`, `annotations.json`, `dataset-manifest.json` and a pending
`reviews.csv`. It does not approve labels. A browser export containing
`SPLITS_REQUIRED.txt` because it has only a training split is accepted with
`--required-splits train`; do not invent a synthetic validation split merely
to make a configuration appear.

Have a second person check every image and record their name and `approved`
status in the relevant `reviews.csv`. The reviewer must differ from the
annotator. Keep records of previous review when confirming that the first
55 images and labels remain unchanged in the 100-image set. If corrections
are needed, export and prepare a new version and update both frozen sets
consistently before comparing training results.

Audit the prepared collections:

```bash
python -m hide_duck.data.dataset validate \
  data/synthetic-55/data.yaml --allow-synthetic --required-splits train

python -m hide_duck.data.dataset validate \
  data/synthetic-100/data.yaml --allow-synthetic --required-splits train
```

Do not use `--allow-pending-review` to obtain a training-ready result. It is an
annotation-audit option and does not satisfy the fine-tuning review checks.

## Generate and prepare 50 synthetic validation images

Use one fixed set of **50 approved synthetic validation images for both runs**.
Generate **75 new candidates**, allowing review rejections. This is a practical
budget for this small experiment, not a statistical power calculation or a
guarantee of 50 acceptable outputs. The validation set is additional to the
100 training images; do not take it from either training export.

| Actual main condition | Approved validation images |
| --- | ---: |
| Partial occlusion | 15 |
| Heavy occlusion | 15 |
| Multiple ducks | 10 |
| No duck | 5 |
| Ordinary | 5 |
| Total | 50 |

From the repository root on the Mac, activate the generator environment:

```bash
git pull --ff-only origin main
source .venv-flux/bin/activate
python scripts/generate_validation_batch.py --training-batch outputs/generator/flux2-occlusion-full-v6-20261025T111644263445Z
python scripts/generate_validation_batch.py --training-batch outputs/generator/flux2-occlusion-full-v6-20261025T111644263445Z --run
```

The first command prints a plan; only `--run` generates. The training-batch
argument identifies the existing full 150 batch, whose reference images must
be excluded from this new generation. Substitute its actual directory if it
has been moved. The new pool has 23 partial, 23 heavy, 15 multiple-duck, seven
no-duck and seven ordinary requests. New seeds, reference image IDs and scene
arrangements distinguish this pool from the training candidates.

The available original reference photographs share capture groups. Different
reference image IDs therefore do not establish independent source scenes.
Keep this limitation in the report. Synthetic validation measures generated
scenes from the same generator; only the separate real test measures transfer
to real photographs.

Review validity and actual condition with detector scores hidden, select the
50 and annotate them. Use separate generated-scene groups, preserving links
to original reference groups. Check near-duplicates manually across training
and validation. Do not rename related groups to bypass isolation checks.
Freeze this set before either fine-tuning run, and use it unchanged for both.

Set these images to **val** in the annotation workspace and export the
image-inclusive YOLO ZIP. In the detector environment, prepare it:

```bash
deactivate
source .venv/bin/activate
python -m hide_duck.data.dataset prepare ~/Downloads/synthetic-val-50.zip --output data/synthetic-val-50 --source-kind synthetic --required-splits val
```

Complete independent review in `data/synthetic-val-50/reviews.csv`, then audit:

```bash
python -m hide_duck.data.dataset validate data/synthetic-val-50/data.yaml --allow-synthetic --required-splits val
```

The default fine-tuning configuration requires exactly 50 approved synthetic
validation images and refuses overlap in image hashes or capture groups. Pass
both training collections to each plan so validation is checked against the
entire 100-image training pool. An explicit `--validation-kind real` retains
the earlier real-validation workflow for separately recorded experiments;
it is not the current comparison.

## Audit the training plan

The fine-tuning command uses the shared
[`configs/synthetic-finetune.yaml`](../configs/synthetic-finetune.yaml).
Both runs use the included baseline checkpoint, whose required SHA-256 is:

```text
bf7ded987be2ebb2c67d2276d4c103ce059d9d1944d4d63452e05bae998cbe3d
```

The `plan` command performs the dataset and checkpoint audits without importing
the detector model, downloading weights, creating a run directory or training:

```bash
python -m hide_duck.detection.finetune plan \
  --collection-size 55 \
  --synthetic-55 data/synthetic-55/data.yaml \
  --synthetic-100 data/synthetic-100/data.yaml \
  --validation data/synthetic-val-50/data.yaml

python -m hide_duck.detection.finetune plan \
  --collection-size 100 \
  --synthetic-55 data/synthetic-55/data.yaml \
  --synthetic-100 data/synthetic-100/data.yaml \
  --validation data/synthetic-val-50/data.yaml
```

The 100-image command still requires `--synthetic-55` so it can verify that the
entire first collection is unchanged inside the second. Every dataset must
pass its source, split, checksum and independent-review checks. Source labels
such as `synthetic` are declarations to audit against the generation records;
the code cannot determine photographic provenance from pixels.

For this experiment, prepare both reviewed training collections before either
run and pass both to each command. The shared 55 images must retain identical
annotations and capture groups. Synthetic validation contains only `val`;
the training collections contain only `train`. The checks reject shared image
hashes or capture groups between the 100 training images and validation, but
cannot detect visually similar scenes with different bytes and group IDs.
Check those manually against the original reference and generation registers.

The included checkpoint is the default. `--checkpoint` can relocate it, but
the bytes must match the required hash; this option does not allow SF55 or
other model weights as the starting point. `--config` selects the shared
configuration. Use one unchanged configuration for the primary comparison.
The plan prints the requested device from that configuration without probing
hardware. `--device` is a training-only option.

## Fixed training budget

The default shared settings are:

| Setting | Both runs |
| --- | --- |
| Seed | 42 |
| Input resolution | 640 pixels |
| Sampling epochs | 20 |
| Full batches per sampling epoch | 10 |
| Images per batch | 8 |
| Optimiser updates | 200 |
| Total sampled images | 1,600 |
| Sampling | Uniform with replacement |
| Optimiser | AdamW |
| Initial learning rate | 0.0001 |
| Final learning-rate factor | 0.01 |
| Weight decay | 0.0005 |
| Warm-up epochs | 0 |
| Gradient accumulation | None; nominal batch equals actual batch |
| Early stopping | Disabled |
| Automatic mixed precision | Disabled |
| Data-loader workers | 0 |

A sampling epoch draws 80 images; it is not one pass through every image in
the collection. Both runs therefore have 20 sampling epochs and 200 actual
updates. With replacement, the expected draws per image are approximately
29.09 for SF55 and 16 for SF100. Individual images receive different counts;
the run records their actual sampling exposure.

The primary checkpoint is `best.pt`, selected using synthetic-validation AP50-95
under the pinned detector backend. Each complete training run performs all
200 updates, but its selected checkpoint may come from an earlier sampling
epoch. This compares validation-selected models under the same maximum
200-update training budget; it does not require both selected weight files
to contain exactly 200 updates. Record `best_checkpoint_sampling_epoch` and
`best_checkpoint_optimizer_updates` from `run.json`. Keep `last.pt`, which
represents the completed 200-update state, as a secondary fixed-final-state
comparison. Decide this policy before test access and do not choose between
best and last according to test scores.

The trainer checks the update budget. An out-of-memory error, invalid loss or
recovery that changes the planned number of updates makes the run fail its
budget check, rather than silently turning it into a different comparison.
Record failed attempts and review the cause before a separately recorded rerun.

## Run each comparison independently

After reviewing the plan, run:

```bash
python -m hide_duck.detection.finetune train \
  --collection-size 55 \
  --synthetic-55 data/synthetic-55/data.yaml \
  --synthetic-100 data/synthetic-100/data.yaml \
  --validation data/synthetic-val-50/data.yaml \
  --device auto

python -m hide_duck.detection.finetune train \
  --collection-size 100 \
  --synthetic-55 data/synthetic-55/data.yaml \
  --synthetic-100 data/synthetic-100/data.yaml \
  --validation data/synthetic-val-50/data.yaml \
  --device auto
```

The trainer starts from B0 for each invocation, with new optimiser state. The
shared schedule fixes the number of full batches per epoch and total epochs,
using replacement sampling from the selected synthetic collection. Effective
batch size and optimiser-update count therefore match even though the
collections have different image counts. The 50 synthetic validation images are evaluated during training and do not
enter optimisation batches. The real test is never opened by this command.

Record actual epochs, total sampled images and per-image exposure. Images in
the 55-image collection will on average be sampled more often than images in
the 100-image collection. Do not equalise epochs over ordinary full-dataset
passes instead: that would give the larger set more updates. Any such follow-up
must be separately declared and reported.

## Keep the run records

The default output root is `outputs/synthetic-finetuning`; `--output` can
select another root. Each invocation creates a new run directory identifying
SF55 or SF100 and prints its path. Keep these records together:

| File | Purpose |
| --- | --- |
| `input-baseline.pt` | Exact starting checkpoint copied into the run |
| `run.json` | Run identity, status, versions and recorded settings |
| `dataset-audit.json` | Reviewed input datasets, checksums and subset checks |
| `effective-config.yaml` | Configuration actually used |
| `data.train-val.yaml` | Synthetic training and separate synthetic validation inputs |
| `train-images.txt` and `validation-images.txt` | Exact image lists |
| `sampling-exposure.json` | Actual draws per training image |
| `train/weights/best.pt` and `train/weights/last.pt` | Validation-selected and final weights |
| `validation.json` | Saved evaluation of the selected checkpoint on synthetic validation |

Training tracking defaults to `--tracking disabled`. Optional `offline` and
`online` modes use `--wandb-project` and `--wandb-entity` when needed. Online
tracking requires the account setup in [the W&B guide](wandb.md); it is not
required for local training. The plan audit does not start a tracking run.

Preserve the shared configuration, collection versions, review logs and run
records even for a null result or failure. New runs must not overwrite old
evidence. Keep the repository's original B0 checkpoint unchanged.

The plan and run record a `comparison_fingerprint`. Matching fingerprints
require the same baseline, unchanged shared training settings, validation
collection and frozen 55-image collection. Compare them when checking the two
runs, along with their recorded device and hardware. Keep the 100-image
collection's separate fingerprint to identify the additional data exactly.

## Compare all three on a sealed real test set

B0 is already trained. Keep its saved weights. Only SF55 and SF100 need new
training. The primary checkpoint for each is `best.pt`, selected by the same
synthetic validation set. Freeze this policy and one confidence threshold
before examining test predictions. The comparison command defaults to a
shared confidence of 0.25, matching IoU 0.50 and native AP confidence floor 0.001.
These are separate settings; AP integrates a confidence-ranked curve.

Reserve new real capture groups that are absent from the original baseline
training/validation data and generator references. Include ordinary, partial,
heavy, multiple-duck and no-duck scenes. Annotate this test independently,
without baseline proposals. Prepare a test-only export:

```bash
python -m hide_duck.data.dataset prepare ~/Downloads/real-occlusion-test.zip --output data/real-occlusion-test --source-kind real --required-splits test
```

Complete its independent review. Replace `PATH_TO_SF55_RUN` and
`PATH_TO_SF100_RUN` below with the completed run directories printed by the
training commands. Each must contain `run.json` and its audited inputs.
The `plan` command audits the collections and checkpoint identities without
running inference; `evaluate` runs the frozen final comparison:

```bash
python -m hide_duck.detection.compare plan --sf55-run PATH_TO_SF55_RUN --sf100-run PATH_TO_SF100_RUN --test data/real-occlusion-test/data.yaml --baseline-data data/real-pilot-55/data.yaml --confidence 0.25
python -m hide_duck.detection.compare evaluate --sf55-run PATH_TO_SF55_RUN --sf100-run PATH_TO_SF100_RUN --test data/real-occlusion-test/data.yaml --baseline-data data/real-pilot-55/data.yaml --confidence 0.25 --device auto
```

This compares B0, SF55 and SF100 on the same real test images. It checks the
training records, shared comparison settings, exact checkpoints, nested 55
membership and dataset isolation. Retain the generated `comparison.json`,
raw predictions, `metrics.csv` and `report.md`. Report AP50-95, AP50,
fixed-threshold precision/recall/F1, scene-condition recall, and the fraction
of no-duck images with a false detection, with image/object/group counts.

The current annotations store occlusion at image level. Condition rows are
therefore results for objects in scenes with that condition. They cannot
establish per-object occlusion recall in mixed-visibility scenes. Small
condition counts, one training seed and correlated scenes limit conclusions;
a synthetic validation improvement need not transfer to the real test.
Do not tune the models after inspecting the sealed test.

## Consolidate the CoreWeave W&B report

Use the existing Weights & Biases project for the CoreWeave report. To log
training histories, add `--tracking online --wandb-project hide-the-duck` to
both training commands after `wandb login`. Offline runs can also retain
local histories for the final report.

After the real comparison completes, install the report integration and
publish the saved results. Replace `PATH_TO_COMPARISON_JSON` with the actual
file printed by `evaluate`:

```bash
python -m pip install -e '.[baseline,tracking,reports]'
wandb login
python -m hide_duck.detection.compare publish --comparison PATH_TO_COMPARISON_JSON --wandb-project hide-the-duck
```

Use `--wandb-entity` when selecting a specific workspace. The command creates
a consolidated W&B Report with the three-model results, training records,
checkpoint and dataset identities, settings and limitations. It needs actual
completed results and an authenticated account; generating code or a plan
does not create a completed experiment report. Publishing failures retain the
local comparison. Raw photographs and review notes are not uploaded by this
report command.

B0 versus either fine-tuned model measures change after extra synthetic
training; it does not isolate synthetic content from the effect of more
updates. SF100 versus SF55 measures the additional 45 images under the same
update budget. A null or worse result belongs in the report too.
