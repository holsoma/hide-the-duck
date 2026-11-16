# Scripts

For the current B0/B1 diagnostic workflow, use `run_diagnostic_mac.sh` and
`download_diagnostic.py`. See [the Mac guide](../docs/diagnostic-mac.md).
The older SF55/SF100 instructions below remain historical.

Keep thin command-line wrappers here. Reusable logic belongs in `src/hide_duck/`.
Scripts that require project environment settings must load `.env` explicitly
through `hide_duck.config.load_environment` or `load_config`.

`generate_occlusion_batch.py` defaults to a full plan of 150 candidates with
revision `occlusion-v6`. It uses ten validated original training references,
each cropped around its labelled duck with 15% padding. The source photographs,
hashes and capture groups are preserved with crop metadata. Generation uses
the existing pinned FLUX.2 Mac runner.

```bash
python scripts/generate_occlusion_batch.py --stage full
python scripts/generate_occlusion_batch.py --stage full --run
```

The pool requests 45 partial, 45 heavy, 30 multiple-duck, 15 no-duck and
15 ordinary candidates. It combines varied visible body parts, rotated,
balanced and wedged poses, backgrounds, clutter and non-duck distractors.
Positive cases include central placements, all four edges and corners, and
five requested complete-duck widths: extreme close 70 to 85%, close 40 to 55%,
medium 20 to 30%, wide 10 to 14% and extreme wide 4 to 6% of image width.
Clipping at the image border is separate from occlusion; the intended complete
duck stays inside the frame. These are prompt intentions, not verified labels.

Review the images and select 55, then freeze their images, labels and capture
groups. Add 45 from the same pool for the 100-image collection, retaining all
55 unchanged. Reject malformed, unidentifiable or unsuitable images and record
missing variation; 150 candidates do not guarantee 100 approvals. Select by
the predeclared order, validity and diversity rules with detector scores hidden.
Use the baseline for annotation proposals after selection.

Omitting `--stage full` selects the same full plan. The compatibility stages
`pilot`, `main` and `extension` are disjoint subsets of that same v6 plan,
retaining the same case IDs, seeds and references. Do not run these subsets
in addition to `full`, which would repeat candidates. Without `--run`, the
wrapper prints the plan without writing outputs or downloading weights.
Generation requires an Apple Silicon Mac; public weights need no `.env`
credentials. See [the Mac instructions](../docs/flux2-klein-mac.md#generate-the-occlusion-experiment-collection).

`generate_validation_batch.py` plans 75 separate candidates for a shared
50-image synthetic validation collection. Pass the completed training batch
directory so the planner excludes its ten source image IDs. It uses other
original training references, new scenes and seeds starting at 800001:

```bash
python scripts/generate_validation_batch.py --training-batch outputs/generator/flux2-occlusion-full-v6-20261025T111644263445Z
python scripts/generate_validation_batch.py --training-batch outputs/generator/flux2-occlusion-full-v6-20261025T111644263445Z --run
```

Use your actual training batch path if it differs. Review and freeze 50 images
before both fine-tuning runs. This script has its own arguments; `--stage full`
belongs to `generate_occlusion_batch.py`. See the
[validation selection rules](../docs/flux2-klein-mac.md#generate-separate-synthetic-validation-images).

The original 30-image occlusion pilot did not reliably produce the requested
occlusion. Its images remain unreviewed historical evidence. See
[the pilot review](../experiments/flux2-occlusion-pilot-20261022-review/results.md).

Review feedback on the mixed probe reports useful images but insufficient
edge placement and extreme changes in target size. Those outputs have not
been independently inspected here.

For optional diagnostics, `generate_occlusion_probe.py` defaults to
`--profile framing`: 12 prompts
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
Record missing edge, scale or scene coverage and revise failed cases,
including when every wide occluded target fails. A second training reference
can test whether a usable pattern depends on one source image.
Seeds are fixed within each profile;
further seeds need a separate recorded trial. These diagnostics are optional;
the full batch already incorporates the crop and expanded variations.
Software checks do not establish image quality, and no
independent visual review of the framing, varied or mixed outputs is claimed
here. The probe does not approve images or change the 55- and
100-image targets. See
[the probe instructions](../docs/flux2-klein-mac.md#controlled-occlusion-probe).

The planned comparison is B0 against SF55 and SF100. Both fine-tuning
runs start independently from `checkpoints/baseline-20261006.pt`, use synthetic
training images only and retain the fixed 55-image collection inside the
100-image collection. The runs share 50 approved synthetic validation images;
new real photographs supply the sealed final test only. Use
[the synthetic fine-tuning guide](../docs/synthetic-finetuning.md) for
the dedicated `hide_duck.detection.finetune plan` and `train` commands after
dataset preparation and independent review. The generation wrapper does not
train the detector, and available training commands do not establish a result.

