# Data guide

This page owns data collection, bounding-box rules, review, splits, synthetic curation and versioning. Evaluation access rules are in [evaluation](evaluation.md).

## Real-image collection

Create a collection register before annotation. Each row must contain image ID, capture-group ID, contributor, date, scene category, device category, consent or provenance, and notes. Strip unnecessary EXIF location data before artefact upload.

Collect independent sessions across:

- ordinary tabletop or floor scenes;
- partial occlusion at several visible fractions;
- clutter and similar-colour objects;
- small targets at greater distance;
- unusual high, low and rear viewpoints;
- distractors such as duck drawings, duck-shaped objects and yellow non-ducks;
- negative scenes with no target.

Vary scenes and sessions before taking many near-identical frames. A burst from one camera position is one group, not independent evidence.

## Bounding-box rules

Annotate the visible rubber duck as one `duck` object.

- Draw the tightest axis-aligned rectangle around the visible physical duck.
- Include visible protruding parts such as the beak and tail.
- For occlusion, box only the visible extent. Do not infer the hidden silhouette.
- For truncation at an image edge, box the visible extent up to the edge.
- Label each separate physical duck once. Do not merge touching ducks.
- Do not label reflections, screen images, drawings, logos or toy shapes that are not in the approved target definition. Tag them as distractors when useful.
- Reject an annotation as `uncertain` if a reviewer cannot decide whether a physical target is present. Resolve it before training.

`PENDING`: the team must approve whether non-rubber duck toys count. Until then, exclude them and record the reason.

## Annotation review

1. Calibrate all annotators on the same 30 to 50 varied images.
2. Discuss disagreements and add visual examples to the annotation tool instructions.
3. A second person reviews every image for class, count, box tightness and missed objects.
4. The data lead adjudicates unresolved items without seeing model predictions on hold-out test images.
5. Export a review log with image ID, first annotator, reviewer, status and issue code.

Useful issue codes: `missed`, `extra`, `loose`, `tight`, `wrong-target`, `uncertain`, `corrupt`.

## Grouped splits

Assign complete capture groups, not individual images, to train, validation or test. Compute perceptual or exact hashes to find copied or near-duplicate frames, then keep each duplicate cluster in one split.

1. Freeze image IDs, group IDs and checksums.
2. Stratify groups approximately by condition and target count.
3. Allocate groups to train, validation and hold-out test.
4. Check zero overlap for image IDs, checksums, duplicate clusters and group IDs.
5. Publish the manifest as an immutable dataset artefact.

The exact split proportions are `PENDING` until collection volume is known. A starting proposal is 70/15/15 by groups, adjusted only to preserve enough independent test scenes. Record image, object and group counts for every split and condition.

## Negative images

Negatives have no approved target and no bounding boxes. They are required to measure false positives, especially for yellow objects and duck-like distractors. A second reviewer must confirm negatives because a missed small duck silently becomes a harmful label error.

Keep negative scene groups under the same split isolation rules. Report negative-image false-positive rate alongside the required detector metrics when feasible.

## Synthetic candidate curation

Generation is offline. It must never receive a hold-out test image, test-derived prompt, or test result.

For every candidate, record generator name and exact checkpoint, licence, seed, prompt or conditioning input, sampler settings, generation time, source code commit and requested difficulty factors. Baseline scoring may prioritise candidates for review but does not replace manual review.

Review in this order:

1. **Target validity:** a physical-looking target under the current class definition is present.
2. **Annotation feasibility:** visible extent and object count are unambiguous.
3. **Plausibility:** geometry, shadows, surfaces and occlusion do not contain defects likely to teach shortcuts.
4. **Hard-example relevance:** difficulty matches a named baseline weakness or planned factor.
5. **Diversity:** avoid near-duplicates and repeated backgrounds.

Reject candidates with missing or fused objects, impossible geometry, misleading text or watermarks, annotation ambiguity, obvious generator defects, or only superficial difficulty. Record one primary rejection reason. Annotate and second-review accepted candidates using the same box rules as real images.

Keep separate artefacts for raw candidates and curated accepted data. If the optional random-valid control is run, sample from candidates that passed validity and plausibility checks, use the same synthetic count, and record the sampling seed.

## Dataset versioning

Each artefact version must include:

- images or stable storage references;
- annotations and class schema;
- split and capture-group manifests;
- checksums;
- collection or generation provenance;
- review status and condition tags;
- a change log from the previous version.

Use exact `:vN` inputs in configurations and reports. `:latest` may be used for exploration but never as the only reference for a reported run. See [W&B conventions](wandb.md) for upload and recovery rules.
