# Occluded-duck fine-tuning experiment

Test whether reviewed synthetic training images improve detection of occluded
physical rubber ducks in new real photographs. Improvement is a hypothesis. A
valid result may show benefit, no clear effect, or harm.

This protocol extends [the experiment procedure](experiments.md),
[data rules](data-guide.md) and [evaluation rules](evaluation.md). It describes
the experiment to prepare; creating this document does not run training,
generate FLUX images or implement an object-condition evaluator.

SF and S0 are planned comparisons, not available training commands. The current
baseline trainer accepts real datasets and starts from pretrained `.pt` weights;
it does not support synthetic-only training or the random initialisation
required for S0. Separate training support and validated configurations are
needed before launching either run.

## Question and comparison

**Question:** does fine-tuning the saved real-image baseline using only selected
FLUX.2 images improve recall of occluded ducks in independent real scenes, and
how does that result compare with training the same detector architecture from
random initial weights using the same synthetic collection?

Use these three runs:

| Run | Starting weights | Training data | What it establishes |
| --- | --- | --- | --- |
| B0: saved baseline | `checkpoints/baseline-20261006.pt` | No additional training | Performance before this collection |
| SF: synthetic-only fine-tuning | Exact B0 checkpoint bytes | Approved synthetic images only | Change after adapting the existing baseline to synthetic occlusion cases |
| S0: synthetic-only training from scratch | Random weights in the same YOLO11n architecture | Exactly SF's approved synthetic images | Effect of starting without B0's learned weights under the matched update budget |

B0's SHA-256 is
`bf7ded987be2ebb2c67d2276d4c103ce059d9d1944d4d63452e05bae998cbe3d`.
The source run and training history are in [the checkpoint record](../checkpoints/README.md).
Keep B0 unchanged. SF starts from B0's weights, with a newly initialised
optimiser. S0 starts from a random initialisation of the same architecture,
with no baseline or generic pretrained weights loaded. A COCO-pretrained
`yolo11n.pt` model is not random initialisation. Save and check the initial
weight hashes and initialisation settings before training.

Neither SF nor S0 may use original or newly collected real images in training
batches. Disable any path that adds real images through replay, augmentation
sources or dataset concatenation. All three models use the same fixed real
validation and test collections for evaluation.

B0 versus SF measures the change after additional synthetic training. It does
not separate the effect of synthetic examples from extra optimiser updates.
SF versus S0 compares initialisation and prior training history, rather than
isolating whether synthetic images outperform real images. A real-only
continuation with a matched update budget may be a later control, but it is
outside this primary three-model design.

## 1. Reserve evaluation scenes before generation

Collect new real photographs across separate sessions, backgrounds, distances,
lighting, occluders and camera positions. Include ordinary photographs as well
as the difficult cases. Record the approved target definition, collection
provenance and capture group before annotation.

Treat a burst, repeated physical setup, and its clear/occluded pairs as one group.
Allocate the new real groups to validation and held-out test only. They provide
no new training images or generator references. Check exact duplicates and
visually similar images across the new and original collections. A new test
group must be separate from the original real training groups and every
generator reference group. Keep edited versions with their source group.

The original pilot has 45 training and 10 validation photographs. Its validation
set has already influenced checkpoint selection, so it cannot become a fresh
test set. Keep its training/validation membership unchanged. Use it as recorded
development evidence and reserve new real groups for the final test.

| Collection | Permitted use |
| --- | --- |
| Original real training photographs | Historical B0 training and eligible generator references only; excluded from SF and S0 training batches |
| New fixed real validation | Settings, shared confidence-threshold and checkpoint selection only; excluded from training and generator references |
| Sealed real test | One final comparison after every model and evaluation setting is frozen |
| Approved synthetic collection | The sole training-image source for both SF and S0 |

No validation or test photograph may be a generator reference. Neither its
edits nor its near-duplicates may enter training. Test photographs, annotations,
failure examples and metrics must not guide prompts, selection, sampling ratios
or retraining. Record settings and checkpoint decisions made using validation;
these photographs remain evaluation inputs, never generation references or
training data. Use original training examples for annotation calibration and
generator trials. Do not change generation prompts in response to the new real
validation photographs or results under this primary protocol.

Set counts by available independent groups, rather than promising a result from
a fixed percentage split. Record image, duck and group counts for each condition.
A large number of adjacent frames from one scene does not supply a large number
of independent test cases. If heavy occlusion is rare in the reserved real
groups, collect more groups before claiming to measure that condition.

## 2. Define the target conditions before scoring

Apply the same class and visible-extent box rules to real and generated images.
Each identifiable physical rubber duck receives one box enclosing its visible
parts. Do not draw an imagined full outline behind an occluder. Fully hidden
ducks cannot be positive labels just because the capture notes or prompt say
they are there. Exclude an image when target identity cannot be resolved, or
define an explicit ignore policy before evaluation. Do not silently turn an
ambiguous target into a confirmed negative.

Calibrate two annotators using agreed training examples:

| Object condition | Fixed working definition |
| --- | --- |
| Unobscured | No part of the duck is hidden by another object |
| Partial occlusion | Another object hides some of the duck, with at least half its apparent full area estimated visible |
| Heavy occlusion | Another object hides more than half its apparent full area, but the visible parts still identify a duck |
| Uncertain | Identity or the occlusion category cannot be resolved after review |

The half-area boundary is an annotation estimate, not a measurement recovered
from a visible box. Agree example photographs and adjudicate borderline cases
before freezing the labels. Record truncation at an image edge separately from
occlusion. Add small-target, viewpoint and clutter tags separately, since these
can occur with any visibility condition.

For multiple ducks, record visibility **per object**. An image containing one
clear duck and one heavily occluded duck must not count both as heavily occluded.
The annotation workspace's image condition supports scene-level summaries. If
per-box conditions are unavailable in the workspace, keep a reviewed sidecar
table with image SHA-256, final box index, box coordinates and object condition.
Freeze it with the final labels; update its indices after adding or deleting
boxes. Without this table, describe results as performance on occluded scenes,
rather than performance on occluded objects.

Record no-duck photographs explicitly, with zero boxes after human inspection.
Record actual duck count, including every identifiable duck in multi-duck
photographs. Neither a prompt's requested count nor a detector's count is a label.

## 3. Generate and select synthetic candidates

Start with 30 pilot candidates, six per condition, then generate 270 more for a
total first budget of 300. Aim to retain about 200 human-approved images:
50 partial occlusion, 50 heavy occlusion, 40 multi-duck, 30 negative and 30
ordinary. This is a practical feasibility budget, not an established optimum.
Review first and top up deficient conditions without weakening the rules.
The [Mac batch instructions](flux2-klein-mac.md#generate-the-occlusion-experiment-collection)
use ten original training reference images and preserve case IDs, seeds and
source checksums. Use the same approved images for SF and S0. A larger sample
or a longer training budget may be needed to assess S0 beyond this first trial.

Use the existing local FLUX.2 Klein 4B workflow on the Mac. It was restored from
`feat/flux2-klein-feasibility`, implementation commit
`1a9c150fe4b64f714bc01118313adeaf2317d488`. The historical image evidence is
recorded at `9f821e0450c25ca868db914c035370ef9cfdf3c7`; the feasibility prompt
file includes later refinements from `bb5bead`.
The [Mac guide](flux2-klein-mac.md) preserves the setup and reference-editing
procedure. The runner uses MFLUX 0.21.0 with MLX/Metal and the community 4-bit
conversion `mlx-community/flux2-klein-4b-4bit` at revision
`860e87183ceb29e39627c0612ebd66d8ea66e68c`. It runs outside the annotation page;
the page handles review and annotation after generated files are imported.

On a Mac that needs the dedicated generator environment, set it up once:

```bash
bash scripts/setup_flux2_mac.sh
source .venv-flux/bin/activate
```

Use a confirmed training-only reference and a stable source ID. Check the
original partial-occlusion case without generating or downloading weights:

```bash
python -m hide_duck.generation.flux2_mac \
  --reference /path/to/training-duck.jpg \
  --source-id real-train-duck-001 \
  --case partial-occlusion
```

Add `--run` to that command when ready to generate on the Mac. Without `--run`,
the runner prints the plan and does not create output files. Generation writes
a fresh run directory under `outputs/generator/flux2-klein-4b/`, with PNGs,
metadata sidecars and an incremental manifest. Finished images remain
`generated_unreviewed` until separately selected and annotated.

The five preserved feasibility prompts are historical trial inputs, not the
complete new collection plan. Keep them unchanged. Use `--prompt` and `--seed`
for an individual new condition, or `--prompts` with a separate JSON list of
unique `id`, `seed` and `prompt` records for the new generation matrix. The
runner supports arbitrary case counts through that file. Its original prompts
request one duck, so new prompts are needed for multiple ducks, heavy occlusion
and no-duck scenes. It performs reference-image editing, rather than a separate
text-to-image mode. An instruction for a no-duck image must explicitly remove
the reference duck, and the output still needs manual confirmation that no
target remains. There is no separate `--negative-prompt` option.

"FLUX.2" names a family, not one reproducible checkpoint. Record the model
repository and revision or fixed API endpoint, applicable terms and date, seed,
full prompt, reference image checksums and group IDs, dimensions, inference
settings, code version and generation cost. Prefer fixed endpoints to preview
endpoints where available; preview weights may change. The
[official model overview](https://docs.bfl.ai/flux_2/flux2_overview) documents
these differences.

The reused local runner uses the Apache 2.0
[FLUX.2 Klein 4B model](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B),
with the pinned community conversion identified above. Preserve the applicable
model and conversion licence records. This differs from obtaining images from
a hosted service. If the model or access route changes, check permission to
train a detector on its outputs. The
[BFL service terms](https://bfl.ai/legal/terms-of-service), revised
1 August 2026, prohibit training other AI models on service outputs in section
1.3(n), unless separate applicable terms grant that use. The
[official licensing guidance](https://help.bfl.ai/articles/9272590838-self-serve-dev-license-overview-pricing)
lists a separate Synthetic Data licence. This service restriction should not be
assumed to be the licence for every locally run model: the
[official FLUX.2 repository](https://github.com/black-forest-labs/flux2) lists
local [klein] 4B weights under Apache 2.0 and other variants under the FLUX
non-commercial licence. Save the terms that apply to the actual model and
provider instead of assuming ordinary image-use permission covers training.

Prepare a generation matrix covering partial and heavy occlusion, negatives,
multiple ducks, viewpoint, target size, occluder type and background. Reserve
some ordinary examples. Vary one factor at a time in an initial trial so that a
failed condition can be identified, then add combinations such as two ducks with
different occlusion levels. Balance independent scenes and ducks, not only total
image counts.

Keep every candidate and its decision in a register. Before seeing SF or S0 results,
write acceptance rules and a fixed selection budget. Review target identity,
actual object count, visible boundaries, plausible occlusion, defects and scene
diversity. Negatives must contain no approved target. Reject fused ducks,
unresolvable fragments, implausible occluders and near-duplicates. Retain the
reason for rejection and the actual condition, which may differ from the prompt.

The baseline may order a review queue, but low confidence is not proof of a good
training example. Do not select only images on which it already detects a duck,
or only attractive examples. Review a random sample of unselected candidates
and low- or zero-detection candidates to expose this selection bias. Do not
discard valid heavy-occlusion examples merely because the proposal model misses
them. Keep synthetic-only sources and reference-derived variants in identifiable
groups; related variants never enter an evaluation split.

## 4. Use model-assisted annotation as a draft

Start the local detector from the repository root:

```bash
python app/serve.py --checkpoint checkpoints/baseline-20261006.pt --device auto
```

In the annotation workspace, obtain proposals from this recorded checkpoint,
then accept, correct or delete individual proposals and draw every missed duck.
Inspect the entire image after correcting boxes. Choose a proposal threshold on
training examples and record it; a lower threshold can expose more candidates
but also more false detections. The evaluation threshold is a separate setting.

Zero proposals means that the model returned no box above the proposal
threshold. It does not confirm a negative. Explicitly confirm no-duck images
after checking for small and occluded ducks. Model proposals must not silently
replace existing human labels or complete review.

Save proposal provenance where supported, including the checkpoint hash,
threshold and original predictions. Keep accepted labels separate from raw
predictions. Export the project backup and YOLO labels, and have a second person
review every selected image for missed objects, count, target validity and box
extent. Include a manual pass with predictions hidden, especially for heavily
occluded targets. Predictions can anchor both annotators to the same mistake.

Use these proposals for synthetic candidate annotation and training-side
calibration. Annotate the sealed real test independently without baseline
proposals, and keep its labels and model predictions out of development review
until final evaluation. Otherwise baseline misses can become shared label
errors in the comparison meant to measure them.

Maintain separate real evaluation and synthetic training exports and registers.
The SF and S0 training manifests must reference approved synthetic images only.
Check every source, checksum, group and split before training. The existing
importer's `--source-kind` declares one source type for an import; do not import
a mixed collection as all real or all synthetic. An export marked labelled is
still awaiting independent review under
[the data guide](data-guide.md#independent-review-procedure).

## 5. Freeze training and evaluation settings

Before launching SF or S0, record:

- Exact synthetic training and real validation/test versions, counts and
  manifest checksums. Both trained models use identical synthetic examples.
- SF's B0 checkpoint hash and S0's random initialisation configuration and
  initial weight hash, plus seeds, library versions and device.
- Same optimiser, learning rate, schedule, effective batch size, input size,
  ordinary augmentation, optimiser updates and validation intervals.
- Synthetic sample counts and exposures, including repetitions, with zero real
  training images. Check that SF and S0 use the same sampler policy.
- Same validation checkpoint-selection rule and the same maximum update budget.
  Use a fixed schedule instead of giving a disappointing run extra steps.
- Shared evaluation confidence threshold selected on validation, matching IoU,
  non-maximum suppression settings, maximum detections and decoding/orientation.
- Planned random seeds and the success criteria below.

Use a predeclared, matched optimiser-update budget for SF and S0. B0 receives
no additional updates. Training from scratch may need more updates or a
different schedule to converge than fine-tuning. Under the matched budget,
a worse S0 result does not establish the best performance attainable from
synthetic-only training. If useful, predeclare a separate S0 convergence run
with its own maximum updates and validation-selected settings. Report it as
an additional run with its larger budget, rather than replacing the matched
S0 result or hiding extra updates. Freeze both designs before final test access.

Use seed 42 for an initial feasibility comparison. For the main claim, plan
three matched seeds, such as 42, 43 and 44, before looking at the results, if the
training budget allows. Report a one-seed result as preliminary. An optional
matched real-only continuation from B0 can later test whether synthetic
adaptation is better than continuing on the original real training split.
New real evaluation photographs remain excluded from that training control.
A further real-only run with targeted occlusion augmentation tests a simpler
alternative. These follow-ups are separate from the primary B0, SF and S0
comparison; none is required to report its measured results.

## 6. Predeclare measurements and the decision

Retain AP50-95 as the primary aggregate detection metric. For this experiment,
use recall of partial and heavily occluded real ducks as the predeclared target
metric, at the shared validation-selected confidence threshold and IoU 0.50.
Report partial and heavy categories separately as well as their combined result.

| Measurement | Purpose |
| --- | --- |
| Occluded-object recall and counts | Detect the intended improvement, including missed ducks in multi-duck images |
| AP50-95 and AP50 over the full real set | Preserve overall detection and box-quality evidence |
| Ordinary-object recall and ordinary-scene AP50-95 | Detect harm to common scenes |
| Negative-image false-positive rate | Fraction of confirmed no-duck images with at least one duck detection |
| False-positive boxes per negative image | Reveal repeated false detections hidden by the image-level rate |
| Multi-duck recall and exact-count accuracy | Reveal missed second ducks and duplicate detections |
| Counts by object condition, image and capture group | Show where estimates lack sufficient evidence |

For condition recall, match predictions to **all** ground-truth ducks in the
image with the same one-to-one matching policy, then group matched and missed
ground truths by their object condition. Do not remove clear ducks before
matching or treat their correct detections as false positives. Any condition AP
requires an evaluator with an explicit rule to ignore out-of-condition targets;
otherwise report full-set AP and condition recall instead.

Before final evaluation, fill these fields in the dated experiment record:

| Decision field | Value to fix before final evaluation |
| --- | --- |
| Minimum worthwhile SF minus B0 occluded-recall gain | `PENDING` percentage points |
| Maximum acceptable SF versus B0 ordinary-scene AP50-95 drop | `PENDING` percentage points |
| Maximum acceptable SF versus B0 increase in negative-image false-positive rate | `PENDING` percentage points |
| SF versus S0 initialisation comparison | Report signed differences under the matched update budget; no winner is assumed |
| Minimum independent group and occluded-object counts | `PENDING` |
| Shared threshold and matching settings | `PENDING`, chosen on validation |
| Fixed seeds and checkpoint-selection rule | `PENDING` |

Set values from the intended detector use and feasible collection, rather than
after inspecting test scores. Report metric differences in percentage points,
not relative percentages. Compare B0, SF and S0 on the same real groups. If there
are enough groups, calculate paired uncertainty intervals by resampling entire
capture groups; resample the same groups for every model. Report seed-to-seed
variation separately. Few independent groups or an interval spanning meaningful
harm and benefit makes the result inconclusive.

Freeze the final checkpoint for every planned run, labels, thresholds and code,
then evaluate B0, SF and S0 once on the sealed real test. Save raw predictions,
condition tables, uncertainty and failure cases before drawing a conclusion.
Do not change the model and reuse that test to obtain a more favourable result.

Claim that synthetic-only fine-tuning improved this baseline only if SF improves
on B0 by the planned amount and passes the ordinary-scene and false-positive
limits. A stronger result repeats across seeds and independent scenes. Describe
SF versus S0 as the effect of initialisation and prior training history under
the stated budget. Do not claim this design proves synthetic data is superior
to real data or isolates the effect of synthetic content from extra training.
If only synthetic evaluation improves, real-world benefit has not been shown.
Report null results and harms with the same detail as gains.

## Why the outcome remains uncertain

Generated images can differ from real photographs in edges, textures, geometry,
lighting and how objects hide one another. Human selection can remove the
hardest valid examples, and model proposals can repeat baseline misses as label
errors. More hard cases can also alter the detector's false-positive behaviour.
Fine-tuning on synthetic images alone can reduce performance on real conditions
learned by B0, so ordinary scenes and negative photographs remain required.
These are reasons to keep real evaluation, independent review and matched
training budgets central to this experiment.

"Synthetic-only" describes the images entering SF and S0 training batches.
The generator itself was pretrained, original real training photographs can
condition generation, and the real-trained B0 assists draft annotation. Those
sources convey real-image information indirectly. S0 is randomly initialised
as a detector; the entire data-production process is not free of real data.

Synthetic images have helped object detection in other settings, including
[domain-randomised car detection](https://arxiv.org/abs/1804.06516) and
[egocentric hand-object interaction detection](https://www.ecva.net/papers/eccv_2024/papers_ECCV/papers/08953.pdf).
Those results support testing this hypothesis. They do not establish that FLUX.2
images will improve this duck detector or that more synthetic images will always
help.
