# Documentation index

Use this page to find the next task. Project-wide status stays in the [README](../README.md).

## Join or set up the project

1. Follow [setup](setup.md).
2. Read the [repository guide](repository-guide.md).
3. Check responsibilities and open decisions in the [project plan](project-plan.md).

## Work with data

- Collect, annotate, review and version data: [data guide](data-guide.md)
- Understand when validation and hold-out test data may be used: [evaluation](evaluation.md)
- Log exact dataset versions: [W&B](wandb.md)

## Run an experiment

1. Use the [experiment procedure](experiments.md).
2. Copy the [`experiments/template`](../experiments/template/README.md).
3. Track inputs, runs and checkpoints using [W&B conventions](wandb.md).
4. Report metrics using the [evaluation protocol](evaluation.md).

## Build or deliver a system

- Eight-week tasks and fallback actions: [weekly plan](weekly-plan.md)
- Week 1 decisions and feasibility evidence: [Week 1 feasibility record](week1-feasibility.md)
- Mac generator setup: [LlamaGen on Apple Silicon](llamagen-mac.md)
- FLUX.2 reference-image generation on Mac: [Klein 4B with MLX](flux2-klein-mac.md)
- Local interface, optimisation and cloud stages: [deployment](deployment.md)
- Evidence supporting the project rationale: [related work](related-work.md)

## Scope guardrails

- Bounding boxes only. Do not add segmentation work.
- Generate candidates offline, never inside an inference request.
- Keep the real hold-out test set out of training, generation inputs, candidate selection and tuning.
- Finish assessed dataset, training, deployment and interface work before optional architectures, repeated seeds, adaptive generation, paper work or CI/CD.
