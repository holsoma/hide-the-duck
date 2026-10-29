# Occluded-duck fine-tuning experiment

> Historical plan or procedure. On 29 October 2026 the main project direction changed to [diagnostic-led retraining](diagnostic-workflow.md). Use the [collection and execution plan](collection-plan.md) for current work. The records and older commands below are retained; SF55/SF100 commands do not implement the new B1 comparison.

Test whether reviewed synthetic training images improve detection of occluded
physical rubber ducks in new real photographs. Improvement is a hypothesis. A
valid result may show benefit, no clear effect, or harm.

This protocol extends [the experiment procedure](experiments.md),
[data rules](data-guide.md) and [evaluation rules](evaluation.md). It describes
the experiment to prepare. The commands run training and a final real-test
comparison once reviewed inputs exist; their availability does not establish
completed training or improved detection.

The [synthetic fine-tuning guide](synthetic-finetuning.md) provides single-split
dataset preparation, independent-review audits, a plan command and separate
SF55/SF100 training commands. Both use the shared fine-tuning configuration.
Use the existing B0 checkpoint for this comparison; it needs no new training. No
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
sources or dataset concatenation. SF55 and SF100 use the same 50 approved
synthetic validation images. All three models are finally evaluated on the
same sealed real test collection.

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
Reserve the new real groups for the held-out test only. They provide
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
| Fixed 50-image synthetic validation | Shared checkpoint and setting selection for SF55 and SF100; excluded from training and generator references |
| Sealed real test | One final comparison after every model and evaluation setting is frozen |
| Approved synthetic collections | The sole training-image sources for SF55 and SF100, with the 55-image set preserved inside the 100-image set |

No validation or test image may be a generator reference. Neither its edits
nor its near-duplicates may enter training. Test photographs, annotations,
failure examples and metrics must not guide prompts, selection, sampling ratios
or retraining. Record settings and checkpoint decisions made using validation;
these validation images remain evaluation inputs, never generation references or
training data. Use original training examples for annotation calibration and
generator trials. Freeze the synthetic validation collection before either
fine-tuning run and do not replace difficult validation images after seeing
model scores. Its scores describe generated scenes; real transfer is measured
only on the sealed real test.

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

Generate one pool of **150 candidates** on the Mac, then select and freeze
55 approved images. Add 45 from the same pool to make 100, retaining the
first 55 images, labels and capture groups unchanged. Inspect the full plan
before generation:

```bash
python scripts/generate_occlusion_batch.py --stage full
python scripts/generate_occlusion_batch.py --stage full --run
```

The default is the same full plan without generation. Revision `occlusion-v6`
uses ten validated original training references, each cropped around its
labelled duck with 15% padding on each side. The original photographs are
unchanged. Source hashes, capture groups, labelled boxes, crop coordinates
and model-input checksums remain recorded. These are reference crops, not
masks or inpainting instructions for the generated image.

The plan combines partial and heavy occlusion with different visible body
parts, rotated, balanced and wedged poses, backgrounds, clutter and non-duck
distractors. It includes central placements, all four edges and all four
corners. Positive conditions cover five intended complete primary-duck
widths: extreme close 70 to 85%, close 40 to 55%, medium 20 to 30%, wide 10 to
14%, and extreme wide 4 to 6% of image width. The whole duck should remain
inside the frame, including anatomy hidden by an object. Image-border
clipping is separate from occlusion. No-duck cases have no target size.

Prompt metadata records intentions, not measured contents or labels. Review
actual visible parts, placement, framing, truncation, target size, clutter,
distractors, background, pose, support, duck count and rejection reason.
Check visible duck parts at the requested edges, rather than an imagined
hidden outline. Rotation, balance, small size or standing beside an object
is not occlusion. An opaque foreground object must hide part of the duck.
Reject impossible supports, fused objects and unresolved fragments, including
tiny heavily hidden ducks that cannot be identified reliably. Confirm every
negative and do not label distractors as ducks. Do not infer hidden-body
sizes or visibility percentages from the visible annotation box.

| Main condition | Candidates | First 55 approved | Nested 100 approved |
| --- | ---: | ---: | ---: |
| Partial occlusion | 45 | 16 | 30 |
| Heavy occlusion | 45 | 16 | 30 |
| Multiple ducks | 30 | 11 | 20 |
| No duck | 15 | 6 | 10 |
| Ordinary | 15 | 6 | 10 |
| Total | 150 | 55 | 100 |

The pool permits rejections but does not guarantee 100 suitable images.
Record actual acceptance counts by condition and variation, including failed
extreme-wide cases. If all distant occluded targets fail, selecting only
close targets does not satisfy the intended coverage. Record shortages and
revise failed cases in a separately recorded replacement generation. Do not
weaken review rules to fill quotas. Assign one main category per approved
image for the table, retaining overlapping object-level and scene tags.

The original 30-image pilot did not reliably produce the requested occlusion.
Its [visual review](../experiments/flux2-occlusion-pilot-20261022-review/results.md)
remains historical evidence; those images do not automatically join the new
pool. The preserved [probe profiles](flux2-klein-mac.md#controlled-occlusion-probe)
remain available as optional diagnostics: framing v5, mixed v4, varied v3 and
control v2 retain their prompts and seeds. The full batch now incorporates
cropped references and the expanded variations, so another probe is not a
prerequisite. Software checks and previous feedback do not establish the
quality or acceptance rate of the new outputs.

The compatibility stages `pilot`, `main` and `extension` are disjoint subsets
of the same v6 full plan, with matching case IDs, seeds and references. Do not
run these subsets as well as `full`, which would repeat candidates. Keep old
pilot and probe records separate from the new full batch.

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

### Separate synthetic validation

Generate 75 additional candidates and approve a fixed 50-image validation set:
15 partial, 15 heavy, ten multi-duck, five no-duck and five ordinary images.
Use [the validation batch command](flux2-klein-mac.md#generate-separate-synthetic-validation-images)
with the completed training batch path. It excludes that batch's source image
IDs and uses different generated scenes and seeds. Keep duplicate images and
related generated scene groups out of both training collections.

Select and independently review the 50 validation images before either model
is trained, without using detector scores to select easy cases. Export them
as synthetic `val` images. Both SF55 and SF100 use this exact collection for
checkpoint selection. Do not reuse rejected training candidates as validation
or change the validation images after comparing models.

The new references are different photographs from the original real training
pool; some still share original capture groups. They supply the same duck
identity and do not establish independent real-scene validation. Generated
validation scores can favour generator-specific features, which is why the
final claim depends on the separately collected real test.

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

Maintain separate real test, synthetic validation and synthetic training exports
and registers.
The SF55 and SF100 training manifests must reference approved synthetic images only.
Check every source, checksum, group and split before training. The existing
importer's `--source-kind` declares one source type for an import; do not import
a mixed collection as all real or all synthetic. An export marked labelled is
still awaiting independent review under
[the data guide](data-guide.md#independent-review-procedure).

## 5. Freeze training and evaluation settings

Before launching SF55 or SF100, record:

- Exact synthetic training, synthetic validation and real test versions, counts and
  manifest checksums. Confirm 55 unique images, 100 unique images and exact
  inclusion of the entire 55-image set in the 100-image set. Freeze the same
  50 synthetic validation images and labels for both runs.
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
synthetic-validation AP50-95 under the pinned backend. Both training runs complete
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
use recall on partial- and heavy-occlusion real scenes as the currently supported
target metric, at a shared predeclared confidence threshold and IoU 0.50. The
comparison command defaults to confidence 0.25; freeze it before test access.
Report partial and heavy scene categories separately. Per-object occlusion
recall requires the reviewed object-condition sidecar described above and
evaluator support; the current command uses image conditions.

| Measurement | Purpose |
| --- | --- |
| Recall and counts on occluded scenes | Detect the intended improvement using the currently available image-condition labels |
| AP50-95 and AP50 over the full real set | Preserve overall detection and box-quality evidence |
| Ordinary-scene recall | Detect harm to common scenes |
| Negative-image false-positive rate | Fraction of confirmed no-duck images with at least one duck detection |
| False-positive boxes per negative image | Reveal repeated false detections hidden by the image-level rate |
| Multi-duck recall and exact-count accuracy | Reveal missed second ducks and duplicate detections |
| Counts by image condition, object and capture group | Show where estimates lack sufficient evidence |

For the later per-object condition analysis, match predictions to **all** ground-truth ducks in the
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
| Maximum acceptable ordinary-scene recall drop versus B0 | `PENDING` percentage points for both fine-tuned models |
| Maximum acceptable negative-image false-positive-rate increase versus B0 | `PENDING` percentage points for both fine-tuned models |
| Minimum independent group and occluded-scene target counts | `PENDING` |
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

The [comparison and report commands](synthetic-finetuning.md) audit completed
SF55/SF100 run records, evaluate them with B0, and retain raw predictions and
JSON/CSV tables plus a local report. After successful evaluation, publish the
consolidated CoreWeave/W&B Report with model and dataset checksums, training
budgets, synthetic validation results and real-test results. Keep online
publication separate from evaluation so a connection failure does not require
another pass over the test set.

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
