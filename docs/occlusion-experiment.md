# Occluded-duck fine-tuning experiment

Test whether reviewed synthetic training images improve detection of occluded
physical rubber ducks in new real photographs. Improvement is a hypothesis. A
valid result may show benefit, no clear effect, or harm.

This protocol extends [the experiment procedure](experiments.md),
[data rules](data-guide.md) and [evaluation rules](evaluation.md). It describes
the experiment to prepare; creating this document does not run training,
generate FLUX images or implement an object-condition evaluator.

The [synthetic fine-tuning guide](synthetic-finetuning.md) provides single-split
dataset preparation, independent-review audits, a plan command and separate
SF55/SF100 training commands. Both use the shared fine-tuning configuration.
The real-only baseline command remains the route for reproducing B0. No
fine-tuning result or improvement is claimed until these runs are completed
and evaluated on real photographs.

## Question and comparison

**Question:** does fine-tuning the saved real-image baseline on 55 approved
synthetic images improve recall of occluded ducks in independent real scenes,
and does expanding that fixed collection to 100 images change the result under
the same total optimiser-update budget?

Use these three runs:

| Run | Starting weights | Training data | What it establishes |
| --- | --- | --- | --- |
| B0: saved baseline | `checkpoints/baseline-20261006.pt` | No additional training | Performance before this collection |
| SF55: 55-image synthetic-only fine-tuning | Exact B0 checkpoint bytes | 55 approved synthetic images only | Change after synthetic adaptation using the first fixed collection |
| SF100: 100-image synthetic-only fine-tuning | Exact B0 checkpoint bytes | The same 55 images plus 45 further approved synthetic images | Effect of increasing collection size under the matched update budget |

B0's SHA-256 is
`bf7ded987be2ebb2c67d2276d4c103ce059d9d1944d4d63452e05bae998cbe3d`.
The source run and training history are in [the checkpoint record](../checkpoints/README.md).
Keep B0 unchanged. SF55 and SF100 each start independently from the exact B0
weights, each with a newly initialised optimiser. SF100 must not continue from
the SF55 result. The 55-image collection is a strict subset of the 100-image
collection. Save and check the starting weight hashes before each run.

Neither SF55 nor SF100 may use original or newly collected real images in
training batches. Disable any path that adds real images through replay, augmentation
sources or dataset concatenation. All three models use the same fixed real
validation and test collections for evaluation.

B0 versus either fine-tuned model measures the change after additional
synthetic training. It does not separate the effect of synthetic examples from
extra optimiser updates.
SF100 versus SF55 compares a larger nested synthetic collection under a fixed
update budget. It measures this particular 45-image addition, not an optimal
dataset size or a guarantee that more generated images help. A real-only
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
| Original real training photographs | Historical B0 training and eligible generator references only; excluded from SF55 and SF100 training batches |
| New fixed real validation | Settings, shared confidence-threshold and checkpoint selection only; excluded from training and generator references |
| Sealed real test | One final comparison after every model and evaluation setting is frozen |
| Approved synthetic collections | The sole training-image sources for SF55 and SF100, with the 55-image set preserved inside the 100-image set |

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

**Stop before the main stage.** The original 30-image pilot generated files,
but did not reliably produce the requested occlusion. Its records and PNG
hashes have been verified; image validity and annotation review remain pending.
See [the visual review](../experiments/flux2-occlusion-pilot-20261022-review/results.md).
No approved synthetic collection exists from that pilot, and no detector
performance or numeric occlusion fraction has been measured from it.

Review feedback on the mixed probe reports useful images but insufficient
edge placement and extreme changes in target size. Those outputs have not
been independently inspected here. Run the
[framing probe](flux2-klein-mac.md#controlled-occlusion-probe) next. The default
`--profile framing` has 12 cases: three ordinary, three partial, three heavy
and three multiple-duck requests. Each condition covers extreme close,
medium and extreme wide views. The complete primary duck is requested at
70 to 85%, 20 to 30% or 4 to 6% of image width, respectively. A visible part
must lie within 1 to 2% of the named frame border, with all four edges and
corners represented across the plan. Corner cases use both named borders.
Every complete duck must fit inside the frame: intended truncation is none.
Clipping by the image border is separate from occlusion by another object.

Each multiple-duck case requests exactly two ducks. The extreme close-up
puts one large duck in the foreground and a smaller duck, 8 to 12% of image
width, in the background at a different depth. Medium and extreme wide pairs
use separate edges, with each duck at the requested size. Backgrounds,
clutter, non-duck distractors, visible parts and rotated, balanced or wedged
poses also vary. Prompts are recorded in
`experiments/flux2-occlusion-probe-v5/prompts.json`, seeds 690001 to 690012.
Their `placement`, `framing` and `truncation` fields, together with the
existing scene and occlusion fields, record intentions, not measured contents
or labels. The new profile needs visual review; software checks cannot
establish whether these requests produced suitable images.

`--profile mixed` preserves the twelve v4 cases, including a no-duck scene.
`--profile varied` preserves the six v3 pose cases, and `--profile control`
preserves the six v2 fixed-card cases. Their seeds remain unchanged. The framing
probe has no negative case; the approved collections still require negatives.

The default padded reference crop reduces background context while retaining
original source hashes, group and crop metadata. It is not a mask or inpainting
operation. Compare the full-reference option when testing the conditioning
choice; bulk generation still uses full references and separate `occlusion-v2`
prompts. A successful cropped probe does not validate that bulk
path. Integrate and record chosen prompt or conditioning changes before a new
full pilot.

Require at least two usable partial and two usable heavy images after reviewing
their actual categories. Check visible body parts and pose variety separately:
six heads above a barrier do not pass. Also check actual edge and corner
placements, extreme target sizes, clutter, distractors and background variety.
Inspect visible duck parts near the named borders; an imagined hidden outline
does not meet the placement request. Record each image's visible parts,
placement, framing, truncation, distance, clutter, distractors, background,
pose, support, duck count and rejection reason. Rotation or balance alone is
not occlusion. Unexpected clipping cannot satisfy an occlusion request.
A small tail or body fragment must still identify a duck clearly. Reject
unresolved fragments and record the case as a failure; do not silently drop
failed extreme-wide examples from the coverage review. Confirm negatives in
the mixed profile and collection candidates, and do not label distractors as
ducks. Distance and framing tags describe intended complete-target scale,
not measured visible-box size. Record missing edge, scale or scene coverage
and revise failed cases before scaling. If all wide occluded targets fail,
keeping only close targets does not pass this check. Do not infer hidden-body
dimensions from visible boxes.
Repeat usable patterns with a second reference before another full pilot. The
wrapper fixes seeds within each profile; further seeds need a separate
recorded trial.
This is a practical manual gate, not a code-enforced permission or a
dependable yield estimate. No independent visual result from the framing,
varied or mixed profile is established here. If the gate fails, change the method before
scaling generation. A successful 12-image probe does not automatically approve
those images or change the 55- and 100-image collection targets.

The approved collection targets remain:

| Main intended condition | First 55 approved | Nested 100 approved |
| --- | ---: | ---: |
| Partial occlusion | 16 | 30 |
| Heavy occlusion | 16 | 30 |
| Multiple ducks | 11 | 20 |
| No duck | 6 | 10 |
| Ordinary | 6 | 10 |
| Total | 55 | 100 |

The original 83- and 150-candidate plans used a 1.5-times allowance, implicitly
expecting roughly two-thirds usable yield. The present occlusion failures do
not support that allowance. After the controlled gate, measure human-reviewed
usable yield by actual condition and revise budgets transparently, including
failed probes and replacement generations in the cost. A zero-yield condition
requires redesign before generating a large pool. Do not weaken review rules
to reach a count.

The bulk script now records revision `occlusion-v2`, `v2-` case IDs and seeds
starting at 650001. Occlusion prompts constrain the camera to a low horizontal
view and specify an occluder between camera and duck with a visible boundary.
Their effectiveness remains unverified. After resolving crop versus full
reference and passing the probe gate, generate a fresh full pilot for that
revision. Do not combine the old 30-image pilot with a revised 53-image main
stage as one consistent 83-image plan. Keep the original files and manifests
unchanged, with any later individual acceptance or reclassification recorded
explicitly. Assign one main category per approved image for the quotas while
retaining all actual object-level and scene tags.

Before detector scoring, fix candidate IDs, category quotas, acceptance rules
and a deterministic selection order within each category. Review target
identity, annotation feasibility, defects and diversity with model confidence
hidden. Select the first acceptable candidates in that order, rather than
choosing images based on a detector's success or failure. Freeze and checksum
the 55-image manifest before looking at fine-tuned results. For the 100-image
set, retain all 55 and add exactly 45 newly approved images: 14 partial,
14 heavy, nine multi-duck, four negative and four ordinary. Do not replace
members of the first set to obtain a better result. If a frozen label or image
is later found invalid, document the correction, re-freeze both collection
versions and treat any earlier training results as superseded.

The [Mac batch instructions](flux2-klein-mac.md#generate-the-occlusion-experiment-collection)
use ten original training reference images and preserve case IDs, seeds and
source checksums. Reference count is not independent scene count. Match scene
and reference diversity across both collections as far as possible without
changing the frozen subset.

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
multiple ducks, viewpoint, target size, edge placement, occluder type, clutter,
distractors and background. Reserve some ordinary examples. Keep ordinary,
partial and heavy targets at several sizes, and include sparse and cluttered
scenes across occlusion levels. Record any border truncation separately.
Retain the fixed-card control when isolating a failed
condition; the mixed and framing probes test combinations rather than isolating each
factor's effect. Balance independent scenes and ducks, not only total image
counts.

Keep every candidate and its decision in a register. Before seeing SF55 or SF100 results,
write acceptance rules and a fixed selection budget. Review target identity,
actual object count, visible boundaries, plausible occlusion, defects and scene
diversity. Negatives must contain no approved target. Reject fused ducks,
unresolvable fragments, implausible occluders and near-duplicates. Retain the
reason for rejection and the actual condition, which may differ from the prompt.

For this comparison, baseline predictions assist annotation after selection;
they do not determine which candidates enter either collection. Do not discard
valid heavy-occlusion examples because the proposal model misses them. Audit
a fixed sample of rejected candidates for inconsistent review decisions, with
model scores hidden. Keep synthetic-only sources and reference-derived variants
in identifiable groups; related variants never enter a real evaluation split.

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
The SF55 and SF100 training manifests must reference approved synthetic images only.
Check every source, checksum, group and split before training. The existing
importer's `--source-kind` declares one source type for an import; do not import
a mixed collection as all real or all synthetic. An export marked labelled is
still awaiting independent review under
[the data guide](data-guide.md#independent-review-procedure).

## 5. Freeze training and evaluation settings

Before launching SF55 or SF100, record:

- Exact synthetic training and real validation/test versions, counts and
  manifest checksums. Confirm 55 unique images, 100 unique images and exact
  inclusion of the entire 55-image set in the 100-image set.
- The identical B0 checkpoint hash for both runs and fresh optimiser state,
  plus seeds, library versions and device.
- Same optimiser, learning rate, schedule, effective batch size, input size,
  ordinary augmentation, optimiser updates and validation intervals.
- Synthetic sample counts and exposures, including repetitions, with zero real
  training images. Check that SF55 and SF100 use the same sampler policy.
- Same validation checkpoint-selection rule and the same maximum update budget.
  Use a fixed schedule instead of giving a disappointing run extra steps.
- Shared evaluation confidence threshold selected on validation, matching IoU,
  non-maximum suppression settings, maximum detections and decoding/orientation.
- Planned random seeds and the success criteria below.

Run the guide's `plan` command for each collection before `train`. The trainer
audits the required baseline hash, independent reviews, source types, split
isolation and frozen subset relationship before loading the detector.

Use a predeclared, matched total optimiser-update budget for SF55 and SF100.
B0 receives no additional updates. Equal full-dataset epochs over different
collection sizes would give SF100 more updates, so those epochs are not the
primary matching rule.
Record actual epochs, processed samples and repeated exposure per image.
At equal total updates and effective batch size, an image in the smaller set
will on average be seen more often. With uniform sampling, the expected
per-image exposure is proportional to `updates * effective_batch_size / count`.
This is part of the fixed-budget dataset-size comparison and must be reported.

The runnable trainer uses 20 sampling epochs, each containing ten full batches
of eight images drawn with replacement. These are 200 actual optimiser updates
and 1,600 sampled images for either collection. A sampling epoch is not a
full-dataset pass. Expected draws per image are approximately 29.09 for SF55
and 16 for SF100; retain the actual counts in `sampling-exposure.json`. See
[the shared settings and output records](synthetic-finetuning.md#fixed-training-budget).

Predeclare the primary checkpoint as validation-selected `best.pt`, using
real-validation AP50-95 under the pinned backend. Both training runs complete
all 200 updates, while the selected best checkpoints may come from different
earlier epochs. Report each selected checkpoint's sampling epoch and update
count. This is a comparison under the same maximum training budget, not a
claim that both selected checkpoints contain all 200 updates. Retain the final
`last.pt` checkpoints for a separately declared fixed-final-state comparison;
do not choose between best and last after seeing test results.

An optional equal-epochs comparison may be predeclared separately. It gives the
100-image run more total training than the 55-image run, so report its actual
updates and cost and do not use it to replace the primary matched-update result.
Freeze these choices before final test access.

Use seed 42 for an initial feasibility comparison. For the main claim, plan
three matched seeds, such as 42, 43 and 44, before looking at the results, if the
training budget allows. Report a one-seed result as preliminary. An optional
matched real-only continuation from B0 can later test whether synthetic
adaptation is better than continuing on the original real training split.
New real evaluation photographs remain excluded from that training control.
A further real-only run with targeted occlusion augmentation tests a simpler
alternative. These follow-ups are separate from the primary B0, SF55 and SF100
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
| Minimum worthwhile SF55 minus B0 occluded-recall gain | `PENDING` percentage points |
| Minimum worthwhile SF100 minus B0 occluded-recall gain | `PENDING` percentage points |
| Minimum worthwhile SF100 minus SF55 occluded-recall gain | `PENDING` percentage points, fixed before the size comparison |
| Maximum acceptable ordinary-scene AP50-95 drop versus B0 | `PENDING` percentage points for both fine-tuned models |
| Maximum acceptable negative-image false-positive-rate increase versus B0 | `PENDING` percentage points for both fine-tuned models |
| Minimum independent group and occluded-object counts | `PENDING` |
| Shared threshold and matching settings | `PENDING`, chosen on validation |
| Fixed seeds and checkpoint-selection rule | `PENDING` |

Set values from the intended detector use and feasible collection, rather than
after inspecting test scores. Report metric differences in percentage points,
not relative percentages. Compare B0, SF55 and SF100 on the same real groups. If there
are enough groups, calculate paired uncertainty intervals by resampling entire
capture groups; resample the same groups for every model. Report seed-to-seed
variation separately. Few independent groups or an interval spanning meaningful
harm and benefit makes the result inconclusive.

Freeze the final checkpoint for every planned run, labels, thresholds and code,
then evaluate B0, SF55 and SF100 once on the sealed real test. Save raw predictions,
condition tables, uncertainty and failure cases before drawing a conclusion.
Do not change the model and reuse that test to obtain a more favourable result.

Claim that synthetic-only fine-tuning improved this baseline only if the
specified fine-tuned model improves on B0 by the planned amount and passes the
ordinary-scene and false-positive limits. Claim a benefit from expanding this
collection only if SF100 improves on SF55 by the planned amount under the
matched update budget and passes the same guardrails. A stronger result repeats
across seeds and independent scenes. Do not claim this design proves synthetic
data is superior to real data, establishes the best collection size or isolates
synthetic content from the extra training received by either model versus B0.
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

"Synthetic-only" describes the images entering SF55 and SF100 training batches.
The generator itself was pretrained, original real training photographs can
condition generation, and the real-trained B0 assists draft annotation. Those
sources convey real-image information indirectly. Both fine-tuned detectors
also inherit B0's real-image training history.

Synthetic images have helped object detection in other settings, including
[domain-randomised car detection](https://arxiv.org/abs/1804.06516) and
[egocentric hand-object interaction detection](https://www.ecva.net/papers/eccv_2024/papers_ECCV/papers/08953.pdf).
Those results support testing this hypothesis. They do not establish that FLUX.2
images will improve this duck detector or that more synthetic images will always
help.
