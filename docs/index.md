# Documentation index

Use this page to find the next task. Project-wide status stays in the [README](../README.md).

Start with the [current occluded-duck experiment protocol](occlusion-experiment.md).
It supersedes the comparison design in the earlier completion, weekly and project
plans. The [local documentation site](../app/README.md) presents the project goal
and the raw-image, annotation and baseline stages.

The site's [research phases](research-phases.md) describe B0, fine-tuning on 55
approved synthetic images (SF55), fine-tuning on 100 (SF100), real
evaluation and the intended retraining pipeline without deadlines. Both
fine-tuning runs start independently from B0; the 55 images stay fixed within
the 100-image collection.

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
one pool of 150 candidates covering varied occlusion, body parts, poses,
scenes, clutter, distractors, central and border placements, and five target
sizes. Review and freeze 55 images, labels and groups, then add 45 from the
same pool for the 100-image collection. The default `--stage full` is a dry run; only
`--run` starts generation, and it requires an Apple Silicon Mac. Generating
150 candidates does not guarantee 100 suitable images.

1. For the real-only baseline, follow the [working Apple Silicon commands](baseline.md).
2. Use the [synthetic fine-tuning guide](synthetic-finetuning.md) to prepare single-split datasets, complete reviews, audit the plan and run SF55 and SF100 independently from B0. The [experiment procedure](experiments.md) defines the comparison.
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
- Compare B0 with SF55 and SF100, each fine-tuned independently from the saved baseline. Keep the 55 approved synthetic images fixed within the 100-image collection. Use the same 50 approved synthetic validation images for both runs and reserve new real photographs for the sealed test. Follow [the complete commands](synthetic-finetuning.md) to generate validation candidates, train, compare and publish the final CoreWeave/W&B report.
- For the current comparison, select synthetic candidates using predeclared condition quotas, validity criteria and a fixed order, without detector scores. Use baseline-assisted annotation only after selection.
- A later retraining workflow may queue low-confidence predictions and human- or annotation-confirmed missed ducks for review. This proposed queue does not select the current SF55 or SF100 collections. Only approved, training-eligible inputs could enter that later retraining workflow.
- Finish assessed dataset, training, deployment and interface work before connecting the intended CI/CD retraining pipeline. Record implementation status accurately; optional architectures, repeated seeds, adaptive generation and paper work remain later work.
