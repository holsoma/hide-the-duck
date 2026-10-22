# Documentation index

Use this page to find the next task. Project-wide status stays in the [README](../README.md).

Start with the [current occluded-duck experiment protocol](occlusion-experiment.md).
It supersedes the comparison design in the earlier completion, weekly and project
plans. The [local documentation site](../app/README.md) presents the project goal
and the raw-image, annotation and baseline stages.

The site's [research phases](research-phases.md) describe B0, synthetic-only
fine-tuning (SF), synthetic-only training from random weights (S0), real evaluation
and the intended retraining pipeline without deadlines.

## Join or set up the project

1. Follow [setup](setup.md).
2. Read the [repository guide](repository-guide.md).
3. Check responsibilities and open decisions in the [project plan](project-plan.md).

## Work with data

- Collect, annotate, review and version data: [data guide](data-guide.md)
- Store selected, reviewed and annotated synthetic inputs in the hard-example collection: [project plan](project-plan.md)
- Understand when validation and hold-out test data may be used: [evaluation](evaluation.md)
- Log exact dataset versions: [W&B](wandb.md)

## Run an experiment

Generate the offline synthetic collection with the
[FLUX.2 Mac batch workflow](flux2-klein-mac.md#generate-the-occlusion-experiment-collection):
30 pilot candidates, then 270 more, aiming for about 200 approved images.

1. For the real-only baseline, follow the [working Apple Silicon commands](baseline.md).
2. Use the [experiment procedure](experiments.md) for later controlled comparisons.
3. Copy the [`experiments/template`](../experiments/template/README.md).
4. Track inputs, runs and checkpoints using [W&B conventions](wandb.md).
5. Report metrics using the [evaluation protocol](evaluation.md).

## Build or deliver a system

- Earlier two-person tasks, check-in targets and fallback actions: [completion plan](completion-plan.md)
- Earlier eight-week schedule for reference: [weekly plan](weekly-plan.md)
- Week 1 decisions and feasibility evidence: [Week 1 feasibility record](week1-feasibility.md)
- Mac generator setup: [LlamaGen on Apple Silicon](llamagen-mac.md)
- Local interface, optimisation and cloud stages: [deployment](deployment.md)
- Intended semi-automatic CI/CD retraining pipeline, from human review to checkpoint promotion: [project plan](project-plan.md#intended-retraining-pipeline)
- Evidence supporting the project rationale: [related work](related-work.md)

## Scope guardrails

- Bounding boxes only. Do not add segmentation work.
- Generate candidates offline, never inside an inference request.
- Keep the real hold-out test set out of training, generation inputs, candidate selection and tuning.
- Compare the saved baseline B0 with SF and S0, trained on the identical approved synthetic-only collection. Keep new real photographs in validation and sealed test only.
- Queue low-confidence predictions and human- or annotation-confirmed missed ducks for human review. Only approved, training-eligible inputs can enter retraining.
- Finish assessed dataset, training, deployment and interface work before connecting the intended CI/CD retraining pipeline. Record implementation status accurately; optional architectures, repeated seeds, adaptive generation and paper work remain later work.
