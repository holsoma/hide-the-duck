# Research phases

Hide the Duck tests whether synthetic-only fine-tuning improves rubber-duck
detection on new real photographs, especially occluded ducks. Compare the saved
real-trained baseline (B0), its synthetic-only fine-tuned version (SF), and the
same YOLO11n architecture trained from random weights on the identical synthetic
collection (S0). These phases follow the
[current experiment protocol](occlusion-experiment.md).

## Phase 1: Real-data baseline

Keep the completed real-trained checkpoint at `checkpoints/baseline-20261006.pt`
as B0. Preserve the original pilot's training and validation groups. Collect new
real photographs covering unobscured ducks, occlusion, clutter, varied viewpoints
and confirmed negatives. Assign their whole capture groups to real validation or
sealed test only. They must not enter SF or S0 training or generator references.
Follow the [data guide](data-guide.md).

## Phase 2: Hard-example collection and fine-tuning

Generate candidates using original real training references only. Queue outputs
with low duck-confidence scores and ducks the detector missed, where human review
or a reviewed annotation confirms the miss. Low confidence alone does not prove
that an output is valid or useful for training.

Review duck identity, scene validity, visible-extent annotation and the intended
difficulty. Annotate accepted examples and review their labels, then approve them
into a versioned hard-example collection with source records and capture groups.
Retain rejected examples as feasibility evidence.

Fine-tune SF from B0 with a newly initialised optimiser. Train S0 from random
weights in the same YOLO11n architecture, without loading pretrained weights.
Both use exactly the approved synthetic images, with no real images in training
batches, replay or augmentation sources. Match optimiser steps, schedule,
effective batch size, resolution and ordinary augmentation. Record initialisation
and image counts. Follow the [experiment procedure](experiments.md).

## Phase 3: Real-world evaluation

Freeze choices using validation before opening the real test set. Compare the
three models using the same protocol. Report ordinary and occluded
scene results, false detections on negatives, independent scene counts and failures.
Report generation and review effort as well as detector results. A small or
single-seed study supports a limited conclusion. See [evaluation](evaluation.md).

B0 versus SF measures change after extra synthetic training; it does not isolate
synthetic content from extra updates. SF versus S0 compares initialisation and
prior training history under the matched update budget.

## Phase 4: Envisioned CI/CD retraining pipeline

The intended end product is a continuous integration and delivery (CI/CD)
retraining pipeline. It would queue low duck-confidence outputs and human- or
annotation-confirmed missed ducks, send them for human review and annotation, then
approve accepted examples into the hard-example collection.

Each approved synthetic collection version would trigger fine-tuning from a
recorded checkpoint. The pipeline would validate and log the candidate checkpoint, dataset
version, settings, metrics and failures. It would promote the candidate only when
predeclared validation and deployment checks pass, retaining the current checkpoint
when they fail.

Human approval controls training inputs, and the real validation set controls
promotion. Keep the held-out real test photographs, annotations and results out of
the feedback collection, retraining and promotion decisions. Use the test set only
for the frozen final evaluation described in Phase 3.
