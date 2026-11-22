# Run B0 and B1 diagnostics on a Mac

The diagnostic v1 release contains 80 photographs, 80 matching YOLO labels,
75 labelled instances and ten negatives. There are ten recorded groups, each
with shots 1 to 8. Amos confirmed checking all 80 annotations on 16 November
2026. The independent-review CSV remains pending; the original draft notes
are retained as history. Use `--allow-pending-review` for this explicitly
provisional independent-review status. It never approves training data.

The release removes GPS and camera metadata, retains orientation and copies
the compressed image data without recompression. Padding after the JPEG end
marker is removed. Decoded, oriented pixels and YOLO label bytes are verified
unchanged. `sourceImageSha256` maps released images to their original files.
The model is evaluated on the exact released image bytes.

## Set up and run B0

Use Python 3.11 on macOS. From an updated repository checkout:

```bash
git pull --ff-only
bash scripts/run_diagnostic_mac.sh setup
gh auth login
python3.11 scripts/download_diagnostic.py
bash scripts/run_diagnostic_mac.sh audit --allow-pending-review
bash scripts/run_diagnostic_mac.sh b0 --allow-pending-review
```

The repository is private. Install the GitHub CLI if needed and sign in with
an account that has access; the downloader uses its existing credential store.
Skip `gh auth login` if already signed in. Repository visibility is unchanged.
Skip the download if `data/diagnostic/v1` is already present. The downloader
checks the release ZIP's SHA-256 and refuses to overwrite an existing dataset.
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

Prepare one real-only dataset with **165 training and 50 validation images**.
Keep all original 55 images, labels, groups and roles. Complete independent
review of the training/validation dataset using its `reviews.csv`. It must
contain only `train` and `val`, with no diagnostic image or group overlap.
No B1 run is launched until these checks pass.

```bash
.venv-diagnostic/bin/wandb login
bash scripts/run_diagnostic_mac.sh b1 \
  --b1-data data/real-b1-215/data.yaml \
  --allow-pending-review
```

Use the actual prepared B1 path. `configs/b1.yaml` starts YOLO11n from the
generic pretrained `yolo11n.pt`, uses seed 42 and the original baseline
settings, and selects `best.pt` using the 50 real validation images. Training
logs to the existing W&B project. After training, the command evaluates both
B0 and B1 on the same diagnostic version, writes the paired report and updates
the report identified in `experiments/diagnostic-v1/report-reference.json`.
The report includes B1 settings, validation curves, checkpoint hashes,
category failures and paired improvements/regressions. It does not use the
sealed final test. B1 has not been trained by the present setup work.

CoreWeave W&B receives **aggregate metrics and training history only**.
Photographs, per-image predictions and annotation notes are retained locally
and in the separately published diagnostic evidence. `publication.json`
records remote results. Repeating publication with unchanged results returns
the saved receipt. An incomplete publication stops for inspection rather
than creating duplicate reports.

To train without network logging, add `--tracking offline` or
`--tracking disabled`; the report stays local. Publish later with the paths
printed by evaluation:

```bash
bash scripts/run_diagnostic_mac.sh report \
  --results outputs/diagnostic/<b0-run>/diagnostic.json \
            outputs/diagnostic/<b1-run>/diagnostic.json \
  --publish
```

If training succeeded but evaluation or publication failed, do not retrain:

```bash
bash scripts/run_diagnostic_mac.sh b0 --allow-pending-review
.venv-diagnostic/bin/python -m hide_duck.detection.diagnostic evaluate \
  --role B1 --b1-run outputs/b1/<completed-b1-run> --allow-pending-review
```

Then run the `report` command above. Report assembly refuses different
diagnostic fingerprints, review fingerprints or evaluation settings.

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
