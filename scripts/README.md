# Scripts

Keep thin command-line wrappers here. Reusable logic belongs in `src/hide_duck/`.
Scripts that require project environment settings must load `.env` explicitly
through `hide_duck.config.load_environment` or `load_config`.

The original 30-image occlusion pilot did not reliably produce the requested
occlusion. Its images remain unreviewed. Stop before the main stage and read
[the pilot review](../experiments/flux2-occlusion-pilot-20261022-review/results.md).

Review feedback on the mixed probe reports useful images but insufficient
edge placement and extreme changes in target size. Those outputs have not
been independently inspected here.

`generate_occlusion_probe.py` now defaults to `--profile framing`: 12 prompts
in `experiments/flux2-occlusion-probe-v5/prompts.json`, seeds 690001 to 690012.
Ordinary, partial, heavy and multiple-duck conditions each have three cases:
extreme close, medium and extreme wide. Requested complete-duck widths are
70 to 85%, 20 to 30% and 4 to 6% of the image respectively. Each case requests
a visible part within 1 to 2% of a frame border; all four edges and corners
appear across the plan. The whole duck must fit inside the frame, including
where an object hides it. Intended truncation is none; clipping is separate
from occlusion.

Multiple-duck cases request exactly two. The extreme close-up has one large
foreground duck and a smaller background duck, 8 to 12% of image width, at
a different depth. Medium and extreme wide pairs occupy separate edges at
the requested sizes. Backgrounds, clutter, non-duck distractors, visible parts
and supported poses continue to vary. New `placement`, `framing` and
`truncation` fields join `occlusion_pattern`, `pose`, `visible_parts`,
`hidden_parts`, `distance`, `background`, `clutter` and `distractors`. These
record prompt intentions, not measured contents or labels.

`--profile mixed` preserves the twelve v4 cases and seeds 680001 to 680012,
including two multiple-duck cases and one negative. The framing probe has no
negative case; the approved collections still require negatives.
`--profile varied` preserves the six v3 pose cases and seeds 670001 to 670006.
`--profile control` preserves the original six fixed-card cases and seeds
660001 to 660006. Balanced or wedged poses still need an object visibly hiding
part of the duck to count as occlusion.

All profiles use a 15%-padded visible-duck reference crop by default. Original
source hashes, groups and crop metadata are retained; photographs are unchanged.
`--reference-id` selects a full SHA-256 ID from the validated training references,
and `--full-reference` tests the full source image instead of a crop. Cropping
is reference preparation, not masking or inpainting the generated image.

```bash
python scripts/generate_occlusion_probe.py --profile framing
python scripts/generate_occlusion_probe.py --profile framing --run
```

The default is a dry run without output writes or model downloads. Omitting
`--profile framing` selects the same plan. `--run` requires an Apple Silicon Mac.
Framing results go into new `outputs/generator/flux2-occlusion-probe-v5-<timestamp>`
directories. Mixed, varied and control runs retain their v4, v3 and v2
directory names. Replace `framing` with the desired preserved profile in the
commands to run a comparison.

Review at least two usable partial and two usable heavy images after assigning
their actual categories. Check different visible body parts and poses too;
six heads above a barrier do not pass the variety check. Review actual edge
and corner positions, extreme target sizes, clutter, distractors, backgrounds
and duck counts too. Record these alongside visible parts, poses and any
unexpected truncation. Visible parts must reach the requested borders, not
only an imagined hidden outline. Clipping cannot count as occlusion. Confirm
negatives when reviewing other profiles and do not label distractors as ducks.
Reject unresolved small or heavily hidden fragments and impossible supports,
recording failed extreme-wide cases rather than omitting them from review.
Distance and framing tags describe intended complete-target scale, not measured
visible-box size. Do not infer hidden-body dimensions from visible boxes.
Record missing edge, scale or scene coverage and revise failed cases before
scaling, including when every wide occluded target fails. Repeat usable
patterns with a second reference before a
fresh full pilot. Seeds are fixed within each profile;
further seeds need a separate recorded trial. The gate is guidance, not enforced
by the batch script. Software checks do not establish image quality, and no
independent visual review of the framing, varied or mixed outputs is claimed
here. The probe does not approve images or change the 55- and
100-image targets. See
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
yield after the occlusion and variety checks. Do not mix the old pilot and a
new main stage as one consistent plan. The probe's crop and framing, varied or mixed
prompts are diagnostic; bulk generation still uses full references and separate
v2 prompts. Integrate and record any chosen changes before reviewing a fresh
full pilot of that configuration.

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

