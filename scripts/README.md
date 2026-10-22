# Scripts

Keep thin command-line wrappers here. Reusable logic belongs in `src/hide_duck/`.
Scripts that require project environment settings must load `.env` explicitly
through `hide_duck.config.load_environment` or `load_config`.

The original 30-image occlusion pilot did not reliably produce the requested
occlusion. Its images remain unreviewed. Stop before the main stage and read
[the pilot review](../experiments/flux2-occlusion-pilot-20261022-review/results.md).

`generate_occlusion_probe.py` plans six controlled cases, three partial and
three heavy. It fixes the camera, table, target size and foreground card, and
uses a 15%-padded visible-duck reference crop by default. Original source hashes,
groups and crop metadata are retained; original photographs are unchanged.
`--reference-id` selects a full SHA-256 ID from the validated training references,
and `--full-reference` tests the full source image instead of a crop. Cropping
is reference preparation, not masking or inpainting the generated image.

```bash
python scripts/generate_occlusion_probe.py
python scripts/generate_occlusion_probe.py --run
```

The default is a dry run without output writes or model downloads. `--run`
requires an Apple Silicon Mac. Review at least two usable partial and two usable
heavy cases out of three each, then repeat with a second reference before a
fresh full pilot. The gate is guidance, not enforced by the batch script, and
new prompts have not yet been shown to pass. See
[the probe instructions](../docs/flux2-klein-mac.md#controlled-occlusion-probe).

`generate_occlusion_batch.py` records revised `occlusion-v2` prompts, fresh
650001-series seeds and `v2-` case IDs. It delegates image generation to the
existing pinned FLUX.2 Mac runner. Its scheduling stages remain:

- `--stage pilot`: 30 candidates, also the default stage.
- `--stage main`: 53 more candidates after a satisfactory pilot of the same revision.
- `--stage extension`: 67 further candidates after reviewing the first collection.

The approved targets remain 55 and 100 images, with the first 55 frozen inside
the 100. The old 83/150-candidate allowances do not reliably fill those quotas
at the observed occlusion quality; revise budgets from reviewed condition
yield after the controlled gate. Do not mix the old pilot and a new main stage
as one consistent plan. The probe's crop is diagnostic; bulk generation still
uses full references until a conditioning change is explicitly implemented.

Without `--run`, the wrapper only prints the plan. It does not write generation
outputs, download weights or generate images. Generation with `--run` requires
an Apple Silicon Mac. Public model weights do not require `.env` credentials.
See [the Mac instructions](../docs/flux2-klein-mac.md#generate-the-occlusion-experiment-collection).

The planned comparison is B0 against SF55 and SF100. Both fine-tuning
runs start independently from `checkpoints/baseline-20261006.pt`, use synthetic
training images only and retain the fixed 55-image collection inside the
100-image collection. New real photographs supply validation and sealed test
only. Use [the synthetic fine-tuning guide](../docs/synthetic-finetuning.md) for
the dedicated `hide_duck.detection.finetune plan` and `train` commands after
dataset preparation and independent review. The generation wrapper does not
train the detector, and available training commands do not establish a result.

