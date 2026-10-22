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

The recommended first budget is **30 pilot candidates, then 300 candidates in
total**, aiming for about **200 reviewed, annotated images**. These are practical
planning targets, not a measured optimum or a guarantee that random-weight
training will have enough data. Use the identical approved collection for SF
and S0.

| Main condition | Total candidates | Approved-image target |
| --- | ---: | ---: |
| Partial occlusion | 75 | 50 |
| Heavy occlusion | 75 | 50 |
| Multiple ducks | 60 | 40 |
| No duck | 45 | 30 |
| Ordinary views | 45 | 30 |
| Total | 300 | 200 |

From the repository root on the Mac, first inspect the pilot plan:

```bash
python scripts/generate_occlusion_batch.py --stage pilot
```

The default plan does not write files, download weights or generate images.
The wrapper selects ten unobscured, labelled reference images from the original
real training manifest, checks their SHA-256 values and spreads the selection
across the available capture groups. Ten reference images do not establish ten
independent groups; the current pilot records only three training groups.
Inspect the selected references before generation.

Generate the 30-image pilot, six candidates per condition:

```bash
python scripts/generate_occlusion_batch.py --stage pilot --run
```

Review image identity, actual duck counts, visible boundaries, occlusion and
scene variety before proceeding. If prompts need revision, record the changes
and repeat the pilot with a new output directory. Freeze the revised prompts
and selection rules before the main batch.

The batch's scene, viewpoint, lighting and occluder choices and its condition
instructions are in `scripts/generate_occlusion_batch.py`. Preserve the script
version and each saved batch plan when changing these instructions.

Generate the remaining 270 candidates:

```bash
python scripts/generate_occlusion_batch.py --stage main --run
```

The stages use different case IDs and seeds. Each batch writes a fresh directory
with a batch plan, per-reference prompt files and the existing generator's image
manifests. The old five-case feasibility file is separate. Generation still uses
the same pinned FLUX.2/MLX runner, 768 x 768 images and one image at a time.

Treat the table as candidate allocation and review targets, not automatic labels.
A candidate that misses its requested condition must be reclassified or rejected.
Top up deficient conditions without lowering the acceptance rules. Review before
annotation, then load approved images into the annotator in batches of 50 to 100;
the workspace is limited to 200 images and 250 MB. Keep originals, project JSON
backups, YOLO exports and generation manifests together.

The previous Mac measured about 108 seconds for one image. A simple extrapolation
is about 54 minutes for 30 or nine hours for 300, before review and annotation.
This is not a benchmark for the current Mac; time the pilot to estimate its
actual batch duration.

Two hundred accepted images make an initial comparison feasible, but do not
establish the ceiling of a detector trained from random weights. Predeclare any
larger-data or longer-training follow-up and keep its result separate from the
matched-budget comparison. See [the experiment protocol](occlusion-experiment.md).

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
compare the saved baseline (B0), synthetic-only fine-tuning (SF), and random-initialised
YOLO11n trained on exactly the same synthetic collection (S0), using fixed real
evaluation images. No detector improvement is claimed before evaluation.

For dependency/setup checks later:

```bash
python -m pip check
python -m pytest
```

This generator environment does not install Gradio, Ultralytics or W&B. Use the original
project environment for those components. There is no generation webpage to start here.
