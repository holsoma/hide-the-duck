# Repository guide

## Layout

| Path | Purpose | Commit to Git? |
| --- | --- | --- |
| `src/hide_duck/data/` | Manifest, split and dataset-format logic | Yes |
| `src/hide_duck/detection/` | Detector train, export and inference adapters | Yes |
| `src/hide_duck/generation/` | Offline generator adapters and provenance | Yes |
| `src/hide_duck/curation/` | Candidate scoring and review-record logic | Yes |
| `src/hide_duck/evaluation/` | Metrics, breakdowns and parity checks | Yes |
| `src/hide_duck/tracking/` | W&B run and artefact helpers | Yes |
| `configs/` | Reviewable YAML experiment configurations | Yes |
| `experiments/` | Question, config and result reports | Yes, except large outputs |
| `app/` | Comparison interface entry points and assets | Yes |
| `scripts/` | Thin task wrappers; reusable code remains in `src/` | Yes |
| `tests/` | Unit and integration tests using small fixtures | Yes |
| `requirements/` | Install groups; generated lock files may be added later | Yes |
| `docs/` | Project procedures and decisions | Yes |
| `checkpoints/baseline-20261006.pt`, `checkpoints/README.md` | Saved baseline and its source and checksum | Yes |
| `data/`, `outputs/`, other `checkpoints/` files, `artifacts/`, `wandb/` | Local or downloaded material | No |

The package is installable from `src/` so tests use the installed package rather than importing accidental root files.

## Naming conventions

- Python modules and functions: `lower_snake_case`.
- Classes: `UpperCamelCase`.
- Experiment directory: `YYYY-MM-DD-short-question`.
- Run name: `<stage>-<data-version>-<seed>-<short-note>`, for example `hardft-realv3-synv2-s42-ratio1to1`.
- Dataset artefact: `duck-real`, `duck-synthetic-candidates` or `duck-synthetic-curated`, with immutable `vN` references in reports.
- Checkpoint artefact: `<architecture>-<stage>-<dataset-version>-s<seed>`.
- Image ID: stable opaque ID, not a class label or split name.
- Capture group: `session-YYYYMMDD-location-sequence`, with personal or sensitive details excluded.

Do not rename source images after annotation without updating a manifest and checksum. Do not encode `train`, `val` or `test` into permanent image IDs because whole groups may be reassigned before the first freeze.

## Git versus artefact storage

Commit code, small configurations, schemas, split manifests, aggregate result tables, documentation and tiny synthetic test fixtures. Use W&B artefacts or approved object storage for photographs, annotations at scale, generated candidates, checkpoints, exported models and prediction bundles.

The saved local detector checkpoint `checkpoints/baseline-20261006.pt` is a tracked
exception, with its source and checksum in `checkpoints/README.md`. Other
checkpoints remain ignored.

Before each commit:

```powershell
git status --short
git check-ignore -v data outputs checkpoints wandb
```

Never use Git LFS by accident as a substitute for the agreed artefact store. Never commit `.env`, API keys, signed URLs, faces or location metadata that the collection consent does not cover.

## Adding a new class

1. Define its inclusion and bounding-box rules in the [data guide](data-guide.md).
2. Update class IDs through one versioned dataset schema, not scattered code constants.
3. Re-review negatives that may now contain the new class.
4. Create new dataset and checkpoint artefact versions.
5. Report per-class and aggregate metrics. Old duck-only results remain tied to their original schema.

