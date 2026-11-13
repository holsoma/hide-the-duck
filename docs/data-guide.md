# Data guide

## Current diagnostic-led collection

Follow the [collection plan](collection-plan.md): 165 real training, 80 diagnostic,
50 real validation and 100 sealed final-test images. The previous SF55/SF100
sections below describe historical preparation and must not determine the new
roles or counts. Preserve original train/val membership.

The annotator now supports the `diagnostic` role and image-level `ordinary`,
`low-light`, `head-occluded`, `body-occluded` and `multiple-ducks` tags alongside
the existing tags. Capture groups still have one role and old project backups
remain readable. For mixed multi-duck visibility, keep reviewed per-object
records or indexed notes; image-level tags cannot establish object-level recall.

Diagnostic exports use `images/diagnostic` and `labels/diagnostic`. They are never
included in the train, val or test paths. Prepare a separate reviewed diagnostic
dataset with `hide-duck-data prepare EXPORT --output data/diagnostic-v1
--source-kind real --required-splits diagnostic` (one command line), then validate
using the same required split. This stores an explicit `diagnostic` key in the
prepared YAML, not a training or validation alias. The automatic diagnostic
evaluation runner remains planned; do not pass this YAML directly to YOLO as
a training dataset. Independent review still applies.

Use [generation rationales](generation-rationale.md) and preserve generation
dates when selecting from the existing synthetic pool. The final test remains
outside generation, routine inference and retraining.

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

### Browser batch annotation

The [website annotation workspace](https://holsoma.github.io/hide-the-duck/annotator.html)
accepts multiple JPEG/PNG files and stores images and draft labels in the current
browser using IndexedDB. It supports up to 200 images and 250 MB per workspace,
with a 16 MB and 24 million pixel limit per image. No photograph or annotation is
uploaded to the website. Browser storage is not shared with teammates and may be
cleared by the browser.

1. Enter a name in **Annotator for all loaded images**. Editing this field applies
   the name to every loaded photograph and future imports. The browser remembers
   it after a reload or a new batch. Restoring a project keeps its saved per-image
   annotator names until you edit this shared field.
2. Leave **Import capture group** on **New automatic group** to give each import
   one unique, stable group ID. For later photographs of the same scene, choose
   its existing group before adding the files. Use the queue or Previous/Next
   controls to open an image.
3. If an import contains several scenes, tick the photographs that belong
   together and choose **New group for selected**. Use **Select all** or
   **Clear selection** to change the ticked set. **Assign selected to existing
   group** joins selected photographs to a group already in the workspace.
   The current image's **Capture group** dropdown can also move that image to
   an existing group. Group IDs are generated for you; no ID typing is required.
4. Draw one visible-extent box per physical duck, or start with the saved
   baseline's [box suggestions](#baseline-box-suggestions). Select a box to edit
   or delete it. After editing pixel coordinates, choose **Apply coordinates**
   and check the box.
5. Record the condition, optional extra tags and notes. Choose **Mark labelled**
   only after checking all ducks. For a genuine negative,
   choose **Mark no duck** with no boxes. Exclude unresolved or unsuitable images.
6. Choose the **Dataset split** for the current group. It takes effect immediately
   and applies to every loaded member of that group. Exact duplicate files are
   skipped, but near-duplicates still require a separate check.
7. Download **Save project JSON** regularly. To move work between browsers, add
   the same original photographs first, then restore this JSON. Matching uses
   image SHA-256, not filenames. A backup includes labels and metadata, not images.
8. Download **YOLO ZIP** for finished positives and explicit negatives. Unfinished
   and excluded images are omitted. Independent review remains pending.

Automatic IDs do not detect scenes. A burst, repeated background setup and its
clear/occluded pairs must share one group, including across separate imports.
Separate unrelated scenes before allocating groups to different splits. Older
projects with blank groups receive generated IDs grouped by their existing split;
their previous split choices are preserved. Check these groups before training.

Localhost and GitHub Pages have separate browser storage. Transfer work using the
project JSON and original images. The tool does not implement shared queues,
reviewer sign-off or polygon segmentation.

The [baseline importer](baseline.md#import-the-export) combines one or more YOLO
exports, checks files and grouped splits, and creates a pending `reviews.csv`.
A second reviewer signs off there before the training command accepts the data.
Complete the annotator and visibility fields before exporting a baseline batch.

### Photo categories and collection tracking

Choose one **Primary photo category** for each photograph: ordinary, low lighting,
head obscured, body obscured, small target, clutter, multiple ducks or negative.
Use the main collection purpose, then record overlapping conditions with
**Additional condition tags**. Keep **Visibility condition** separate: it records
whether the duck is unobscured, partially occluded or heavily occluded.
The detector still has one class, `0 = duck`.

For a new real capture group, set **Collection tracking for this group** to
**New real collection**. This applies to all loaded group members and later imports
into that group. Leave older real photographs and synthetic candidates outside
this plan. Group membership still describes a physical setup, not a category.

Assign **Shot number in this group** using the role-specific labels:

- Diagnostic and new validation: 01 ordinary clear view, 02 ordinary other
  viewpoint, 03 low lighting, 04 head obscured, 05 body obscured, 06 small target,
  07 clutter or exactly two ducks, 08 negative with distractors.
- New training: 01–04 ordinary, 05 low lighting, 06 head or body obscured,
  07 small target or clutter/multiple ducks, 08 negative.
- Final test: 01 ordinary, 02 negative, 03–05 challenging photographs. Follow
  the category allocation for your test group in the collection plan. The tool
  does not infer a T01–T20 allocation from an automatically generated group ID.

**Check this group's shots** lists missing, duplicate, unfinished and mismatched
slots. Exclude rejected retakes so they do not fill a slot. The check cannot verify
viewpoint, illumination or distractors from pixels; inspect those conditions.

**New real-photo collection counts** compares finished photos in loaded, tracked
groups against the new-photo targets: 120 training, 80 diagnostic, 40 validation
and 100 final-test photos. Each photo counts in one primary category. Additional
tags do not fill extra quotas. Drafts and excluded images do not count. Counts are
local to the loaded batch, are not shared team progress and do not establish review
approval. Unassigned finished photos are reported separately. The 200-image browser
limit means the whole collection cannot be loaded at once.

The category and annotation-status filters affect navigation and **Select visible**.
Changing a filter clears the queue selection. Filters do not restrict backups,
YOLO exports or collection counts. The current photo stays open if an edit makes
it fall outside the filter. All exported annotations still need independent review.

Project JSON and `annotations.json` retain `primaryCategory`, `shotNumber` (1–8 or
null) and `collectionPlan` (`none` or `first-cycle-real`). Version 1 backups without
these fields remain readable: category defaults to `unassigned`, shot to null and
plan to `none`. Existing boxes, tags and roles are retained; categories are not
guessed. Use this updated annotator when restoring backups containing these fields.
Changing a labelled photo's category reopens it for confirmation. **Mark no duck**
sets the Negative category; selecting the category alone does not confirm a negative.

The Python importer validates these fields and reports primary-category and tag
counts. Evaluation produces separate `by_category` and `by_tag` metrics, preserving
the existing visibility breakdown. Category rows partition the photos; tag rows
can overlap. Older records appear under `unassigned`. These are image-level results,
so they do not establish per-duck visibility performance in mixed scenes.

### Baseline box suggestions

Install the [baseline dependencies](baseline.md#install-on-the-mac), then start
the local detector from the repository root:

```bash
python app/serve.py --checkpoint checkpoints/baseline-20261006.pt --device auto
```

1. Open the annotation workspace and choose **Check model** under **Baseline
   box suggestions**. **Connect to the saved baseline** contains the local
   server address and command. If Pages cannot connect, open
   [the local annotator](http://127.0.0.1:8000/annotator.html).
2. Open an image and choose **Suggest boxes for current image**. The browser
   sends that image to the local server for processing in memory. The default
   minimum confidence is 0.10, intended for review proposals. Lowering it can
   reveal more candidates and more false detections. It does not change the
   evaluation threshold.
3. Inspect the dashed proposals. Select the correct ones and choose **Add
   selected suggestions**, or choose **Discard suggestions**. Adding suggestions
   keeps existing boxes, so check for overlapping or duplicate labels. Edit
   added boxes and draw every duck the detector missed.
4. Check the entire image, condition and duck count, then choose **Mark labelled**.
   No proposals does not mean no duck. Choose **Mark no duck** only after manual
   inspection confirms a genuine negative.

Suggestions remain separate from labels until you add them. They do not mark an
image complete or approve independent review. The project JSON and YOLO ZIP
metadata preserve accepted suggestion history, including the checkpoint hash,
proposal settings and original boxes. Keep this metadata with the final labels.

The baseline's errors are most likely on the conditions this experiment targets.
Review images with predictions hidden as well, and have a second person check
missed ducks and visible box extent. For the controlled comparison and
per-object occlusion labels, follow [the occlusion experiment](occlusion-experiment.md).

### YOLO output format

Use one matching `.txt` label file per image, with one row per duck:

```text
0 0.500000 0.500000 0.250000 0.400000
```

The five values are class ID, horizontal centre, vertical centre, width and
height. Class `0` means `duck`. All four coordinates are normalised to 0–1.
For a 1000 × 500 image, a pixel box `[375, 150, 625, 350]` produces that row.
Multiple ducks produce multiple rows. The tool writes an empty file for an
explicit negative; it never exports an unfinished image as a negative. See the
[Ultralytics detection format](https://docs.ultralytics.com/datasets/detect/).

```text
images/train/duck_<image-id>.jpg
labels/train/duck_<image-id>.txt
images/val/duck_<image-id>.png
labels/val/duck_<image-id>.txt
annotations.json
data.yaml
```

Exported filenames contain a checksum prefix, so duplicate original filenames do
not overwrite labels. `annotations.json` preserves the full checksum, original
name, image dimensions, pixel boxes, condition tags, capture group, split,
annotator, notes and pending review status. Keep this metadata with the dataset;
YOLO text files do not preserve collection or review information.

The exporter creates `data.yaml` only when all exported images have a capture
group and split, and both training and validation images exist. Set its `path`
to the extracted dataset's absolute directory before training. Otherwise the ZIP
contains `SPLITS_REQUIRED.txt` and unassigned files remain under `unassigned/`.
The presence of a configuration does not prove independent review or split
quality. Images retain original bytes, so use an image loader that honours JPEG
orientation metadata when decoding them.

### Independent review procedure

1. Calibrate all annotators on the same 30 to 50 varied images.
2. Discuss disagreements and add visual examples to the annotation tool instructions.
3. A second person reviews every image for class, count, box tightness and missed objects.
4. The data lead adjudicates unresolved items without seeing model predictions on hold-out test images.
5. Export a review log with image ID, first annotator, reviewer, status and issue code.

Useful issue codes: `missed`, `extra`, `loose`, `tight`, `wrong-target`, `uncertain`, `corrupt`.

## Grouped splits

For the [current occlusion experiment](occlusion-experiment.md), new real
photographs are sealed test data only, with no new real training or validation
split. Original real training photographs may remain generator references;
new real test photographs may not. The two fine-tuning runs share a separate
50-image synthetic validation collection.
The only new training images are the nested approved synthetic collections of
55 and 100 images described below. Preserve the original pilot's split choices.

Assign complete capture groups, not individual images, to train, validation or test. Compute perceptual or exact hashes to find copied or near-duplicate frames, then keep each duplicate cluster in one split.

1. Freeze image IDs, group IDs and checksums.
2. Stratify groups approximately by condition and target count.
3. Allocate groups to train, validation and hold-out test.
4. Check zero overlap for image IDs, checksums, duplicate clusters and group IDs.
5. Publish the manifest as an immutable dataset artefact.

The exact split proportions depend on collection volume and the experiment.
For a collection that includes new real training data, 70/15/15 by groups is a
possible starting proposal. It does not apply to the current evaluation-only
real collection. Reserve enough independent real test groups for the
planned conditions, and record image, object and group counts for every split.

### Collection coverage matrix

Maintain the following matrix from the reviewed split manifest. The site currently
shows planned conditions and pending counts; it does not establish that the
collection or balancing checks have been completed.

| Condition | Review rule | Train | Validation | Real test |
| --- | --- | --- | --- | --- |
| Unobscured | The target is fully visible | Pending | Pending | Pending |
| Partial occlusion | Some target parts are covered; identity and visible extent remain clear | Pending | Pending | Pending |
| Heavy occlusion | Most target parts are covered; a reviewer can still recognise the duck | Pending | Pending | Pending |
| No duck / negative | Two reviewers confirm there is no approved target | Pending | Pending | Pending |
| Clutter / distractors | Additional scene tag | Pending | Pending | Pending |
| Small target | Additional size tag, with image and box dimensions recorded | Pending | Pending | Pending |
| Unusual viewpoint | Additional viewpoint tag | Pending | Pending | Pending |

Partial obscuration and partial occlusion name the same condition. Agree visual
examples for the two occlusion tags during annotator calibration. Record the main
visibility condition for each image; where several ducks are present, use the most
occluded identifiable duck and retain object-level tags in the annotation record.
Clutter, size and viewpoint tags may overlap the visibility groups, so row totals
must not be added as though the groups were all exclusive. Fully hidden or
unidentifiable targets do not become positive labels by assumption.

Check condition coverage after capture groups are allocated. Address missing
conditions by collecting new independent groups, not by moving near-duplicates
across splits. Record actual counts and deviations rather than claiming exact
balance. Keep the real test data sealed against tuning and generation.

Gallery placeholders are configured in `app/site/assets/collection.json`. Replace
them only with deliberately selected publication examples from reviewed training
data. Add the asset path, `split: "train"` and `reviewStatus: "approved"` for each
example. A public gallery is not a storage location for the full dataset or the
sealed test set. Populate matrix counts from the full reviewed manifest, not from
the gallery sample.

## Negative images

Negatives have no approved target and no bounding boxes. They are required to measure false positives, especially for yellow objects and duck-like distractors. A second reviewer must confirm negatives because a missed small duck silently becomes a harmful label error.

Keep negative scene groups under the same split isolation rules. Report negative-image false-positive rate alongside the required detector metrics when feasible.

## Synthetic candidate curation

Generation is offline. It must never receive a hold-out test image, test-derived
prompt or test result. Freeze the synthetic validation collection before model
selection and keep its images and related scene groups outside training.

For every candidate, record generator name and exact checkpoint, licence, seed,
prompt or conditioning input, sampler settings, generation time, source code
commit and requested difficulty factors. For the 55- versus 100-image comparison,
predeclare candidate IDs, category quotas, acceptance criteria and selection
order. Hide model scores during selection. Baseline proposals assist annotation
only after the images have been selected.

Review in this order:

1. **Target validity:** a positive contains an identifiable physical-looking target under the current class definition. For an intended negative, confirm that no approved target is present.
2. **Annotation feasibility:** visible extent and object count are unambiguous.
3. **Plausibility:** geometry, shadows, surfaces and occlusion do not contain defects likely to teach shortcuts.
4. **Hard-example relevance:** difficulty matches a named baseline weakness or planned factor.
5. **Diversity:** avoid near-duplicates and repeated backgrounds.

Reject candidates with missing or fused objects, impossible geometry, misleading text or watermarks, annotation ambiguity, obvious generator defects, or only superficial difficulty. Record one primary rejection reason. Annotate and second-review accepted candidates using the same box rules as real images.

Keep separate artefacts for raw candidates and approved collections, including
their reviewed annotations, source records, groups and difficulty tags. The
current experiment compares the unchanged baseline B0, SF55 fine-tuned on
55 approved synthetic images, and SF100 independently fine-tuned on those same
55 plus 45 more. Both start from exact B0 weights with fresh optimisers. Neither
training run includes real photographs in batches, replay or augmentation
sources. Follow [the synthetic fine-tuning guide](synthetic-finetuning.md) to
prepare training-only synthetic datasets and a separate validation-only synthetic
dataset. The dedicated trainer requires both independently reviewed inputs;
exporting labels alone does not establish training readiness.

Generate one pool of 150 candidates using
[the full Mac batch](flux2-klein-mac.md#generate-the-occlusion-experiment-collection).
Review and select 55, then add 45 from the same pool to reach 100. The plan
varies occlusion, visible body parts, poses, backgrounds, clutter, distractors,
central and border placements, and five target sizes. Check those variations
in the actual images. The pool allows rejections but does not guarantee enough
suitable images; record shortages without weakening the acceptance rules.

| Main condition | Candidates | Frozen 55 approved | Nested 100 approved |
| --- | ---: | ---: | ---: |
| Partial occlusion | 45 | 16 | 30 |
| Heavy occlusion | 45 | 16 | 30 |
| Multiple ducks | 30 | 11 | 20 |
| No duck | 15 | 6 | 10 |
| Ordinary | 15 | 6 | 10 |
| Total | 150 | 55 | 100 |

Use one main category for quota counting and preserve overlapping object and
scene tags separately. Freeze and checksum the 55-image manifest before
examining fine-tuned results. The 100-image collection retains every one of
those 55 images, adding 14 partial, 14 heavy, nine multi-duck, four negative
and four ordinary images. Do not replace early members based on model scores
or validation performance. Record any data correction and re-freeze both sets
before relying on subsequent training comparisons.

Generate 75 separate validation candidates and approve 50: 15 partial, 15 heavy,
ten multi-duck, five no-duck and five ordinary. Use the
[validation batch workflow](flux2-klein-mac.md#generate-separate-synthetic-validation-images),
which records different reference image IDs, generated scenes and seeds.
Keep images, hashes and related generated scene groups separate from all 100
training images. Different reference IDs do not establish independent real
capture groups; retain that limitation in the report.

Match the fine-tuning runs by total optimiser updates and effective batch size,
rather than epochs, and report their different per-image exposures. Keep the
synthetic training, synthetic validation and real test exports separate. Prepare
them with `--required-splits train --source-kind synthetic`,
`--required-splits val --source-kind synthetic`, and
`--required-splits test --source-kind real`, respectively.
The importer accepts a single-split browser export even when
it contains `SPLITS_REQUIRED.txt`, and creates its own `data.yaml`. Do not
mislabel images or move them between splits to obtain a configuration. See
[the commands and review checks](synthetic-finetuning.md#prepare-the-fixed-synthetic-collections).

## Review queue for the envisioned retraining pipeline

Queue images with low-confidence duck predictions and known duck images with missed detections. A missed duck can be identified from a person's report or an existing reviewed annotation. Record the flag reason and the detector version used to score the image.

A person reviews the image, confirms the duck class and draws or corrects the bounding boxes. Only approved examples enter a new version of the hard-example collection. Keep real feedback images and selected synthetic images identifiable by their source. For the current synthetic-only experiment, real evaluation images remain outside the training collection.

Use approved collection updates to trigger fine-tuning and validation in the envisioned CI/CD pipeline. Keep validation and held-out test images outside the training collection, and retain the existing capture-group and duplicate checks.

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
