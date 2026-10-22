# Experiment procedure

For the next experiment, use the concrete
[occluded-duck experiment protocol](occlusion-experiment.md). It covers the new
real evaluation collection, offline FLUX.2 generation, assisted annotation,
synthetic-only fine-tuning and synthetic-only training from random weights.

## Required comparisons

| Run | Start | Training data | Purpose |
| --- | --- | --- | --- |
| B0: saved baseline | Unchanged `checkpoints/baseline-20261006.pt` | No additional training | Measure the existing real-trained detector on new real evaluation images |
| SF: synthetic-only fine-tuning | Exact B0 checkpoint bytes | Approved synthetic collection only | Measure the change after synthetic adaptation |
| S0: synthetic-only training from scratch | Random weights in the same YOLO11n architecture | Exactly SF's approved synthetic collection | Compare initialisation and prior training history under the matched update budget |

The two trained runs, SF and S0, use the same synthetic images, optimiser-update
budget, optimiser, learning-rate schedule, effective batch size, input resolution,
sampler policy and ordinary augmentation. Their starting weights differ by
design. S0 must not load a generic COCO-pretrained checkpoint: that would be
another pretrained detector, rather than a model trained from scratch. Reset
optimiser state for SF and record both models' initialisation and initial hashes.

SF and S0 receive no original or newly collected real images in their training
batches, replay or augmentation sources. The new real collection is divided by
capture group into validation and sealed test only. Validation selects settings
and checkpoints; test measures the frozen models once. Neither split supplies
generator references. Original real training photographs may remain generation
references, with provenance recorded.

B0 versus SF measures change after extra synthetic training, without isolating
synthetic content from the effect of more updates. SF versus S0 measures the
effect of initialisation and training history under the stated budget. A matched
real-only continuation may be a later control; it is not part of the primary
three-model experiment.

Start with seed 42. Repeat key comparisons only after dataset, interface, deployments and final protocol are secure. A single seed cannot establish stability, so state that limitation.

## Build the hard-example collection

Generate candidates on the Mac using original real training references only.
Keep the new real validation and test photographs out of generator inputs and
prompt development. Queue outputs with low duck-confidence scores and examples
where human review or a reviewed annotation confirms that the detector missed a
duck. Low confidence is a review signal; it does not establish that a candidate
contains a valid duck or is useful for training.

Review duck identity, scene validity and the intended difficulty. Annotate every accepted candidate, then review the labels before approving it into the hard-example collection. Record the source, generation settings, detector checkpoint, predictions, review decision and capture group. Keep related candidates in the same group and exclude rejected or unreviewed outputs from training.

Save a versioned collection with image, object and group counts. Its approved
synthetic images are the sole training-image source for SF and S0. Keep all real
evaluation inputs and their annotations outside this training collection.

## Before a run

- [ ] Copy [`experiments/template`](../experiments/template/README.md) to a dated directory.
- [ ] Write one falsifiable question and planned decision.
- [ ] Replace every relevant `PENDING` field.
- [ ] Use exact dataset and checkpoint `:vN` artefacts, never only `:latest`.
- [ ] Record Git commit, Python and library versions, device and GPU details.
- [ ] Confirm identical synthetic training manifests for SF and S0 and separate
      group-isolated real validation/test manifests.
- [ ] Confirm zero real photographs in either training pipeline.
- [ ] Confirm no hold-out test input or result is used.
- [ ] Diff SF and S0 configurations and review every difference, including the
      required difference in initial weights.
- [ ] Define stopping, checkpoint-selection and failure-recovery rules before launch.

The existing real/mixed continuation configuration templates describe an earlier
comparison. They are not ready-to-run configurations for this design. Prepare
and validate the SF and S0 configurations before launching training; this
documentation change does not implement or run either training job.
The current baseline command requires real training data and pretrained `.pt`
initialisation. It cannot execute the planned synthetic-only or random-weight
runs; separate training support is required first.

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
| Exact approved synthetic images and sampling policy | Starting weights: B0 for SF, random YOLO11n for S0 |
| Optimiser and schedule | Initial weight hashes and recorded training history |
| Optimiser steps and effective batch size | Run name and descriptive tags |
| Resolution and ordinary augmentation | Per-run checkpoints and loss histories |
| Evaluation code, thresholds and validation set | Expected explanatory notes |

Training from scratch may require more updates to converge than fine-tuning.
Keep the primary matched-budget S0 result. An optional, separately predeclared
S0 convergence run may use a larger fixed budget and validation-selected
settings, with all additional updates reported. It cannot silently replace S0.
Do not compensate for a disappointing run with unreported extra steps, different
test thresholds or a second look at test results.

## Result recording

Report estimates as measured, without inventing precision. Include image, object and group counts for each breakdown. For empty or very small conditions, report `not estimable` or a count warning rather than a misleading percentage. Keep aggregate W&B charts linked, but copy final tables and the decision into the committed experiment report.

## Envisioned CI/CD retraining pipeline

The intended end product is a continuous integration and delivery (CI/CD) pipeline for reviewed hard examples. Its workflow is:

1. Queue low duck-confidence outputs and human- or annotation-confirmed missed ducks from eligible training inputs.
2. Ask a person to review candidate validity and annotate accepted examples.
3. Approve reviewed images and labels into the hard-example collection.
4. Version the approved synthetic training collection, preserving sources and groups. Original real references and new real evaluation images remain separate.
5. Trigger fine-tuning from a recorded checkpoint with saved training settings.
6. Validate the candidate checkpoint on the fixed real validation set and log the dataset version, checkpoint, settings, metrics and failures.
7. Promote the candidate only if the predeclared validation and deployment checks pass. Keep the current checkpoint when they fail.

Human approval controls which examples enter training. Set the promotion checks before a retraining run, including aggregate detection metrics, occluded-scene results and false detections on negative photographs. Keep the held-out real test set sealed for final evaluation; its images and results must never feed the retraining queue or promotion decisions.

