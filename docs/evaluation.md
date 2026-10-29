# Evaluation protocol

The [diagnostic-led workflow](diagnostic-workflow.md) is the current design.
The [earlier SF55/SF100 evaluation protocol](evaluation-sf55-sf100.md) is retained
as historical evidence, including its command contract and synthetic validation.

## Four distinct roles

Training learns model weights. Diagnostics explain errors and guide synthetic
selection or generation. Real validation selects checkpoints and settings.
The final real test measures frozen models after those decisions are complete.
Keep related capture groups, near-duplicates and edited versions within one role.

For the first cycle, target 165 real training images, 80 real diagnostic images,
50 real validation images and 100 sealed real test images. These are planned
counts. The original ten validation photographs remain development evidence.
They cannot become an unseen final test. See the [shot lists](collection-plan.md).

## Diagnostic analysis

Save predictions from B0 and later B1 against the same reviewed diagnostic
version. Compare boxes with labels, including missing detections, false boxes,
incorrect locations and correct low-confidence detections. Report failures
relative to all examples of a condition, not just the composition of a failure
gallery. Retain successful photographs and record image, object and group counts.

Use the generation rationale to distinguish an observation from its possible
explanation. Lighting, size and visible area can occur together. Image tags
describe scenes; per-duck head-visibility claims require reviewed per-object
records and evaluator support. Small condition groups support limited claims.

## Controlled model comparison

Select B1 using the fixed real validation set. Start both 40-image synthetic
continuations independently from that exact checkpoint. Match training updates,
optimiser, schedule, batch size, resolution, augmentation and checkpoint selection.
Record the general and targeted selection rules, any dataset overlap and sources.

Use AP50-95, AP50, precision and recall at a shared operating threshold selected
on real validation. Record the lower confidence floor used for AP, box-matching
criteria, maximum detections and evaluator version. Report ordinary scenes,
targeted conditions, multiple ducks and false boxes on no-duck photographs.
Define acceptable losses and promotion checks before comparing candidates.

The current SF55/SF100 comparison command enforces the earlier nested datasets
and synthetic validation. Adapt and verify the new comparison runner before
using it for B1 or real validation. Do not relabel old command output as a new
experiment result.

## Final real test

Freeze checkpoints, data versions, thresholds, condition definitions and code.
Evaluate B1 and both continuations on the same 100 real test images. B0 can be
reported as a separate historical reference. Save predictions before examining
aggregate results. Report signed differences, sample counts and paired
uncertainty by capture group where feasible. A null or harmful result is valid.
Do not return to tuning on the final-test result.

## Changing real environments

Version diagnostic additions and compare models on the same version within
each cycle. Retain a fixed ordinary-scene subset for regression checks. Freeze
the real validation version for each model comparison, recording any later
changes. Diagnostic and repeatedly used validation scores are development
evidence; they do not replace an independent final test.

The assessed final test remains outside the automated feedback loop. Future
independent release evaluations require fresh groups. If earlier test findings
guide later development, disclose that use and do not describe the same images
as unseen evidence for the subsequent model.
