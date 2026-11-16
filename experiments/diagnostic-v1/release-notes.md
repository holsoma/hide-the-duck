# Diagnostic v1: 80 annotated real photographs

The first diagnostic collection contains 80 distinct photographs and 80
matching YOLO label files across ten recorded capture groups, with eight
shots in each group. It contains 75 labelled instances and ten negative
images. One of the labelled instances is an explicitly requested mirror
reflection exception.

Amos confirmed checking all 80 annotations on 16 November 2026. Independent
review is still pending. The release retains the original annotation notes,
including their historical draft status, and includes a separate review
attestation. Group IDs have complete shot coverage, but the notes document
shared setups, so ten IDs do not establish ten independent physical scenes.

The dataset ZIP contains the portable `v1/data.yaml`, original-sized images,
YOLO labels, pixel-coordinate boxes, categories, condition tags, group IDs,
original filenames, source hashes, review CSV and inventory. GPS and camera
metadata have been removed. Orientation and compressed image data are
preserved; decoded pixels and label bytes are verified unchanged. Trailing
JPEG padding is removed to prevent the native evaluator from rewriting files.

The B0 report ZIP contains all 80 prediction overlays, saved predictions,
per-image error counts, aggregate metrics and an HTML report. B0 uses the
preserved `baseline-20261006.pt` checkpoint. At confidence 0.25 and matching
IoU 0.50, it detects 44 of 75 instances, misses 31, produces five false boxes
and has false detections on three of ten negative images. AP50 is 82.8% and
AP50-95 is 58.0%. Small targets (8/10 missed), head occlusion (7/10) and body
occlusion (6/10) have the largest gaps; ordinary scenes have 19/20 detections.

These are development diagnostics, not a sealed final test. B1 has not yet
been trained. The Mac runner trains B1 only after checking the reviewed
165-image real training and 50-image real validation collection, evaluates
B0 and B1 on this same diagnostic version, and updates the CoreWeave W&B
report with aggregate results and training history.

- [Website results and image gallery](https://holsoma.github.io/hide-the-duck/diagnostic.html)
- [Mac setup and B1 instructions](https://github.com/holsoma/hide-the-duck/blob/main/docs/diagnostic-mac.md)
- [CoreWeave W&B report](https://wandb.ai/monkeyyey-singapore-institute-of-technology/hide-the-duck/reports/Hide-the-Duck:-B0-and-B1-diagnostic-failures--VmlldzoxODMxNjczNA==)

Dataset fingerprint:
`2cc4100107f6dc62bcbc28e235743697f416e04cac874ab25688b0acf7aab7ca`.
Verify the dataset ZIP using `SHA256SUMS.txt`. Extract it into
`data/diagnostic/`, or use the latest `main` checkout and run
`python3.11 scripts/download_diagnostic.py`. The repository is private:
install GitHub CLI and use `gh auth login` with repository access first.
