# Research phases

Hide the Duck tests whether reviewed synthetic examples selected using a detector
improve rubber-duck detection on unseen real photographs. These phases describe the
research process. They are not completed milestones or a dated delivery schedule.

## Phase 1: Real-data baseline

Collect and annotate real photographs, including unobscured ducks, partial and heavy
occlusion, clutter, small targets, varied viewpoints and confirmed negatives. Review
labels and assign whole capture groups to training, validation or held-out real test.
Train one detector from a recorded pretrained checkpoint and save its validation
results. Follow the [data guide](data-guide.md).

## Phase 2: Synthetic comparison

Generate or composite candidates using real training inputs only. Review target
identity, visible-extent annotation, scene plausibility and the intended difficulty.
Retain rejected examples as feasibility evidence.

Start three continuation runs from the same real baseline: real-only, real plus
random valid synthetic examples, and real plus detector-selected valid examples.
Match optimiser steps, augmentation and the synthetic counts and sampling ratio for
the latter two runs. Follow the [experiment procedure](experiments.md).

## Phase 3: Real-world evaluation

Freeze choices using validation before opening the real test set. Compare the
baseline and continuations using the same protocol. Report ordinary and occluded
scene results, false detections on negatives, independent scene counts and failures.
Report generation and review effort as well as detector results. A small or
single-seed study supports a limited conclusion. See [evaluation](evaluation.md).

## Phase 4: Conditional retraining and logging

If repeated comparisons establish a useful gain on real images, a later CI/CD
extension could version reviewed inputs, queue retraining and record datasets,
checkpoints, settings and results. Human review would still control candidate
validity. Validation gates would prevent a worse checkpoint from being promoted.

This phase is a proposal. No automatic retraining pipeline or custom website
deployment workflow is implemented. The GitHub Pages site is published manually as
a static documentation and recorded-evidence snapshot. It does not host Python
inference or train models.
