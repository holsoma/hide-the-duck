# Experiment procedure

> Historical plan or procedure. On 29 October 2026 the main project direction changed to [diagnostic-led retraining](diagnostic-workflow.md). Use the [collection and execution plan](collection-plan.md) for current work. The records and older commands below are retained; SF55/SF100 commands do not implement the new B1 comparison.

For the next experiment, use the concrete
[occluded-duck experiment protocol](occlusion-experiment.md). It covers the new
real evaluation collection, offline FLUX.2 generation, assisted annotation,
and synthetic-only fine-tuning using nested collections of 55 and 100 images.

## Required comparisons

| Run | Start | Training data | Purpose |
| --- | --- | --- | --- |
| B0: saved baseline | Unchanged `checkpoints/baseline-20261006.pt` | No additional training | Measure the existing real-trained detector on new real evaluation images |
| SF55: 55-image synthetic-only fine-tuning | Exact B0 checkpoint bytes | 55 approved synthetic images only | Measure the change after synthetic adaptation |
| SF100: 100-image synthetic-only fine-tuning | Exact B0 checkpoint bytes | The same 55 approved images plus 45 additional approved synthetic images | Measure the effect of this larger collection under a fixed update budget |

The two trained runs, SF55 and SF100, use the same total optimiser-update
budget, optimiser, learning-rate schedule, effective batch size, input resolution,
sampler policy and ordinary augmentation. Start both independently from the
exact B0 checkpoint bytes, each with a newly initialised optimiser. SF100 must
not continue from SF55. The training collection changes by design: freeze the
first 55 images, then add 45 to form the 100-image set without replacing any
member. Record starting checkpoint and dataset hashes.

SF55 and SF100 receive no original or newly collected real images in training
batches, replay or augmentation sources. Both runs use the same fixed 50-image
synthetic validation collection to select settings and checkpoints. New real
capture groups supply the sealed final test, which measures the frozen models
once. Test photographs cannot supply generator references. Original real
training photographs may remain generation references, with provenance recorded.

B0 versus either fine-tuned model measures change after extra synthetic
training, without isolating synthetic content from the effect of more updates.
SF100 versus SF55 measures the effect of expanding this nested collection under
the same update budget. A matched real-only continuation may be a later control;
it is not part of the primary
three-model experiment.

Start with seed 42. Repeat key comparisons only after dataset, interface, deployments and final protocol are secure. A single seed cannot establish stability, so state that limitation.

## Build the hard-example collection

Record why each generation condition was chosen using the
[generation rationale guide](generation-rationale.md) and
[experiment note template](../experiments/template/generation-rationale.md).
Link real development observations, counts, alternative explanations and the
proposed generation response. Existing occlusion quotas are a planned recipe;
they do not establish a measured detector weakness. Label unsupported choices
as exploratory hypotheses. Keep generator feasibility findings separate from
detector failures, and keep sealed-test results out of the reasoning.

Generate candidates on the Mac using original real training references only.
Keep the new real test photographs out of generator inputs and
prompt development. Predeclare candidate IDs, category quotas, acceptance rules
and a deterministic selection order, with detector scores hidden during image
selection. Use the saved baseline for annotation proposals after selection;
its confidence or failure must not decide collection membership.

Generate one pool of 150 candidates using
[the full Mac batch](flux2-klein-mac.md#generate-the-occlusion-experiment-collection).
Select and freeze 55, then add 45 from the same pool for the 100-image set.
Review actual occlusion, body parts, poses, backgrounds, clutter, distractors,
central and border placements, and target sizes. The pool allows rejection,
but does not guarantee enough valid images. Record shortages and failed
variations; do not lower the acceptance standard to fill the counts.

| Main condition | Candidates | Frozen 55 approved | Nested 100 approved |
| --- | ---: | ---: | ---: |
| Partial occlusion | 45 | 16 | 30 |
| Heavy occlusion | 45 | 16 | 30 |
| Multiple ducks | 30 | 11 | 20 |
| No duck | 15 | 6 | 10 |
| Ordinary | 15 | 6 | 10 |
| Total | 150 | 55 | 100 |

Review duck identity, scene validity and the intended difficulty. Annotate every accepted candidate, then review the labels before approving it into the hard-example collection. Record the source, generation settings, detector checkpoint, predictions, review decision and capture group. Keep related candidates in the same group and exclude rejected or unreviewed outputs from training.

Save a versioned collection with image, object and group counts. Its approved
synthetic images are the sole training-image source for SF55 and SF100. Freeze
the 55-image manifest before examining fine-tuned results. Keep all real
evaluation inputs and their annotations outside this training collection.

Generate a separate pool of 75 validation candidates and select 50 approved
images: 15 partial, 15 heavy, ten multi-duck, five no-duck and five ordinary.
Freeze the same validation images and labels before both training runs. Use
the [validation generation command](flux2-klein-mac.md#generate-separate-synthetic-validation-images)
with distinct source image IDs, scenes and seeds, and check for duplicates and
related scene groups across the two synthetic splits. Shared original real
capture groups remain a source of dependence; this validation measures generated
scenes, while real transfer is measured by the sealed test.

## Before a run

- [ ] Copy [`experiments/template`](../experiments/template/README.md) to a dated directory.
- [ ] Write one falsifiable question and planned decision.
- [ ] Replace every relevant `PENDING` field.
- [ ] Use exact dataset and checkpoint `:vN` artefacts, never only `:latest`.
- [ ] Record Git commit, Python and library versions, device and GPU details.
- [ ] Confirm 55- and 100-image synthetic training manifests, exact subset
      inclusion, a separate 50-image synthetic validation manifest and an
      isolated real test manifest.
- [ ] Confirm zero real photographs in either training pipeline.
- [ ] Confirm no hold-out test input or result is used.
- [ ] Diff SF55 and SF100 configurations and review every difference; starting
      weights and total update budgets must match.
- [ ] Define stopping, checkpoint-selection and failure-recovery rules before launch.

Follow [the synthetic fine-tuning commands](synthetic-finetuning.md) to prepare
training-only synthetic collections and a separate validation-only synthetic
collection, complete independent review and run `plan` before `train`. The
shared configuration is `configs/synthetic-finetune.yaml`. The existing
real/mixed continuation templates describe an earlier comparison; do not use
them for SF55 or SF100. The real-only baseline command remains separate.
Training commands being available does not mean either experiment has run.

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
| Starting B0 checkpoint bytes and fresh optimiser state | Synthetic image count: 55 or 100 |
| Optimiser and schedule | Training manifest: fixed 55-image subset or its 100-image superset |
| Total optimiser steps, sampling policy and effective batch size | Epochs and average exposure per image |
| Resolution and ordinary augmentation | Per-run checkpoints and loss histories |
| Evaluation code, thresholds and validation set | Expected explanatory notes |

Match total optimiser updates, rather than epochs. With uniform sampling and
the same processed sample count, each image in the 55-image set is seen more
often on average than each image in the 100-image set. Report actual epochs,
processed images and per-image exposure. An optional equal-epochs follow-up
gives the 100-image run more updates; predeclare and report it separately,
without replacing the primary matched-update comparison.
The primary `best.pt` checkpoints use the same synthetic-validation AP50-95 selection
rule. Both runs complete 200 updates, but best may come from an earlier epoch;
record its epoch and update count. Keep `last.pt` as the optional secondary
comparison of final 200-update states. Fix this distinction before test access.
Do not compensate for a disappointing run with unreported extra steps, different
test thresholds or a second look at test results.

## Result recording

Report estimates as measured, without inventing precision. Include image, object and group counts for each breakdown. For empty or very small conditions, report `not estimable` or a count warning rather than a misleading percentage. Keep aggregate W&B charts linked, but copy final tables and the decision into the committed experiment report.

The [comparison commands](synthetic-finetuning.md) evaluate B0, SF55 and SF100
on the same reviewed real test set and write predictions, JSON, CSV and a local
report. The publication command then consolidates these results and training
records in a CoreWeave/W&B Report. The current condition breakdowns use image
conditions, so they describe occluded scenes. Per-object occlusion recall needs
separate reviewed object-condition labels and evaluator support.

## Envisioned CI/CD retraining pipeline

The intended end product is a continuous integration and delivery (CI/CD) pipeline for reviewed hard examples. Its workflow is:

1. Queue low duck-confidence outputs and human- or annotation-confirmed missed ducks from eligible training inputs.
2. Ask a person to review candidate validity and annotate accepted examples.
3. Approve reviewed images and labels into the hard-example collection.
4. Version the approved synthetic training collection, preserving sources and groups. Original real references and new real evaluation images remain separate.
5. Trigger fine-tuning from a recorded checkpoint with saved training settings.
6. Validate the candidate checkpoint on the fixed synthetic validation set and log the dataset version, checkpoint, settings, metrics and failures.
7. Promote the candidate only if the predeclared validation and deployment checks pass. Keep the current checkpoint when they fail.

Human approval controls which examples enter training. Set the promotion checks before a retraining run, including aggregate detection metrics, occluded-scene results and false detections on negative photographs. Keep the held-out real test set sealed for final evaluation; its images and results must never feed the retraining queue or promotion decisions.

