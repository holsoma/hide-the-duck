# FLUX.2 Klein 4B on Apple Silicon

This workflow provides offline reference-image generation. It was restored from
`feat/flux2-klein-feasibility`, implementation commit
`1a9c150fe4b64f714bc01118313adeaf2317d488`, preserving its pinned runner and
dependencies. The feasibility prompt file also retains the later partial-occlusion
and distractor refinements from `bb5bead`. Generation runs on the Mac, separately
from the annotation page.
SDXL scripts, environments and results remain separate. For the new collection
and detector comparison, follow [the occlusion experiment](occlusion-experiment.md).

## Model and runtime

- Distilled `black-forest-labs/FLUX.2-klein-4B`, using native **MLX/Metal**, not PyTorch MPS.
- Pre-quantized `mlx-community/flux2-klein-4b-4bit`, revision
  `860e87183ceb29e39627c0612ebd66d8ea66e68c` (approximately 4.6 GB).
- MFLUX 0.21.0, 4 steps, guidance 1.0, low-RAM mode, 1 GB MLX cache limit.
- Default 768 x 768. One image at a time; a fresh subprocess releases model memory between cases.
- Tested environment: Python 3.11.16, macOS 26.6.2, Apple M4, 16 GB unified RAM.
  The exact dependency lock is `requirements/flux2-mac.txt`; it targets this Mac environment.

The quantized checkpoint is a community conversion, not a separate BFL-trained model.
Its safetensors and tokenizers are pinned; no remote Python model code is executed.
References: [BFL model](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B),
[quantized weights](https://huggingface.co/mlx-community/flux2-klein-4b-4bit),
[MFLUX editing documentation](https://github.com/mflux-community/mflux/blob/main/src/mflux/models/flux2/README.md).

## Setup once

From the repository directory, run:

```bash
bash scripts/setup_flux2_mac.sh
source .venv-flux/bin/activate
```

The script creates a separate `.venv-flux`, installs the locked dependencies and editable
project, checks dependencies, runs tests and confirms Metal availability. It does not
download model weights. First generation downloads only the pinned quantized snapshot
to the Hugging Face cache (normally `~/.cache/huggingface/hub`). Later runs reuse it.
Keep at least 6 GiB free before running, with additional room for macOS swap if memory
pressure is high. Close other memory-heavy apps and plug in the laptop.

**No WANDB_ENTITY, W&B API key, IP-Adapter, SDXL revision or model API key is required.**
These weights are public/ungated. An optional Hugging Face login can help with download
rate limits, but is not a prerequisite. `HF_HOME` is optional; use the same cache setting
between runs. Old SDXL exports do not control this runner.

## Start one image

The earlier verification Mac had the setup installed and weights cached. On a
different or unconfigured Mac, complete setup first. The `small-clutter` case
was generated and visually inspected at the default 768 x 768: approximately
108 seconds, reported peak MLX allocation 5.84 GB. Other cases and resolutions are
not yet hardware-tested. See [the verification report](../experiments/flux2-klein-feasibility/report.md).
You do not need to rerun setup on this Mac unless rebuilding the environment.

For the existing local reference, run from this checkout:

```bash
source .venv-flux/bin/activate
python -m hide_duck.generation.flux2_mac \
  --reference ../ref_duck.jpg \
  --source-id duck_ref_01 \
  --case small-clutter \
  --run
```

The default output directory is a fresh timestamped folder under
`outputs/generator/flux2-klein-4b/`. The command prints its exact location.
Remove `--run` for a plan-only check: no model downloads, generation or output writes.

This is image editing: the reference supplies the duck's appearance and the instruction
asks the model to replace the white background and put that duck into a detailed scene.
It is not a pixel-exact cut-and-paste: appearance, scale and object count may still drift.
There is no negative prompt or SDXL-style adapter-strength setting.

## Generate the occlusion experiment collection

Generate one pool of **150 candidates**, then review and select 55 images.
Freeze those images, labels and capture groups, and add 45 from the same pool
to make 100. The first 55 remain unchanged inside the 100-image collection.

From the repository folder on the Mac, update the checkout, activate the
existing generator environment and inspect the plan:

```bash
git pull --ff-only origin main
source .venv-flux/bin/activate
python scripts/generate_occlusion_batch.py --stage full
```

The dry run prints the complete plan without writing outputs, downloading
weights or generating images. To generate the 150 candidates:

```bash
python scripts/generate_occlusion_batch.py --stage full --run
```

Omitting `--stage full` selects the same plan. Each run creates a fresh
`outputs/generator/flux2-occlusion-full-v6-<timestamp>` directory. Keep its batch
plan, reference inputs, prompts, generated images and per-reference manifests.
Do not rerun a completed plan merely to obtain a different output directory;
the fixed seeds would repeat its candidates. The compatibility stages
`pilot`, `main` and `extension` are disjoint subsets of the same full plan,
with identical case IDs, seeds and reference assignments. Do not run them
in addition to `full`.

Revision `occlusion-v6` uses ten validated original training references from
`data/real-pilot-55`. Each reference is cropped around its labelled duck with
15% padding on each side, clipped to the source image boundary. The crop is a
new PNG; source photographs are unchanged. Original hashes, capture groups,
labelled boxes, crop coordinates and model-input checksums remain recorded.
New real test photographs must not be generator references.

The full plan combines partial and heavy occlusion with different visible
body parts, rotated, balanced and wedged poses, backgrounds, clutter and
non-duck distractors. It includes central placements, all four edges and all
four corners. Five requested complete primary-duck widths cover both modest
and extreme changes in size:

| Framing | Complete primary-duck width as a share of image width |
| --- | --- |
| Extreme close | 70 to 85% |
| Close | 40 to 55% |
| Medium | 20 to 30% |
| Wide | 10 to 14% |
| Extreme wide | 4 to 6% |

These widths describe the intended complete duck, not its visible box after
occlusion. The complete duck should fit inside the frame; cropping at a border
does not count as occlusion. No-duck scenes have no target width. The prompt
fields record intentions and do not establish that an output meets them.

| Main condition | Candidates | Frozen 55 approved | Nested 100 approved |
| --- | ---: | ---: | ---: |
| Partial occlusion | 45 | 16 | 30 |
| Heavy occlusion | 45 | 16 | 30 |
| Multiple ducks | 30 | 11 | 20 |
| No duck | 15 | 6 | 10 |
| Ordinary | 15 | 6 | 10 |
| Total | 150 | 55 | 100 |

Review actual duck identity, occlusion, visible parts, placement, size, scene
variation and annotation feasibility with detector scores hidden. Record
rejections and missing coverage. A pool of 150 allows rejections but does not
guarantee 100 suitable images; do not weaken acceptance rules to fill a quota.
If a condition is short, record the shortfall and use a separately recorded
replacement generation. See the review rules below and
[the selection protocol](occlusion-experiment.md#3-generate-and-select-synthetic-candidates).

The first 30-image pilot did not reliably produce the requested occlusion.
Its [review](../experiments/flux2-occlusion-pilot-20261022-review/results.md)
remains historical evidence. Later feedback prompted the added body-part,
scene and framing variations now used in the full batch. Earlier outputs do
not automatically join this pool or become approved training data.

## Generate separate synthetic validation images

Use one fixed collection of **50 approved synthetic validation images** for
both SF55 and SF100. Generate **75 new candidates** to allow rejection during
review. Keep this collection separate from all 100 training images.

From the repository folder on the Mac, activate the existing `.venv-flux`
environment and inspect the new validation plan:

```bash
git pull --ff-only origin main
source .venv-flux/bin/activate
python scripts/generate_validation_batch.py --training-batch outputs/generator/flux2-occlusion-full-v6-20261025T111644263445Z
```

Use your actual completed training batch directory if it differs. Generate
the planned 75 candidates with:

```bash
python scripts/generate_validation_batch.py --training-batch outputs/generator/flux2-occlusion-full-v6-20261025T111644263445Z --run
```

The planner reads the training batch's reference records, excludes those ten
source image IDs, and selects ten other eligible original training photographs.
It uses new scenes and seeds starting at 800001 while retaining the pinned
FLUX.2 Mac workflow and padded reference crops. The new references may still
share original real capture groups. Distinct reference IDs and seeds therefore
do not establish independent real-scene validation.

| Main condition | New candidates | Approved validation images |
| --- | ---: | ---: |
| Partial occlusion | 23 | 15 |
| Heavy occlusion | 23 | 15 |
| Multiple ducks | 15 | 10 |
| No duck | 7 | 5 |
| Ordinary | 7 | 5 |
| Total | 75 | 50 |

Review validity, actual occlusion and annotation feasibility before viewing
model scores. Record failures and avoid duplicate images or related generated
scene groups across training and validation. Select and freeze the 50 images,
labels and groups before either fine-tuning run. Export them as synthetic
**val** images and complete independent review. Candidate counts do not
guarantee enough approved images. Keep any replacement generation recorded.

Both models use the same validation set during training. New real photographs
remain sealed for the final three-model test. See the
[dataset preparation and training commands](synthetic-finetuning.md).

### Controlled occlusion probe

The preserved probe profiles are optional diagnostics. The full batch already
includes cropped references and the expanded variations; another probe is not
a prerequisite. To inspect the default framing 12-image plan:

```bash
git pull --ff-only origin main
source .venv-flux/bin/activate
python scripts/generate_occlusion_probe.py --profile framing
```

Without `--run`, this prints the plan without writing outputs, downloading
weights or generating images. Generation requires an Apple Silicon Mac:

```bash
python scripts/generate_occlusion_probe.py --profile framing --run
```

The default `--profile framing` uses 12 prompts from
`experiments/flux2-occlusion-probe-v5/prompts.json`, with seeds 690001 to 690012.
Omitting `--profile framing` selects the same plan. Its coverage is:

| Intended condition | Candidates | Requested distances |
| --- | ---: | --- |
| Ordinary, unobscured duck | 3 | Extreme close, medium and extreme wide |
| Partial occlusion | 3 | Extreme close, medium and extreme wide |
| Heavy occlusion | 3 | Extreme close, medium and extreme wide |
| Multiple ducks | 3 | Extreme close, medium and extreme wide |

The requested complete primary-duck width is 70 to 85% of the image for extreme
close-ups, 20 to 30% for medium views and 4 to 6% for extreme wide views.
These are composition targets, not measurements of the visible box after
occlusion. Every case requests a visible part of a duck within 1 to 2% of a
named frame border, with all four edges and all four corners represented
across the plan. Corner cases request visible parts near both named borders.
The complete duck must fit inside the frame even where an object hides it.
The intended truncation is none: a duck cut off by the photograph is a
different condition from a duck hidden by a foreground object.

Multiple-duck cases request exactly two ducks. The extreme close-up has one
large foreground duck and a smaller background duck, 8 to 12% of the image
width, at a different depth. It does not request two ducks each filling most
of the frame. Medium and extreme wide pairs use separate edges, with each
duck at the requested size. Backgrounds, clutter, non-duck distractors,
visible body parts and supported, rotated or wedged poses still vary.
These combinations test composition; they do not isolate each factor's effect.

Each case records `placement`, `framing` and `truncation` alongside
`occlusion_pattern`, `pose`, `visible_parts`, `hidden_parts`, `distance`,
`background`, `clutter` and `distractors`. All are prompt intentions, not
verified contents, measurements or annotation labels. Software checks do not
establish image quality; the new profile needs generation and visual review.

Earlier profiles and seeds are preserved. `--profile mixed` uses the twelve
v4 cases (680001 to 680012), including two multiple-duck scenes and one
no-duck scene. `--profile varied` uses the six v3 pose cases (670001 to
670006). `--profile control` uses the six v2 fixed-card cases (660001 to
660006), repeating each partial or heavy arrangement with three seeds.
Replace `framing` in the commands above to run a comparison. The new framing
probe has no negative case; no-duck images remain required for the collection.

The default dataset is `data/real-pilot-55`. The script validates the original
training references and their checksums, selecting the largest single-duck
box in pixels from the ten eligible references by default. It creates a reference
crop around the visible duck box with 15% padding, reducing background context.
It records the original image hash, source group, box and crop metadata. The
cropped PNG is a new file inside the new run; the source photograph is unchanged.
This is reference preparation, not masking or inpainting the generated image.

Choose another of the ten validated references by its full image SHA-256:

```bash
python scripts/generate_occlusion_probe.py \
  --reference-id FULL_TRAINING_REFERENCE_SHA256
```

Replace the placeholder with a full ID from the bulk wrapper's dry-run
`references` list, available with
`python scripts/generate_occlusion_batch.py --stage full`, then add `--run`
to generate. The override must identify a single-duck member of that list.
A second reference can test whether a useful pattern depends on one source.
For a diagnostic comparison using the same full photograph instead of the
default crop, inspect and run a separate plan:

```bash
python scripts/generate_occlusion_probe.py --full-reference
python scripts/generate_occlusion_probe.py --full-reference --run
```

Keep the reference ID and other settings fixed when comparing crop and full
reference. If using a custom `--reference-id`, pass it to both commands too.
Outputs go into fresh `flux2-occlusion-probe-v5-<timestamp>` directories for the
framing profile, `flux2-occlusion-probe-v4-<timestamp>` for mixed,
`flux2-occlusion-probe-v3-<timestamp>` for varied, or
`flux2-occlusion-probe-v2-<timestamp>` for control, under
`outputs/generator/`. Each contains `probe-plan.json`, generated images and the
generator manifest. Existing results are kept separate. All profiles use the
same reference preparation and provenance records. Generating a probe does not
approve any of its images for the 55- or 100-image collection.

### Review the candidates

Review without detector scores. A usable occlusion example must contain an
identifiable physical rubber duck and an opaque foreground object that hides
part of it from the stated camera. Being beside an object, on top of a box or
small in the picture is not occlusion. Rotation, precarious balance or being
wedged also does not establish occlusion without visible overlap. Check that
the pose has plausible support, without fused objects or an impossible body.
A duck inside a cup can be occluded if the cup genuinely hides its body;
assess the visible image rather than its prompt. Exclude malformed or
unresolved targets instead of assigning an
assumed positive box. A tail or yellow body fragment alone may not identify a
duck reliably; reject it if identity cannot be resolved from the image.

Use the [existing annotation rules](occlusion-experiment.md#2-define-the-target-conditions-before-scoring):
one visible-extent box and one visibility condition per identifiable duck.
Partial means at least half its apparent area remains visible; heavy means
less than half remains visible but identity is clear. These are calibrated
human estimates, not percentages measured from a box. A fully hidden or
unrecognisable fragment is not automatically a heavy positive or a confirmed
negative. Count actual ducks, not the number requested in the prompt.

For an optional probe, look for at least two usable partial examples and two
usable heavy examples after assigning their actual categories. Check variety
separately: retain different visible body parts and at least two different
poses or orientations. Six versions of a head above a barrier do not pass this
variety check. For the framing probe, check the actual distance from visible
duck parts to the requested borders, whether all four edges and corners are
represented, and whether extreme close and extreme wide images differ
substantially from medium views. A hidden outline near an edge does not meet
the visible-part placement request. Record any unexpected clipping separately;
it cannot satisfy the requested occlusion. Backgrounds must vary, with sparse
and cluttered scenes represented across occlusion levels.

Record actual visible parts, framing, placement, truncation, distance, clutter,
distractors, background, pose, support, duck count and rejection reason against
each case ID. Do not label a yellow distractor as a duck. Check every intended
multi-duck image for missed or fused targets. Confirm negatives when reviewing
the mixed profile or later collection candidates. A tiny, heavily hidden
fragment must still identify a duck clearly; reject unresolved examples and
record the case as a failure. Record missing edge, scale or scene coverage and
revise those cases before scaling. Keeping only close ducks after every wide
occluded case fails does not pass the coverage check. Do not infer complete
hidden-body dimensions or visibility percentages from visible boxes.

The probe wrapper fixes seeds within each preserved profile. Additional probe
seeds belong in a separate recorded trial. Probe success does not establish
the usable yield of the full batch; record the full pool's actual acceptance
counts by condition, reference, framing and scene variation.

### Freeze the nested collections

Fix a deterministic selection order, category quotas and acceptance rules
before detector scoring. Select the first suitable candidates in that order,
checking validity and diversity with model confidence hidden. Freeze and
checksum the first 55 images, labels and capture groups. Add exactly 45 more
from the same 150-candidate pool: 14 partial, 14 heavy, nine multiple-duck,
four no-duck and four ordinary images. Keep every frozen member unchanged.
Record any later correction and apply it consistently to both collection
versions before relying on training comparisons.

Use baseline-assisted annotation only after image selection. Preserve all
55 approved members when later adding 45 to reach 100. Both SF55 and SF100
independently start from B0, with no additional real images in training. They
share 50 separate approved synthetic validation images; new real photographs
supply the sealed test only. Follow [the fine-tuning guide](synthetic-finetuning.md) after
dataset preparation and independent review.

The recorded 30 image calls in the first pilot total 829.1 seconds, with median
29.11 seconds and range 21.0 to 29.8 seconds. These are historical generation-call
timings, not end-to-end batch or review time. They do not establish the duration
of the new 75-candidate validation batch. The earlier
single-case 108-second result above describes a different historical setup.

## Run the five feasibility cases

This runs additional, not-yet-reviewed candidates; it is not a pre-validated dataset.

```bash
python -m hide_duck.generation.flux2_mac \
  --reference ../ref_duck.jpg \
  --source-id duck_ref_01 \
  --run
```

Cases: partial occlusion, small target in desk clutter, distant target, unusual viewpoint,
and duck-like distractors. Instructions and fixed seeds are in
`experiments/flux2-klein-feasibility/prompts.json`. These edit-specific instructions are
not an identical-prompt controlled comparison against SDXL.

For your own instruction:

```bash
python -m hide_duck.generation.flux2_mac \
  --reference ../ref_duck.jpg \
  --source-id duck_ref_01 \
  --prompt "Keep the same yellow rubber duck. Replace the white background with a cluttered kitchen table beside a blue mug, books and a plant. Pull the camera back to show the whole kitchen." \
  --seed 42 \
  --run
```

You can set `--width 512 --height 512` for a smaller experiment, or use multiples of 16
between 256 and 1024. Default results and memory measurements do not guarantee every
resolution works on a 16 GB Mac. `--output-dir` must name a new directory; existing
evidence is never overwritten. Ctrl+C stops generation; completed images are preserved.

## What to check after generation

Every run saves PNGs, MFLUX metadata sidecars and an incremental `manifest.json` with
model revision, reference checksum, source id, prompts, seeds, dimensions, versions,
timings, output checksums and failure status. The manifest does not include credentials.
Successful generation is marked `generated_unreviewed`, not automatically approved.

For the original five feasibility cases, check that the duck remains the intended
rubber toy, exactly one target is visible, the requested condition is present,
and a usable bounding box can be annotated. For new prompts that intentionally
request multiple ducks or no duck, review against that intended count and label
the actual visible targets. A prompt is not an annotation. Reject failures and
annotate accepted images.
The supplied source id is provenance, not proof of a training split: use original
real training references only. New real test photographs cannot
be generator references. Follow the [current experiment protocol](occlusion-experiment.md):
compare the saved baseline B0 with SF55 and SF100 on fixed real
evaluation images. Start both fine-tuning runs independently from B0, retain
the fixed 55-image subset within the 100-image collection and add no real
training images. No detector improvement is claimed before evaluation.

For dependency/setup checks later:

```bash
python -m pip check
python -m pytest
```

This generator environment does not install Gradio, Ultralytics or W&B. Use the original
project environment for those components. There is no generation webpage to start here.
