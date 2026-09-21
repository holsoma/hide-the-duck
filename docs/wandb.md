# W&B conventions

W&B is the run and large-artefact record. Git remains the record for code, configurations and concise result reports.

## Project and run names

Set `WANDB_ENTITY` and `WANDB_PROJECT` in `.env`; authenticate developers with `wandb login`. Run names use:

```text
<stage>-<real-version>-<synthetic-version-or-none>-s<seed>-<note>
```

Example: `hardft-realv3-synv2-s42-ratio1to1`. Use tags for `baseline`, `real-only`, `curated-synthetic`, model family and deployment target.

## Required run metadata

- Git commit and dirty-tree flag
- Full resolved YAML configuration
- Run role and seed
- Detector architecture and exact starting checkpoint artefact
- Exact real and synthetic dataset artefact versions
- Split-manifest checksum
- Optimiser, schedule, optimiser steps, effective batch, resolution and augmentation
- Real-to-synthetic sampling ratio
- Python, PyTorch, detector library and CUDA versions
- GPU/CPU identity and active device
- Resume source and reason, if any
- Validation checkpoint-selection rule

Do not put secrets, personal image metadata or local absolute user directories in logged configuration.

## Artefacts

| Type | Suggested name | Contents |
| --- | --- | --- |
| Real dataset | `duck-real:vN` | Images/references, labels, groups, split manifest, checksums, review log |
| Candidate data | `duck-synthetic-candidates:vN` | Generated images/references and complete provenance |
| Curated data | `duck-synthetic-curated:vN` | Accepted images, labels, conditions and decisions |
| Checkpoint | `<model>-<stage>-<data>-s<seed>:vN` | Weights, model config, class schema and export metadata |
| Evaluation | `<model>-<split>-predictions:vN` | Predictions, metrics, condition table and code commit |

Use an explicit `entity/project/name:vN` in final configurations. Aliases such as `latest`, `candidate` or `best` are convenient pointers, not reproducible identities. W&B documents `wandb artifact get entity/project/name:vN` and checksum verification through the artefact API.

## Checkpoint recovery

1. Log a recoverable checkpoint at an agreed interval and at graceful termination.
2. Record optimiser, scheduler, scaler, epoch/step and random-number state where the detector framework supports them.
3. Resume into the same W&B run only when it is a continuation of the interrupted execution and metadata remains coherent.
4. Create a new run when configuration or data changes, and link the source checkpoint as an input artefact.
5. After resuming, verify the global step, learning rate and input artefact versions before consuming more compute.
6. Note lost steps or non-restored state in the experiment report.

Planned retrieval command after real artefacts exist:

```powershell
wandb artifact get ENTITY/PROJECT/duck-real:v3 --root artifacts/duck-real-v3
```

Do not execute placeholders literally. For lineage-aware code, prefer `run.use_artifact("entity/project/name:vN")`; W&B records it as a run input.

Sources: [W&B login reference](https://docs.wandb.ai/ref/cli/wandb-login/), [download and use artefacts](https://docs.wandb.ai/models/artifacts/download-and-use-an-artifact), and [`wandb artifact get`](https://docs.wandb.ai/models/ref/cli/wandb-artifact/wandb-artifact-get).

