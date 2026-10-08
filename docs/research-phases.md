# Research phases

Hide the Duck tests whether reviewed synthetic examples selected using a detector
improve rubber-duck detection on unseen real photographs. The selected examples
form a hard-example collection for fine-tuning alongside real photographs. These
phases describe the research process and its envisioned retraining pipeline.

## Phase 1: Real-data baseline

Collect and annotate real photographs, including unobscured ducks, partial and heavy
occlusion, clutter, small targets, varied viewpoints and confirmed negatives. Review
labels and assign whole capture groups to training, validation or held-out real test.
Train one detector from a recorded pretrained checkpoint and save its validation
results. Follow the [data guide](data-guide.md).

## Phase 2: Hard-example collection and fine-tuning

Generate or composite candidates using real training inputs only. Queue outputs
with low duck-confidence scores and ducks the detector missed, where human review
or a reviewed annotation confirms the miss. Low confidence alone does not prove
that an output is valid or useful for training.

Review duck identity, scene validity, visible-extent annotation and the intended
difficulty. Annotate accepted examples and review their labels, then approve them
into a versioned hard-example collection with source records and capture groups.
Retain rejected examples as feasibility evidence.

Start two continuation runs from the same real baseline: real-only, and real
photographs plus the approved hard-example collection. The real-only continuation
controls for extra optimisation. Match optimiser steps, schedule, effective batch
size, resolution and ordinary augmentation. Record the hard-example count and
real-to-synthetic sampling ratio. Follow the [experiment procedure](experiments.md).

## Phase 3: Real-world evaluation

Freeze choices using validation before opening the real test set. Compare the
baseline and continuations using the same protocol. Report ordinary and occluded
scene results, false detections on negatives, independent scene counts and failures.
Report generation and review effort as well as detector results. A small or
single-seed study supports a limited conclusion. See [evaluation](evaluation.md).

## Phase 4: Envisioned CI/CD retraining pipeline

The intended end product is a continuous integration and delivery (CI/CD)
retraining pipeline. It would queue low duck-confidence outputs and human- or
annotation-confirmed missed ducks, send them for human review and annotation, then
approve accepted examples into the hard-example collection.

Each approved collection version would trigger fine-tuning with real training
photographs. The pipeline would validate and log the candidate checkpoint, dataset
version, settings, metrics and failures. It would promote the candidate only when
predeclared validation and deployment checks pass, retaining the current checkpoint
when they fail.

Human approval controls training inputs, and the real validation set controls
promotion. Keep the held-out real test photographs, annotations and results out of
the feedback collection, retraining and promotion decisions. Use the test set only
for the frozen final evaluation described in Phase 3.
