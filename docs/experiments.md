# Experiment procedure

## Required comparisons

| Run | Start | Training data | Purpose |
| --- | --- | --- | --- |
| Baseline | Exact pretrained checkpoint | Real train split with ordinary augmentation | Establish detector and expose validation weaknesses |
| Real-only continuation | Exact baseline checkpoint | Real train split | Control for extra optimisation |
| Hard-example continuation | Same baseline checkpoint | Real train plus curated synthetic hard examples | Test the intervention |
| Random-valid synthetic, optional | Same baseline checkpoint | Real plus equal count of randomly selected valid synthetic examples | Separate curation value from extra synthetic volume |

The two required continuation runs must match optimiser steps, starting checkpoint, optimiser, learning-rate schedule, batch size, input resolution and ordinary augmentation. Record the real-to-synthetic sampling ratio. If memory forces gradient accumulation, match effective batch size and steps.

Start with seed 42. Repeat key comparisons only after dataset, interface, deployments and final protocol are secure. A single seed cannot establish stability, so state that limitation.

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

Validate the current scaffold with this working command:

```powershell
hide-duck-config configs/continuation-hard.yaml
```

Detector train commands remain **planned** until the architecture and dataset adapter are implemented. When added, commands must take one YAML path and use `hide_duck.config.load_config()` so `.env` handling is explicit.

## During and after a run

Track step-level losses and learning rate, validation metrics at a fixed interval, wall time, processed samples, effective batch size and recovery events. Log checkpoints as artefacts, not Git files.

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
| Optimiser steps and effective batch size | Synthetic curation strategy in optional control |
| Resolution and ordinary augmentation | Run name and descriptive tags |
| Evaluation code, thresholds and validation set | Expected explanatory notes |

Do not compensate for a disappointing hard-example run with extra steps, different thresholds or a second look at test results. Such a run is a new exploratory experiment and cannot replace the controlled comparison.

## Result recording

Report estimates as measured, without inventing precision. Include image, object and group counts for each breakdown. For empty or very small conditions, report `not estimable` or a count warning rather than a misleading percentage. Keep aggregate W&B charts linked, but copy final tables and the decision into the committed experiment report.

