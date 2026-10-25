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

**Stop before the main batch.** The first 30-image pilot generated files, but
did not reliably produce the requested occlusion. All candidates remain
unreviewed. See [the pilot review](../experiments/flux2-occlusion-pilot-20261022-review/results.md)
for the verified source records and visible failures. No approved synthetic
collection or detector result has been produced from that pilot.

Review feedback on the mixed probe reports useful images but insufficient
edge placement and extreme changes in target size. Those outputs have not
been independently inspected here. The next step is a framing probe that
adds edge and corner placements, extreme close-ups and extreme wide views
to the existing variation in occlusion, poses, backgrounds and clutter.
This is a manual review gate; the batch script does not enforce
it. Do not launch `--stage main` merely because generation finished.

### Controlled occlusion probe

From the repository folder on the Mac, pull the changes, activate `.venv-flux`
and inspect the default framing 12-image plan:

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
`python scripts/generate_occlusion_batch.py --stage pilot`, then add `--run`
to generate. The override must identify a single-duck member of that list.
Repeat with a second reference before bulk generation.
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

### Review before generating more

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

As a practical gate, require at least two usable partial examples and two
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

Repeat the usable patterns with a second reference before a fresh full pilot.
The wrapper fixes seeds within each profile. Test additional seeds in a
separate recorded trial rather than changing the original prompt file. This
small gate does not establish a dependable acceptance rate. If it fails, revise
the method before generating a large pool.

The crop is diagnostic only. The bulk batch script still uses full references.
A successful cropped probe does not validate that different conditioning path.
The framing, varied and mixed prompts also remain separate from the bulk wrapper's
`occlusion-v2` prompts. Resolve the full-reference comparison and explicitly
integrate any chosen cropping or prompt changes before using a probe result to
justify bulk generation. Then review a fresh full pilot of that recorded
configuration.

### Revised full pilot and collection targets

The bulk wrapper now records prompt revision `occlusion-v2`, `v2-` case IDs and
fresh seeds starting at 650001. Occlusion cases use low horizontal views,
targets about one quarter of the picture width, and an explicit foreground
occluder with a visible boundary. They do not request overhead views. These
changes are unverified until generated and reviewed.

After the occlusion and variety checks and conditioning choice are resolved,
inspect the revised full pilot plan, then generate it on the Mac:

```bash
python scripts/generate_occlusion_batch.py --stage pilot
python scripts/generate_occlusion_batch.py --stage pilot --run
```

Review that new 30-image pilot before considering the main stage. Preserve the
old pilot as revision 1 evidence. Do not combine its 30 images with revision 2's
53-image main stage and describe the result as one consistent 83-image plan.
Keep prompt revisions, plans, seeds, original images and review decisions.

The 12-image probe does not change the approved targets:

| Main condition | SF55 | SF100 |
| --- | ---: | ---: |
| Partial occlusion | 16 | 30 |
| Heavy occlusion | 16 | 30 |
| Multiple ducks | 11 | 20 |
| No duck | 6 | 10 |
| Ordinary views | 6 | 10 |
| Total | 55 | 100 |

The older allowances of 83 candidates for 55 approvals and 150 for 100 assumed
roughly two-thirds usable yield. The current occlusion failures do not support
that assumption. After the revised gate, record actual usable yield per
condition and revise generation counts, with a contingency for further
rejections. Zero usable examples requires a method change, not blind scaling.
Never weaken review rules to fill the table. The script still offers stages
of 30, 53 and 67 candidates; these counts are scheduling units, not promises
of enough valid images.

Use baseline-assisted annotation only after image selection. Preserve all
55 approved members when later adding 45 to reach 100. Neither approved set
exists yet. Both SF55 and SF100 independently start from B0, with no additional
real images in training; new real photographs supply validation and sealed
test only. Follow [the fine-tuning guide](synthetic-finetuning.md) only after
dataset preparation and independent review.

The recorded 30 image calls in the first pilot total 829.1 seconds, with median
29.11 seconds and range 21.0 to 29.8 seconds. These are generation-call timings,
not end-to-end batch or review time. Twelve calls at that median would take roughly
six minutes, but the new probe's duration has not been measured. The earlier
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
real training references only. New real validation and test photographs cannot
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
