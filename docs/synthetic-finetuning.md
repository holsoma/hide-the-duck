# Fine-tune the baseline on 55 and 100 synthetic images

These commands run the [occlusion experiment](occlusion-experiment.md):

| Run | Starting weights | Training images |
| --- | --- | --- |
| B0 | Saved `checkpoints/baseline-20261006.pt` | No additional training |
| SF55 | Exact B0 checkpoint bytes, fresh optimiser | 55 approved synthetic images |
| SF100 | Exact B0 checkpoint bytes, fresh optimiser | The same 55 images plus 45 approved synthetic images |

Run SF55 and SF100 independently. Do not initialise SF100 from SF55. The
original baseline was trained on 45 real photographs with 10 real validation
photographs. Neither original nor new real photographs enter these fine-tuning
training batches. New real photographs supply validation and sealed test only.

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

## Prepare new real validation photographs

Reserve new capture groups for validation and separate groups for sealed test.
Both must be separate from the original real training groups and generator
references. Include ordinary, partially occluded, heavily occluded, multi-duck
and no-duck photographs. Keep related frames and clear/occluded pairs in one
group. Select the real validation groups as **val** in the annotation workspace
and export them separately:

```bash
python -m hide_duck.data.dataset prepare \
  ~/Downloads/real-occlusion-val.zip \
  --output data/real-occlusion-val \
  --source-kind real --required-splits val
```

Complete independent review in `data/real-occlusion-val/reviews.csv`, then audit:

```bash
python -m hide_duck.data.dataset validate \
  data/real-occlusion-val/data.yaml --required-splits val
```

Use real validation for settings and checkpoint selection only. Do not include
test images in this directory, use either split as generator references or
change prompts after inspecting their results. Annotate the sealed test
independently without baseline proposals and retain it for the frozen final
evaluation. The original ten baseline validation photographs are historical
development data, not a new sealed test.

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
  --validation data/real-occlusion-val/data.yaml

python -m hide_duck.detection.finetune plan \
  --collection-size 100 \
  --synthetic-55 data/synthetic-55/data.yaml \
  --synthetic-100 data/synthetic-100/data.yaml \
  --validation data/real-occlusion-val/data.yaml
```

The 100-image command still requires `--synthetic-55` so it can verify that the
entire first collection is unchanged inside the second. Every dataset must
pass its source, split, checksum and independent-review checks. Source labels
such as `synthetic` are declarations to audit against the generation records;
the code cannot determine photographic provenance from pixels.

SF55 can be planned and trained before the 100-image collection exists. For
SF100, both reviewed collections are required, and the shared images must
retain identical annotations and capture groups. Real validation must contain
only the `val` split; synthetic collections must contain only `train`. The
checks reject shared image hashes or capture groups between training and real
validation, but cannot detect visually similar scenes with different bytes
and group IDs. Check these manually against the original reference register.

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

The primary checkpoint is `best.pt`, selected using real-validation AP50-95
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
  --validation data/real-occlusion-val/data.yaml \
  --device auto

python -m hide_duck.detection.finetune train \
  --collection-size 100 \
  --synthetic-55 data/synthetic-55/data.yaml \
  --synthetic-100 data/synthetic-100/data.yaml \
  --validation data/real-occlusion-val/data.yaml \
  --device auto
```

The trainer starts from B0 for each invocation, with new optimiser state. The
shared schedule fixes the number of full batches per epoch and total epochs,
using replacement sampling from the selected synthetic collection. Effective
batch size and optimiser-update count therefore match even though the
collections have different image counts. Real validation images are used only
for evaluation.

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
| `data.train-val.yaml` | Synthetic training and separate real validation inputs |
| `train-images.txt` and `validation-images.txt` | Exact image lists |
| `sampling-exposure.json` | Actual draws per training image |
| `train/weights/best.pt` and `train/weights/last.pt` | Validation-selected and final weights |
| `validation.json` | Saved evaluation of the selected checkpoint on real validation |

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

## Compare on real photographs

Use validation to select checkpoints and one shared confidence threshold.
Freeze these choices, labels and evaluation code before accessing the sealed
test. Compare B0, SF55 and SF100 on the same test groups, following
[the evaluation protocol](evaluation.md). Report full-set AP50-95, partial- and
heavy-occlusion recall, ordinary-scene results, negative-image false-positive
rate and multi-duck results with counts and uncertainty.

Use each run's validation-selected `best.pt` for the primary comparison.
Report `last.pt` results separately if that secondary comparison was declared
before opening the test.

B0 versus either fine-tuned model measures a change after extra synthetic
training; it does not isolate synthetic content from the effect of more
updates. SF100 versus SF55 tests the additional 45 images under the fixed
budget. More images are not assumed to improve the result.
