# FLUX.2 Klein 4B on Apple Silicon

This branch adds offline reference-image generation, not a web generation service or
detector training. SDXL scripts, environments and results remain separate.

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

The local setup is already installed and the weights are cached. The `small-clutter`
case was generated and visually inspected at the default 768 x 768: approximately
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

Before using an image for detector training, manually check that the duck remains the
intended rubber toy, exactly one target is visible, the requested condition is present,
and a usable bounding box can be annotated. Reject failures and annotate accepted images.
The supplied source id is provenance, not proof of a training split: confirm the reference
is training-only and do not generate from held-out validation/test photographs.
No detector improvement is claimed until the real-only versus augmented experiment is run.

For dependency/setup checks later:

```bash
python -m pip check
python -m pytest
```

This generator environment does not install Gradio, Ultralytics or W&B. Use the original
project environment for those components. There is no generation webpage to start here.
