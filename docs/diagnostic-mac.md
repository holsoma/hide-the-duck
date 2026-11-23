# Run B0 and B1 diagnostics on a Mac

Diagnostic v2 contains 80 images, 75 labelled instances and ten duck-free controls.
The seven approved Library 1 edits are full-resolution PNGs. Their records identify the
original capture and v1 image hashes. Shot 8 and the other 72 photographs retain their v1
bytes. All 80 YOLO labels retain their v1 bytes. Amos checked the original annotations
on 16 November 2026. Independent review is pending. Use `--allow-pending-review`
to run the diagnostic evaluation on these provisional labels.

## Set up and run B0

Use Python 3.11 on macOS. From an updated repository checkout:

```bash
git pull --ff-only
bash scripts/run_diagnostic_mac.sh setup
python3.11 scripts/download_diagnostic.py
bash scripts/run_diagnostic_mac.sh audit --allow-pending-review
bash scripts/run_diagnostic_mac.sh b0 --allow-pending-review
```

The script uses the local release ZIP if present. Otherwise it downloads from the
private GitHub release using GitHub CLI. Sign in with `gh auth login` using an
account with repository access. To use a supplied copy, pass
`--archive /path/to/diagnostic-80-v2.zip`.
Skip extraction if `data/diagnostic/v2` already exists. The script checks the
ZIP against the SHA-256 in the repository before extracting it.
The original 55-image dataset and B0 checkpoint are already tracked in the
repository. The audit checks the frozen files, labels, 80/10 counts, shot
coverage, categories and overlap with B0 training and validation.

The wrapper uses `.venv-diagnostic`, separate from FLUX/MLX. Device `auto`
selects Apple Silicon MPS when available and CPU otherwise. Add `--device cpu`
to use CPU explicitly. Each invocation creates a new directory under
`outputs/diagnostic`; existing results are retained. The path to the latest
completed B0 result is in `outputs/diagnostic/latest-b0.json`.

The result directory contains `diagnostic.json`, `predictions.json`,
`per-image.csv`, all 80 annotation/prediction overlays, native AP plots,
the environment snapshot and `report/report.html`. Zero-area predictions
clipped to image edges are excluded and counted. Native AP evaluation uses
separate working copies and rejects the result if any image or label changes.

Open `report/report.html` to inspect successes and failures. Ground truth uses dotted cyan boxes. Solid orange boxes show predictions at confidence 0.25 or above.
The report gives primary-category, visibility, tag and recorded-group counts.
Categories describe images, not per-object conditions. AP uses a confidence
sweep. Fixed counts use confidence 0.25 and one-to-one matching at IoU 0.50.
This confidence is the existing detector default, not a threshold selected
on these diagnostics. Select the eventual operating threshold on real
validation and rerun both models if it changes.

## Train B1 and update the report

The release contains **125 training photos and 50 validation photos** in one ZIP.
The 55 pilot photos keep their original labels and assignments. The new batch adds
80 training photos from ten setups and 40 validation photos from five setups.
All eight CG15 carpark photos belong to training. The contributor confirmed that
14 training images are lightly edited photographs. Each carries an
`imageOrigin` value of `edited-photograph` in the annotations.
The [release manifest](../experiments/b1-labelled-v1/release.json) records the
archive checksum and the number of new photos per group.

From the repository on the Mac, use Python 3.11 and GitHub CLI with access to the
private repository. Sign in to W&B with an account that can edit the existing report.

```bash
git pull --ff-only origin main
gh auth status || gh auth login
bash scripts/run_diagnostic_mac.sh setup
.venv-diagnostic/bin/wandb login --verify
bash scripts/run_diagnostic_mac.sh b1-release
```

`b1-release` installs missing datasets from their GitHub releases and checks the
training images, labels, reviews and diagnostic fingerprint before training.
It accepts the recorded pending status of the diagnostic annotations. Every B1
training and validation photo must pass the separate review check.
`configs/b1.yaml` starts YOLO11n from the
generic pretrained `yolo11n.pt`, uses seed 42 and the original baseline
settings, and selects `best.pt` using the 50 real validation images. Training
logs to the existing W&B project. After training, the command evaluates both
B0 and B1 on the same diagnostic version, writes the paired report and updates
the report identified in `experiments/diagnostic-v2/report-reference.json`.
The report includes B1 settings, validation curves, checkpoint hashes,
category failures and paired improvements/regressions. It does not use the
sealed final test. The trained weights are under `outputs/b1/<run>/train/weights/best.pt`.
The paired local report is `outputs/diagnostic/report/report.html`.

CoreWeave W&B receives **aggregate metrics and training history only**.
Photographs, per-image predictions and annotation notes are retained locally
and in the separately published diagnostic evidence. `publication.json`
records remote results. Repeating a successful publication returns its receipt.
If W&B cannot start online tracking, B1 continues locally and attempts
publication after both diagnostic evaluations. If W&B also fails to open
the publication run, the terminal prints the path to the paired report.
The next publication attempt uses the saved run ID. A failure partway
through uploading an active run still requires inspection of its receipt.

To train without network logging, add `--tracking offline` or
`--tracking disabled`. To publish a completed paired report after restoring
access to `monkeyyey-singapore-institute-of-technology/hide-the-duck`, run:

```bash
.venv-diagnostic/bin/wandb login --verify
bash scripts/run_diagnostic_mac.sh report --publish
```

If training succeeded and diagnostic evaluation stopped, use the saved checkpoint:

```bash
bash scripts/run_diagnostic_mac.sh b0 --allow-pending-review
.venv-diagnostic/bin/python -m hide_duck.detection.diagnostic evaluate \
  --role B1 --b1-run outputs/b1/<completed-b1-run> --allow-pending-review
```

Build the paired report from those two completed evaluations with
`report --results <b0-result>/diagnostic.json <b1-result>/diagnostic.json --publish`.
Report assembly checks that both evaluations used the same diagnostic data,
reviews and settings.

## Update the website after B1

```bash
.venv-diagnostic/bin/python app/export_diagnostic.py \
  --results outputs/diagnostic/<b0-run>/diagnostic.json \
            outputs/diagnostic/<b1-run>/diagnostic.json \
  --report-url '<published report URL>'
python3.11 app/export_site.py
```

Commit the generated `app/site/diagnostic.html` and
`app/site/assets/diagnostic/` changes. The existing Pages workflow publishes
them when pushed to `main`. Preserve the earlier B0-only release and publish
new dataset versions for changed annotations or group assignments.

## Interpretation limits

The notes document shared café setups across group IDs, some uncertain
visible fragments, changes of scene within groups and one requested mirror
reflection label. The original annotator has now checked these labels; this
does not make the capture groups independent or make categories controlled
experiments. Report ten recorded groups, not ten verified independent setups.
Keep all successes and failures. Diagnostic results guide development and
do not substitute for the separate final test.
