# Experiment procedure

## Required comparisons

| Run | Start | Training data | Purpose |
| --- | --- | --- | --- |
| Baseline | Exact pretrained checkpoint | Real train split with ordinary augmentation | Establish detector and expose validation weaknesses |
| Real-only continuation | Exact baseline checkpoint | Real train split | Control for extra optimisation |
| Hard-example continuation | Same baseline checkpoint | Real train split plus the approved hard-example collection | Test whether selected synthetic examples improve detection on real photographs |

The two continuation runs must match optimiser steps, starting checkpoint, optimiser, learning-rate schedule, batch size, input resolution and ordinary augmentation. The real-only continuation controls for improvement from additional training. Record the hard-example count, selection rule and real-to-synthetic sampling ratio. If memory forces gradient accumulation, match effective batch size and steps.

Start with seed 42. Repeat key comparisons only after dataset, interface, deployments and final protocol are secure. A single seed cannot establish stability, so state that limitation.

## Build the hard-example collection

Generate candidates using real training inputs only. Queue outputs with low duck-confidence scores and examples where human review or a reviewed annotation confirms that the detector missed a duck. Low confidence is a review signal; it does not establish that a candidate contains a valid duck or is useful for training.

Review duck identity, scene validity and the intended difficulty. Annotate every accepted candidate, then review the labels before approving it into the hard-example collection. Record the source, generation settings, detector checkpoint, predictions, review decision and capture group. Keep related candidates in the same group and exclude rejected or unreviewed outputs from training.

Save a versioned collection with image, object and group counts. Use its approved synthetic examples with the real training photographs to fine-tune the detector. Keep validation and hold-out test inputs, annotations and results out of this feedback collection.

## Before a run

- [ ] Copy [`experiments/template`](../experiments/template/README.md) to a dated directory.
- [ ] Write one falsifiable question and planned decision.
- [ ] Replace every relevant `PENDING` field.
- [ ] Use exact dataset and checkpoint `:vN` artefacts, never only `:latest`.
- [ ] Record Git commit, Python and library versions, device and GPU details.
- [ ] Confirm group-isolated train and validation manifests.
- [ ] Confirm no hold-out test input or result is used.
- [ ] Diff matched continuation configurations and review every difference.
- [ ] Define stopping, checkpoint-selection and failure-recovery rules before launch.

Validate the continuation configuration with:

```powershell
hide-duck-config configs/continuation-hard.yaml
```

## During and after a run

Track step-level losses and learning rate, validation metrics at a fixed interval, wall time, processed samples, effective batch size and recovery events. Log run checkpoints as artefacts. The saved local detector copy at `checkpoints/baseline-20261006.pt` is the documented Git exception.

After completion:

1. Select checkpoints using validation data only and the predeclared rule.
2. Record AP50-95, AP50, precision and recall plus condition and ordinary-scene breakdowns.
3. Inspect false positives and false negatives without changing the test protocol.
4. Write observations, alternative explanations and limitations in `results.md`.
5. Link the W&B run and exact input/output artefacts.
6. Commit the configuration and report even when the run fails.

## Fair-comparison audit

| Must match | May differ by design |
| --- | --- |
| Baseline checkpoint bytes/version | Training dataset composition |
| Optimiser and schedule | Real-to-synthetic sampling ratio |
| Optimiser steps and effective batch size | Approved hard-example count |
| Resolution and ordinary augmentation | Run name and descriptive tags |
| Evaluation code, thresholds and validation set | Expected explanatory notes |

Do not compensate for a disappointing hard-example run with extra steps, different thresholds or a second look at test results. Such a run is a new exploratory experiment and cannot replace the controlled comparison.

## Result recording

Report estimates as measured, without inventing precision. Include image, object and group counts for each breakdown. For empty or very small conditions, report `not estimable` or a count warning rather than a misleading percentage. Keep aggregate W&B charts linked, but copy final tables and the decision into the committed experiment report.

## Envisioned CI/CD retraining pipeline

The intended end product is a continuous integration and delivery (CI/CD) pipeline for reviewed hard examples. Its workflow is:

1. Queue low duck-confidence outputs and human- or annotation-confirmed missed ducks from eligible training inputs.
2. Ask a person to review candidate validity and annotate accepted examples.
3. Approve reviewed images and labels into the hard-example collection.
4. Version the collection and the combined real and synthetic training dataset, preserving sources and groups.
5. Trigger fine-tuning from a recorded checkpoint with saved training settings.
6. Validate the candidate checkpoint on the fixed real validation set and log the dataset version, checkpoint, settings, metrics and failures.
7. Promote the candidate only if the predeclared validation and deployment checks pass. Keep the current checkpoint when they fail.

Human approval controls which examples enter training. Set the promotion checks before a retraining run, including aggregate detection metrics, occluded-scene results and false detections on negative photographs. Keep the held-out real test set sealed for final evaluation; its images and results must never feed the retraining queue or promotion decisions.

