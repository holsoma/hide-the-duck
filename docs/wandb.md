# W&B conventions

For the current B0/B1 diagnostic workflow, use the
[Mac diagnostic instructions](diagnostic-mac.md). The runner records aggregate
diagnostic errors and B1 real-validation training curves in the project's
CoreWeave W&B report. The SF55/SF100 instructions below are historical.

W&B is the run and large-artefact record. Git remains the record for code, configurations and concise result reports.

## Synthetic comparison and final CoreWeave report

The current comparison keeps B0 unchanged and trains SF55 and SF100 independently
from the exact B0 checkpoint on nested synthetic collections of 55 and 100
images. Both use the same 50 approved synthetic validation images. New real
photographs are reserved for the sealed final test.

Enable `--tracking online --wandb-project hide-the-duck` on both fine-tuning
commands to retain training curves and checkpoints in W&B. Their records
include validation source kind and count, baseline and dataset fingerprints,
matched optimiser-update budgets and image sampling exposure. See the
[complete training commands](synthetic-finetuning.md).

After the final comparison has produced its local `comparison.json`, use the
guide's `python -m hide_duck.detection.compare publish` command to consolidate
B0, SF55 and SF100 in one CoreWeave/W&B Report. Install the optional reports
dependency and use an authenticated W&B account for the chosen project. The
report should contain the experiment design, training and validation records,
real-test metrics and condition counts, exact checkpoint hashes, failures and
limitations. Current condition results describe scenes; they do not establish
per-object occlusion recall without separate labels and evaluator support.

The publication command uses saved comparison results and does not repeat
test inference. Keep the local JSON, CSV, predictions and report even if cloud
publication fails. A new online report cannot contain final results before the
training and real-test comparison have completed.

## Baseline tracking commands

The baseline supports W&B as an optional integration. Local logging remains the
default. From an activated Python environment:

```bash
python -m pip install -e '.[baseline,tracking]'
wandb login
python -m hide_duck.detection.baseline train \
  --data data/real-pilot-55/data.yaml \
  --device mps --epochs 50 --batch 4 \
  --tracking online --wandb-project hide-the-duck
```

The same tracking flags work with the baseline `validate` command. The run
records losses, learning rates and detection metrics after each completed epoch.
The final best-checkpoint validation has separate `best_validation/*` summary
metrics. Repeated callbacks during the trainer's best-model evaluation do not
create extra training epochs.

At completion or graceful failure, the integration logs available checkpoints,
`results.csv`, confusion matrices and metric curves as versioned artefacts.
The run also contains a report with the configuration, software versions, hardware,
Git commit and dataset/review fingerprints. This report omits local directories,
raw review rows and arbitrary error messages. Original photographs, annotated
batch previews and the complete source dataset are not uploaded automatically.

The model collection name includes the architecture, dataset fingerprint and
seed. An alias `run-<id>` identifies the producing run; the local `run.json`
records the exact `entity/project/name:vN` when online version lookup succeeds.
The uploaded `best.pt` was selected using validation performance within that run.
No cross-run ranking is inferred from its filename.

Set `--wandb-entity` to choose a workspace. Command flags take precedence over
`WANDB_PROJECT` and `WANDB_ENTITY` in the shell or `.env`, followed by YAML settings.
The default project is `hide-the-duck`. Without an entity setting, W&B uses its
authenticated default workspace. Do not paste an API key into a command or Git.

For offline recording, replace `--tracking online` with `--tracking offline`.
After training, read `tracking.sync_directory` in the run's `run.json`, then run:

```bash
wandb sync "PATH_FROM_TRACKING_SYNC_DIRECTORY"
```

Replace the quoted placeholder with the recorded directory. Offline mode needs
no login until synchronisation. A cloud URL and artefact versions become
available after sync; the local offline report does not claim an uploaded version.

If W&B cannot initialise, the runner stops before training and retains its local
failure record. Errors during metric or output logging appear in
`run.json` under `tracking.errors`; a completed detector run retains its local
checkpoints. Check W&B's sync state before relying on a cloud copy.

Checkpoints upload at completion or graceful termination, rather than at every
epoch. Hard process termination can leave the newest checkpoint only on the Mac.
The baseline wrapper does not resume optimiser state. Dataset fingerprints
identify this pilot's inputs; uploading complete datasets as versioned input
artefacts remains separate work.

Verification on 7 October 2026: 152 Python tests and the scoped lint checks passed.
A real one-epoch CUDA training run at 128 px with W&B SDK 0.30.0 verified offline
metric records, checkpoints, report and plot artefacts. This checks the integration;
it does not measure a useful detector baseline. Online uploads require the user's
Mac login and have not been tested against their W&B workspace.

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

