# B1 labelled data v1

The new batch contains 120 labelled images across 15 setups. The two requested
box corrections are included in CG25 table shot 7 and CG15 carpark shot 7.

| Asset | Contents |
| --- | --- |
| `b1-real-v1.zip` | Complete B1 dataset with 111 real training photos and 50 real validation photos, YOLO labels, pixel coordinates and review records |
| `synthetic-reference-14.zip` | The 14 labelled synthetic images from the upload, with their original names, source hashes, pixel boxes and YOLO labels |
| `release.json` | SHA-256 checksums for both archives, dataset and review fingerprints, diagnostic fingerprint and per-group counts |

The pilot contributes its original 45 training and 10 validation photos.
The new collection contributes 66 real training photos from ten setups and
40 real validation photos from five setups. CG15 belongs to training as the
reviewer confirmed. The real dataset includes all the files the trainer reads.
New photographs retain their oriented pixels and source hashes after camera
metadata removal. The synthetic reference is stored separately.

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
