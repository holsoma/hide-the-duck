# Local project documentation

## Current website direction

The homepage explains diagnostic-led retraining with human review and a rendered
SVG sequence diagram. `collection-plan.html` contains exact collection targets,
shot lists and a published overview of team progress, supporting evidence and
next steps. Update the progress section with the website as project evidence
becomes available.

The original baseline, training gallery and LlamaGen/SDXL/FLUX.2 evidence remain
on the homepage. SF55/SF100 is labelled historical. B1, the 40-image comparison
and automatic operation remain planned. The annotator adds a separate diagnostic
role and ordinary/lighting/head/body/multiple-duck scene tags, preserving existing
backups and keeping diagnostic paths outside train/val/test. The Python dataset
importer supports explicit `--required-splits diagnostic` preparation and audit.

See [current workflow](../docs/diagnostic-workflow.md),
[collection plan](../docs/collection-plan.md) and
[evaluation](../docs/evaluation.md). The older instructions below remain relevant
to the original recorded tools and evidence, except superseded experiment counts.

Run from the repository root with Python 3.10 or newer:

```powershell
python app/serve.py --port 8000
```

Open <http://127.0.0.1:8000>. Stop the server with Ctrl+C. The server uses the Python
standard library and binds to `127.0.0.1` by default. No frontend build, model download
or training run is required.

The page documents collection, annotation, baseline training, synthetic curation and
the planned evaluation. Its evidence viewer displays files already present in the
checkout. The existing YOLO smoke test is a recorded run of a generic detector. It is
not a trained rubber-duck baseline and its detections are not duck accuracy results.
Live inference is available locally when a trained single-class duck checkpoint
is supplied. Documentation mode does not load a model.

The generator gallery includes the five recorded LlamaGen 256 px candidates, two
five-image LlamaGen 512 px prompt batches and two five-image SDXL retries. The
original SDXL directory has an incomplete manifest and no candidate images. New
candidates remain unreviewed. Prompts, seeds and settings describe the recorded
requests; they do not establish that an output contains its intended hard case.
See [generator evidence](../docs/generator-evidence.md) for batch identity, inspected
files and review limits.

The page includes a browser-only JPEG/PNG preview, a draft bounding-box editor and
YOLO label download. Uploaded files stay in the browser. Labels use class `0`
(`duck`) and still require review before training. The sample box is an illustrative
draft, not a reviewed dataset annotation. Candidate filters, source-document views,
research phases and light/dark themes work without frontend dependencies.

The separate [`annotator.html`](site/annotator.html) page provides a browser-only
batch workspace: multi-file import,
multiple duck boxes, coordinate editing, explicit negatives, exclusions, condition
tags and capture-group split assignment. IndexedDB saves photographs and labels
locally. Project JSON exports all metadata for restoration against the same source
images; the YOLO ZIP includes only finished images and their matching label files.
Drafts and excluded images never become empty negative labels. Every exported
record has pending independent review. No shared or cloud annotation service is
implemented. See the [data guide](../docs/data-guide.md#browser-batch-annotation).

The annotator also provides one primary photo category, separate visibility and
additional tags, role-specific shot numbers, category/status filters and counts
against the new real-photo targets. Enable **New real collection** for each new
real capture group; older and synthetic groups are outside the plan by default.
Counts cover only the loaded batch, not shared team progress. Missing, duplicate,
unfinished and mismatched shots are listed for tracked groups. Version 1 backups
without the new fields still load without guessed categories. See the
[category and collection guide](../docs/data-guide.md#photo-categories-and-collection-tracking).

For **Baseline box suggestions**, run the local
server with `checkpoints/baseline-20261006.pt`. Choose **Check model**,
then **Suggest boxes for current image**. Review the proposals and choose **Add
selected suggestions** before editing boxes and drawing missed ducks. Existing
labels remain. A zero-detection result never confirms a negative, and adding
proposals does not mark an image labelled. Only the current image is sent to
the local server. Accepted suggestion history is retained in project and YOLO
export metadata. For the current experiment, select candidate images without
detector scores, using the predeclared quotas, validity criteria and fixed order.
Use model assistance only after selection. See [the assisted annotation instructions](../docs/data-guide.md#baseline-box-suggestions)
and [the occluded-duck experiment protocol](../docs/occlusion-experiment.md).

Each import of one or more files receives one unique, stable capture-group ID by
default. Choose an existing **Import capture group** for later photographs from
the same scene. Queue checkboxes, **Select all**, **Clear selection**,
**New group for selected**
and **Assign selected to existing group** let you regroup loaded photographs
without typing IDs. An image's **Capture group** dropdown can join it to an
existing group. **Dataset split** applies immediately to every loaded member
of the current group. Automatic IDs do not identify scenes: bursts, repeated
setups and clear/occluded pairs must be joined. Older blank groups receive IDs
by existing split, preserving previous split choices.

The shared **Annotator for all loaded images** field applies edits to all loaded
photographs and future imports. Its name is remembered after reloads and new
batches. Restoring a project preserves its saved per-image annotator names until
you edit the shared field. Independent review remains pending.

Image files remain byte-for-byte originals. The workspace supports at most 200
images / 250 MB, with 16 MB and 24 million pixels per image. Save project backups
and retain the originals; browser storage can be cleared. Localhost and Pages
have separate storage, so transferring a project requires the original files and
project JSON. A training YAML is generated only with group assignments and both
training and validation images. The ZIP is uncompressed to avoid dependencies.

The training gallery and condition coverage matrix use
`app/site/assets/collection.json`. The gallery contains 36 reviewed training
photographs in a closely spaced, three-row grid that moves slowly as one unit.
The icon control and keyboard focus stop the movement; cursor hover does not.
Each column passes in eight seconds. Reduced
motion uses a static, scrollable grid. Its coverage counts come from the 55-image pilot
dataset: 45 training and 10 validation photographs, assembled from three annotation
imports of 30, 15 and 10 photographs. All 55 annotation reviews are approved.
The gallery examples also serve as detector presets. They demonstrate predictions
on known training images and do not measure accuracy on unseen photographs.

## Detector uploads and website presets

The trained baseline is included at `checkpoints/baseline-20261006.pt`. Install
the dependencies in the [Apple Silicon baseline guide](../docs/baseline.md),
then run from the repository root:

```bash
python app/serve.py --checkpoint checkpoints/baseline-20261006.pt --device auto
```

For a new training run, replace the checkpoint path with its saved
`outputs/baseline/<run>/train/weights/best.pt`.

Open [the Pages detector](https://holsoma.github.io/hide-the-duck/detector.html) and
select **Check connection**. The default local model address is
`http://127.0.0.1:8000`. The indicator distinguishes an unreachable server, a running
server without a checkpoint and a loaded duck checkpoint. Allow local network
access if your browser asks. If local access is blocked, open
[the local detector](http://127.0.0.1:8000/detector.html).

Choose a website preset or upload a JPEG/PNG, then select **Run detector**. The
browser sends the image directly to the local Python server. Model weights stay
on your computer; GitHub Pages hosts the interface and published images.
The result shows original and annotated photographs, duck boxes, confidence,
checkpoint identity and prediction settings, with PNG and JSON downloads.
Uploads are processed in memory and are not retained. The adapter rejects generic
COCO checkpoints. Use validation/demo photographs for new inputs and keep sealed
test images out of the demonstration during model development.

The local API allows the exact Pages origin `https://holsoma.github.io`. For a
preview served on another origin, add its exact scheme, host and port:

```bash
python app/serve.py --checkpoint checkpoints/baseline-20261006.pt \
  --device auto --allowed-origin http://127.0.0.1:8080
```

Repeat `--allowed-origin` for additional previews. Origins have no path component;
wildcards and unapproved origins are rejected. Loopback Host checks remain active.

The prediction record separates preprocessing, model inference and postprocessing
from PNG rendering, total server processing and the browser's complete request.
Server total excludes checkpoint loading, queueing, response encoding and transfer.
The browser duration includes upload, server processing, response download and
JSON parsing. The first prediction may include model warm-up. Individual requests
are not a latency benchmark.

The server handles one prediction at a time and returns a retryable busy response
for concurrent uploads. It checks image type, a 16 MB byte limit and a 24 million
pixel limit. This is a local demonstration server, not a cloud production service.
Running without `--checkpoint` keeps the documentation/annotation site available.

## GitHub Pages publication from main

The published notebook is at [holsoma.github.io/hide-the-duck](https://holsoma.github.io/hide-the-duck/).
Its first publication on 6 October 2026 includes all 25 distinct generator candidates.
The 20 candidates from the uploaded 512 px and SDXL batches remain pending review.

Keep website source in `app/site/` and the public evidence files on `main`. The
[`pages.yml` workflow](../.github/workflows/pages.yml) runs the static exporter when
website files, public documentation or experiment files change on `main`. It uses
Python 3.11 and the standard library, with no model installation or training.
Pull requests to `main` run the same export check without uploading or deploying.

In repository **Settings > Pages**, select **GitHub Actions** as the build and
deployment source. The workflow uploads `outputs/pages` as a Pages artefact and
deploys it through the `github-pages` environment. The generated files are not
committed to a deployment branch. The former `gh-pages` branch is no longer used.
To repeat publication without a source change, run **Publish project website**
from the **Actions** tab with `main` selected.

Build a fresh static snapshot locally:

```powershell
python app/export_site.py
```

The command prints the release directory under `outputs/`. It packages the site,
available recorded sample images, the sanitised smoke report, five LlamaGen 256 px
candidates, twenty uploaded 512 px/SDXL candidates, sanitised generator metadata and
selected source documents. It omits private home paths from the
document copies and JPEG EXIF/XMP metadata from the sample images. It does not
include model weights, full datasets, private reference files, the internal timetable
or raw generator manifests. It copies only allowlisted candidate images and selected
metadata; it does not publish the generator output directories as directory listings.

The committed public evidence also supplies a complete export from a fresh
checkout. Local recorded runs can supply newer evidence when present; commit
the intended public assets before publishing an update. Keep generated preview
directories under `outputs/` out of Git.

Pages serves HTML, CSS, JavaScript and recorded evidence. Its detector page sends
predictions to the local Python server started with your checkpoint. Image preview
and annotation remain browser-only. Static
assets and source-document links support a project URL such as `/hide-the-duck/`.

## Served content

| Route | Source |
| --- | --- |
| `/` | `app/site/index.html` and static files inside `app/site/` |
| `/api/status` | File availability and explicit baseline/inference status |
| `/api/experiments` | Sanitised registry of the two 512 px batches, incomplete SDXL manifest and two SDXL retries |
| `/api/detector` | Local checkpoint connection and prediction settings, without private paths |
| `POST /api/predict` | JPEG/PNG bytes to an enabled local duck detector; PNG and JSON response |
| `OPTIONS /api/detector` and `OPTIONS /api/predict` | Preflight for allowed web origins, including local network access |
| `/detector.html` | Detector uploads, training-image presets and training results |
| `/annotator.html` | Separate browser-only batch annotation workspace |
| `/evidence/raw-image.jpg` | `data/samples/duck-smoke.jpg` |
| `/evidence/smoke-prediction.jpg` | `outputs/smoke/detector/prediction.jpg` |
| `/evidence/smoke-report.json` | Selected fields from `outputs/smoke/detector/report.json` |
| `/evidence/candidates/00.png` through `/evidence/candidates/04.png` | Committed LlamaGen feasibility candidates |
| `/evidence/generation/<batch>/manifest.json` | Sanitised metadata for an allowlisted uploaded generator batch |
| `/evidence/generation/<batch>/<candidate.png>` | Allowlisted PNG named by that batch's manifest |
| `/docs/data-guide.md` and other listed document names | Allowlisted Markdown files from `docs/` |
| `/docs/experiments/week1-llamagen-feasibility/results.md` | Allowlisted experiment report |
| `/docs/generator-evidence.md` | Uploaded batch inventory, reference comparison and review limits |
| `/docs/experiments/llamagen-512-feasibility/results.md` and `/docs/experiments/sdxl-image-conditioned-feasibility/results.md` | Updated generator trial evidence |

The status endpoint lists available document routes. Markdown is served as plain
text. Missing local evidence returns HTTP 404 and its availability is false in the
status response. The report omits the absolute input image path and unknown fields;
checkpoint paths are reduced to their filename. The server does not serve arbitrary
repository paths or directory listings.

The static snapshot stores the same sanitised batch registry in
`experiment-evidence.json` and copies the corresponding candidate images. Completed
512 px and SDXL retry records have pending review status. The empty original SDXL
manifest remains visible as incomplete evidence, rather than a successful batch.

## Detector and training results

Live detection is implemented. Start the server with the included duck checkpoint:

```bash
python app/serve.py --checkpoint checkpoints/baseline-20261006.pt --device auto
```

Open `detector.html` on Pages or locally. Select **Check connection**, then choose
an upload or preset and run the local detector. The same page includes the first
55-image baseline, its three annotation imports, YOLO11n architecture and
the [CoreWeave pilot training report](https://forge.coreweave.com/wandb/monkeyyey-singapore-institute-of-technology/hide-the-duck/reports/Hide-the-Duck-real-image-pilot-baseline--VmlldzoxODA3MTIzMg).
The report is embedded at full width with a height of 1024 px and contains the
training graphs. The completed 27-epoch baseline's validation metrics, training
curves, confusion matrix and
precision-recall curve are saved in the website assets alongside the dataset counts.

Export the completed run's public validation evidence from the training machine:

```bash
python app/export_training.py --run "outputs/baseline/<run>"
```

The command replaces `app/site/assets/training/summary.json` and copies selected
plots. It exports no weights or photographs. Reload the detector page and
open **Training results**. Commit the exported assets and merge them into `main`
to publish them through the Pages workflow. See [the baseline guide](../docs/baseline.md)
for the report embed flag and access requirements. The exporter keeps the configured
CoreWeave report by default. Another report can be previewed by pasting its URL
into the form. That preview changes only the current tab. The form and exporter
accept HTTPS W&B reports and CoreWeave reports under this project's entity and
project path.

Generation stays offline on the Mac using the restored
[FLUX.2 Klein 4B runner](../docs/flux2-klein-mac.md). It retains the previous
feasibility branch's pinned MFLUX/MLX workflow and separate `.venv-flux`
environment. Import selected generated PNGs into the annotation workspace for
baseline-assisted labels. Follow [the occlusion experiment](../docs/occlusion-experiment.md)
for B0, SF55 and SF100: both fine-tuning runs start independently from
the saved baseline, with the fixed 55 approved synthetic images retained within
the 100-image collection. No additional real images enter training; newly
collected real photographs supply the sealed final test only. Both runs share
the same 50 approved synthetic validation images.

The generation wrapper defaults to a dry-run `--stage full` plan for one pool
of 150 candidates. It combines varied occlusion, body parts, poses, scenes,
clutter, distractors, central and border placements, and five target sizes.
Review and freeze 55 images, labels and groups, then add 45 from the same pool
for the 100-image collection. The first 55 stay unchanged within the 100.
Generating 150 candidates does not guarantee 100 suitable images. Only
`--run` generates images, on an Apple Silicon Mac. Use
[the synthetic fine-tuning guide](../docs/synthetic-finetuning.md) for
single-split dataset preparation, independent-review audits, plan checks and
the separate SF55/SF100 training commands. No training result is claimed by
these instructions. A separate 75-candidate validation generation command
supports selection of the shared 50-image set. The same guide covers the final
three-model real-test comparison and consolidated CoreWeave/W&B Report after
results exist. Current condition breakdowns describe image conditions, so
occluded-scene recall does not establish per-object occlusion recall.
The documentation
server does not invoke generator scripts or load checkpoints unless one is
supplied on startup. Cloud deployment and model export remain separate from
serving this page.

## Verification

```powershell
python -m pytest tests/test_site_server.py tests/test_site_export.py tests/test_experiment_evidence.py
ruff check app tests
node --test tests/annotation_core.test.cjs
```

The tests verify that missing evidence is reported correctly, private report fields
are removed, and traversal or unlisted document paths cannot expose repository files.

The initial page was checked in the browser at desktop and mobile widths, in both
themes. Checks covered stage selection by mouse and keyboard, coordinate validation,
pointer drawing, an exported label file, local image preview, candidate filtering,
candidate details and linked document views. These interface checks do not verify
duck detection accuracy.

