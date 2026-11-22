# Diagnostic-led retraining

On 23 November 2026 B0 detected 41 of 75 labelled ducks and missed 34 at confidence
0.25 on diagnostic v2. The 80 images include ten duck-free controls across ten
recorded groups. Seven Library 1 photographs contain digitally recoloured ducks.
B0 detected 3 of these 7, compared with 6 before the edits. The other 73 images
produced identical predictions on both runs. Independent annotation review is pending.
Some groups share a setup and one label covers a reflection.
Use the [Mac diagnostic and B1 runner](diagnostic-mac.md) for the current
evaluation commands and CoreWeave reporting. B1 remains untrained.

Current project direction, agreed on 29 October 2026. This replaces the
55-versus-100 synthetic-image comparison as the main experiment. The earlier
[occlusion protocol](occlusion-experiment.md), generation trials, annotations
and saved B0 checkpoint remain historical evidence.

The final iteration will deliver a semi-automated retraining pipeline with human
review of generated images and labels. The [final research phase](research-phases.md#6-build-and-demonstrate-the-semi-automated-retraining-pipeline)
defines the end-to-end demonstration. New real photographs update a diagnostic collection. Measured
detector failures guide synthetic image selection and generation. Only reviewed
synthetic images enter a versioned training collection. A candidate model must
pass real validation and deployment checks before replacing the deployed model.

This is the intended system. B0, offline generation, browser annotation, dataset
audits, local inference and experiment logging exist. Automated failure analysis,
generation triggers, retraining orchestration and deployment promotion remain
planned. GitHub Pages presents the project and browser tools; it does not run
model training or an unattended generation service.

## First controlled experiment

| Model | Training | Status |
| --- | --- | --- |
| B0 | Existing YOLO11n baseline, trained on 45 real images | Completed; preserve its checkpoint |
| B1 | Same architecture, trained on 165 real images; select its checkpoint on 50 real validation images | Planned |
| B1 + general synthetic | Start independently from B1; fine-tune on 40 reviewed, varied synthetic images | Planned comparison |
| B1 + targeted synthetic | Start independently from B1; fine-tune on 40 reviewed synthetic images selected around B1 diagnostic failures | Planned candidate |

The 40-image budget is a practical starting allocation. Provisionally use 30
condition-targeted images and ten ordinary or negative images in the targeted
batch. Freeze the allocation before training, after checking actual coverage.
Choose the general batch using a recorded, broad recipe that does not depend on
which conditions B1 fails. Both batches can draw from the existing collection;
record any overlap, provenance and labels. Do not create artificial disjointness
by moving related real scenes between evaluation roles.

Match starting B1 weights, optimiser updates, batch size, learning-rate schedule,
resolution, ordinary augmentation and checkpoint-selection rule. Both
continuations use synthetic images only in this first controlled comparison;
neither continues from the other. Select checkpoints on the same real validation
version. A matched real-only continuation is an optional additional control.

B1 versus a continuation measures the combined effect of additional training
and synthetic data. General versus targeted training tests the value of the
selection strategy. Improvement is a hypothesis, not a promised result.

## Collection roles

| Role | Use | First-cycle target |
| --- | --- | --- |
| Training | Learn model weights; eligible generator references | 165 real images / 18 recorded groups |
| Diagnostic | Discover errors and justify synthetic conditions | 80 real images / 10 new groups |
| Validation | Select checkpoints and compare candidates | 50 real images / 6 recorded groups |
| Final test | Evaluate frozen models once after development | 100 real images / 20 new groups |

These are planning targets, not completed collections or a statistical power
calculation. Preserve the original 45 training and ten validation images in
their existing roles. Original import-group identifiers still need a physical
scene check. See the [collection plan](collection-plan.md) for the exact shots.

A capture group contains related photographs of one physical setup, including
clear/dim and clear/occluded pairs. Its whole group has one role. Conditions
such as low lighting, head occlusion and small size are tags, not detector
classes. The detector still predicts one class, duck.

## Order of work

1. Review and tag the existing 100 labelled synthetic images. Preserve their
   generation dates, source identities and labels. Complete independent review.
2. Collect, annotate and review the 80 diagnostic photographs. Evaluate B0 and
   retain successes, missing boxes, false detections and poor box placement.
3. Add 120 real training and 40 real validation photographs. Collect final-test
   groups alongside them, but keep test predictions sealed. Train B1 on 165 real
   training images and select its checkpoint using the 50 real validation images.
4. Evaluate B1 on the same diagnostic version. Write one or two
   [generation rationales](generation-rationale.md) supported by counts and
   examples across independent groups. B0 weaknesses may have disappeared.
5. Select existing synthetic images matching supported weaknesses. Generate
   missing cases only after recording the reason. Review actual content and
   annotations, freeze the two 40-image batches and run the matched continuations.
6. Compare candidates on the same diagnostic and real validation versions.
   Freeze checkpoints, thresholds, metrics and condition definitions. Evaluate
   B1 and both continuations on the same sealed final test. B0 can remain a
   separately labelled historical reference.

The existing SF55/SF100 training and comparison commands still enforce the old
nested datasets and 50-image synthetic validation. They are not commands for
this new design. Adapt and verify those runners for real validation, B1 and
the two 40-image collections before launching the new comparison. The
real-only baseline runner can prepare the B1 training stage using its reviewed
train/val dataset. No B1 or synthetic improvement has been measured yet.

## Honest reuse of earlier work

The first round is retrospective selection from an existing synthetic pool.
The synthetic images existed before the new diagnostic analysis. They can
suggest conditions to investigate, but the report must not imply that later
failures caused earlier generation. Keep successes in the diagnostic set and
do not recreate specific generated compositions to manufacture failures.

The local inventory contains 100 distinct images from the 150-candidate FLUX.2
v6 batch, with matching label files and 107 boxes. Fifteen files are labelled
as negatives. These file checks do not establish visual validity. The 55-image
export has pending independent reviews and records 12 partial-occlusion,
35 unobscured and eight negative images. The 45-image export lacks its annotation
metadata file; restore provenance and condition tags before training.

## Continuous operation after the controlled experiment

1. Sample incoming real images, including routine examples and human-reported
   misses. Low confidence is one review signal; confident errors and zero-box
   misses must also be captured. Review real labels before treating an error
   as confirmed.
2. Publish a new diagnostic version without silently replacing earlier records.
   Compare current and candidate models on that same version, retaining a fixed
   ordinary-scene subset for regression checks.
3. Produce an error report and proposed generation brief. Record observations,
   alternative explanations, sample counts and why each condition is selected.
4. Generate candidates offline. A person checks recognisability, plausibility,
   actual conditions, visible-extent boxes and negatives. Rejected candidates
   do not enter training. Record acceptance and rejection reasons.
5. Version the approved training collection and trigger a recorded retraining
   job. Evaluate on the fixed real validation version for that cycle.
6. Promote only if the predeclared detection, ordinary-scene, false-positive and
   deployment checks pass. Keep the current model on failure and retain the
   preceding checkpoint for rollback.

An expanding diagnostic collection is development data. It is not an untouched
test. Do not compare one model on version 1 with another on version 2 and call
the difference model improvement. Keep the assessed final test outside routine
retraining. Future independent release tests need fresh groups; once their
results guide development, they are no longer fresh evidence for a later claim.

## Evaluation record

Use AP50-95, AP50, precision and recall at a shared validation-selected operating
threshold, missed-duck counts and false boxes on no-duck images. Report ordinary
and targeted conditions, image/object/group counts, generation and review effort,
and paired uncertainty by capture group where feasible. Small condition counts
support limited conclusions. Image tags describe scenes; per-duck claims need
reviewed per-object condition records and corresponding evaluator support.

Record each chain: diagnostic version, checkpoint, predictions, rationale,
generation manifest, approved training data, training settings, validation
results, deployment decision and rollback checkpoint. Automation must preserve
these records rather than replace them with an unexplained success flag.
