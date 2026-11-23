# B1 labelled data v1

The new batch contains 120 labelled images across 15 setups. The two requested
box corrections are included in CG25 table shot 7 and CG15 carpark shot 7.

| Asset | Contents |
| --- | --- |
| `b1-labelled-175-v1.zip` | All 175 photographs, YOLO labels, pixel coordinates, split assignments and review records |
| `release.json` | Archive SHA-256, dataset and review fingerprints, diagnostic fingerprint and per-group counts |

The pilot contributes its original 45 training and 10 validation photos.
The new collection contributes 80 training photos from ten setups and 40
validation photos from five setups, giving 125 training and 50 validation
photos in total. CG15 belongs to training. The contributor confirmed that
14 uploads with legacy “SYNTHETIC” filenames are lightly edited real photographs.
They are included in training and marked `imageOrigin: edited-photograph`.
Source hashes identify the uploaded files. Metadata removal preserves the
oriented pixels and bounding boxes.

On macOS, sign in with GitHub CLI and W&B, then run the following commands
from the repository.

```bash
git pull --ff-only origin main
bash scripts/run_diagnostic_mac.sh setup
.venv-diagnostic/bin/wandb login
bash scripts/run_diagnostic_mac.sh b1-release
```

The runner installs both datasets, verifies them, trains B1 and selects its
checkpoint using the 50 real validation photos. It evaluates the saved pilot
and B1 on all 80 diagnostic v2 images, writes the paired local report and
updates the existing CoreWeave W&B diagnostic report. See the
[Mac guide](https://github.com/holsoma/hide-the-duck/blob/main/docs/diagnostic-mac.md#train-b1-and-update-the-report).
