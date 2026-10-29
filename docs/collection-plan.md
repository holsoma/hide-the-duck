# First-cycle collection and execution plan

Current targets as of 29 October 2026. Follow the
[diagnostic workflow](diagnostic-workflow.md). The main comparison is now B1
with general versus targeted synthetic fine-tuning; SF55/SF100 is historical.

## Collection totals

| Role | Existing real images | New images | New capture groups | Final images / groups |
| --- | ---: | ---: | ---: | --- |
| Training | 45 | 120 | 15 | 165 / 18 |
| Diagnostic | 0 | 80 | 10 | 80 / 10 |
| Validation | 10 | 40 | 5 | 50 / 6 |
| Final test | 0 | 100 | 20 | 100 / 20 |
| Total | 55 | 340 | 50 | 395 / 54 |

Targets are workload allocations, not evidence of sufficient statistical power.
Check the original four group identifiers against physical scenes. A capture
group is a related setup, not an annotation import or a condition category.
Keep all images of a related setup in one role, including edited versions,
neighbouring frames and ordinary/challenging pairs. Allocate roles before
examining model results. Distribute background types across roles.

## Training: 15 new groups, eight images each

Collect four ordinary, three challenging and one negative image per group.
Across all groups this is 60 ordinary, 45 challenging and 15 negative images.
The 45 challenging images comprise 15 low-light, 15 occluded (eight head and
seven body), ten small-target and five clutter/multiple-duck photographs.
For every group, take one low-light and one occluded image; use a small target
in ten groups and clutter/multiple ducks in the remaining five.

Ordinary means identifiable, unobscured, adequately lit and reasonably sized.
Vary viewpoints, positions, backgrounds and available duck colours. Unobscured
does not automatically mean ordinary. Keep some real difficult examples so
synthetic data addresses remaining weaknesses rather than deliberately missing
basic training coverage. Add these 120 photographs to the existing 45.

## Diagnostic: ten new groups, eight images each

| Shot | Primary condition | Across ten groups | Capture instruction |
| --- | --- | ---: | --- |
| 01 | Ordinary clear view | 10 | One duck, adequate light, front or front-side view |
| 02 | Ordinary other viewpoint | 10 | Side or rear-side view, still clear and adequately lit |
| 03 | Low lighting | 10 | Repeat 01 with reduced light; keep size and angle similar |
| 04 | Head obscured | 10 | Hide head and bill while leaving an identifiable body |
| 05 | Body obscured | 10 | Hide part of the body; keep head and bill visible |
| 06 | Small target | 10 | Unobscured duck farther away in adequate lighting |
| 07 | Clutter or multiple ducks | 10 | Five groups: visible duck in clutter; five: exactly two ducks |
| 08 | Negative with distractors | 10 | Remove every duck; retain plausible non-duck objects |

This gives 20 ordinary, 50 challenging positive and ten negative photographs.
Clutter and multiple ducks have five images each and remain separate exploratory
categories. The collection is deliberately varied, not a measurement of how
often conditions occur in deployment.

Example setups: dining table, kitchen counter, bookshelf, study desk, floor
beside a sofa, dry bathroom counter, sheltered patio table, another room's
windowsill, sheltered bench and classroom table. Use physically distinct
setups across several locations where possible. Do not reuse a training or
generator-reference setup under a new group name.

Use roughly 20-30% of image width for ordinary ducks and 5-10% for small targets
as practical framing guides. These are not performance thresholds. Check that
the low-light photograph actually appears dimmer after camera exposure
adjustments; record blur separately. Use opaque occluders and review actual
visibility. If the remaining shape cannot identify a duck, mark it uncertain
and retake the photograph, not negative. Do not infer a hidden duck solely
from knowing where it was placed.

Name records consistently, for example `diag-G01-04`. Record the capture group,
role, primary condition, additional tags, duck count, colour, head visibility,
annotator and uncertainty. For multiple ducks, record each duck separately in
a reviewed sidecar or indexed notes. Keep predictions separate from labels.
Retain valid successes as well as failures after evaluation.

## Validation: five new groups, eight images each

Use the diagnostic eight-shot recipe on five different setups. Alternate shot
07 between clutter (three groups) and two ducks (two groups). Add the 40 new
images to the existing ten validation photographs. Freeze this real validation
version for B1 and both synthetic continuations. Do not move the original ten
into the final test. Use this collection to select checkpoints and thresholds;
use the diagnostic collection to develop detailed generation hypotheses.

## Final test: twenty new groups, five images each

Each group has one ordinary image, one negative and three challenging images.
Across the 60 challenging photographs collect 15 low-light, 15 head-obscured,
ten body-obscured, ten small-target and ten clutter/multiple-duck cases (five
of each). One valid allocation is:

| Groups | Three challenging shots per group |
| --- | --- |
| T01-T05 | Low lighting, head obscured, body obscured |
| T06-T10 | Low lighting, head obscured, small target |
| T11-T15 | Low lighting, body obscured, clutter |
| T16-T20 | Head obscured, small target, two ducks |

Together with 20 ordinary and 20 negative photographs, this is 100 images.
Annotate and review them, then freeze the manifest and keep predictions out of
development. All frozen final models see the same test version. Do not discard
valid test photographs after seeing scores or return to tuning on that result.

## Synthetic collection already available

The two local labelled exports contain 100 unique synthetic images, 107 boxes
and 15 negatives. Preserve all 100 as a candidate training pool. File checks
confirm identity and label format, not visual validity or independent approval.
The 55-image export has pending review; the 45-image export needs its missing
annotation metadata restored. Tag actual lighting and head/body visibility.
Keep original generation dates and source references. The separate earlier
synthetic validation batch remains historical/supplementary evidence, not the
real validation set for this experiment.

The first synthetic comparison uses two 40-image batches. For targeted training,
provisionally select 30 matching supported weaknesses and ten ordinary or
negative examples. The general batch uses a fixed broad selection recipe.
Freeze counts, selection rules, review and any overlap before training. Generate
missing examples only after recording a reason. Existing images were generated
before the diagnostic analysis; describe this first cycle as retrospective
selection rather than inventing an earlier failure-discovery step.

## Responsibilities and completion evidence

Assign a named owner to each task in the team checklist. Suggested roles are
coordination roles, not claims that a teammate has accepted an assignment.

| Order | Suggested owner | Work | Completion evidence |
| --- | --- | --- | --- |
| 1 | Synthetic/data lead | Review and tag the existing 100 synthetic images | Source mapping, actual-condition tags, review decisions and corrected labels |
| 2 | Data lead | Collect and review 80 diagnostic photographs; evaluate B0 | Ten-group manifest, reviewed labels, predictions and condition error table |
| 3 | Model/data leads | Add 120 training and 40 validation images; prepare 100 sealed test images; train B1 | Reviewed split manifests, B1 checkpoint, settings and real validation results |
| 4 | Evaluation lead | Diagnose B1 using the frozen diagnostic version | Error counts with denominators, examples and one or two generation rationales |
| 5 | Synthetic/model leads | Freeze two 40-image batches and run matched continuations | Reviews, selection rules, matching training budgets, checkpoints and validation results |
| 6 | Evaluation lead | Freeze all choices and run the final real test | Same-test prediction records, condition counts, uncertainty and report |
| 7 | Pipeline lead | Connect monitored data, generation, human review, retraining and promotion | Demonstrated cycle, rejected-candidate path, failed-validation path and rollback |

Current progress: B0 and the original 55 reviewed real images are available;
100 synthetic images have label files but still need the checks above. New
real collections, B1, the 40-image comparisons and automatic operation remain
planned. Personal checklist changes on the website stay in that browser.
Export a dated checklist JSON to share progress; the page is not a shared task
database and a completion tick is not experimental evidence.
