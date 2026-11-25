# Train and use the real-image baseline

This is the working baseline path for Apple Silicon: annotate real photographs,
import the website's YOLO ZIP, review labels, train YOLO11n and serve its saved
duck checkpoint locally. Synthetic examples belong in the later comparison.
The repository includes the 55-image real pilot dataset with approved review
records, the trained checkpoint and saved validation metrics and plots from the
27-epoch baseline run `y9c7q3bn`. The pilot weights are preserved as `checkpoints/baseline-20261006.pt`. For current local detection, use original B1 at `checkpoints/b1.pt`. [Detector instructions](#use-the-detector) · [Checkpoint identities](../checkpoints/README.md)
Follow [the Mac pilot instructions](mac-pilot.md) to train a new local checkpoint.

## Install on the Mac

Use Python 3.11 in a virtual environment. From the repository root:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[baseline,dev]'
python -c "import torch; print('MPS available:', torch.backends.mps.is_available())"
python -m hide_duck.detection.baseline --help
```

The baseline extra pins the tested Ultralytics version. PyTorch remains hardware
dependent; its exact version is recorded with each training run. `--device auto`
selects CUDA, then Apple MPS, then CPU. Use `--device mps` on the Mac to require
Apple GPU acceleration. If this reports unavailable hardware, check the active
Python environment and the [official PyTorch installation guide](https://pytorch.org/get-started/locally/).

## Collect and annotate

Start with a reviewed pilot across independent scenes. The current planning
target is 120 to 180 training/validation photographs, including roughly 30 to 50
validation photographs. Training can start with fewer images; those numbers do
not guarantee accuracy. Reserve separate real test scenes during collection.

1. Agree the target: physical rubber ducks, including visible beaks and tails.
   Exclude reflections, drawings, uncertain targets and other toy types until
   the team agrees an expanded definition.
2. Calibrate both annotators on 15 to 20 varied photographs before bulk work.
3. Use the [batch annotation workspace](https://holsoma.github.io/hide-the-duck/annotator.html).
   Add real photographs, draw one visible-extent box per duck and explicitly mark
   genuine negatives. Include unobscured, partially occluded and heavily occluded
   identifiable targets, clutter, small targets and different viewpoints.
4. Enter the shared annotator name once and set each image's visibility condition.
   Editing **Annotator for all loaded images** applies the name to all loaded
   photographs and future imports; the browser remembers it after a reload or
   new batch. Restored per-image names remain until you edit this shared field.
5. Each import of one or more files receives one automatic capture group. Choose
   an existing **Import capture group** when adding later photographs from the
   same scene.
   For an import containing different scenes, tick related photographs in the
   queue and choose **New group for selected**. Use **Assign selected to existing
   group** or an image's **Capture group** dropdown to join related photographs.
   A burst, repeated background setup and its clear/occluded pairs share one
   group. Automatic IDs do not identify scenes for you.
6. Assign complete groups to training, validation or held-out test using
   **Dataset split**. The choice applies immediately to every loaded group member.
   Older blank groups receive IDs by existing split without changing split choices.
   Check visual near-duplicates manually. File checksums detect identical copies,
   not similar photographs or the same scene shot again.
7. Save the project JSON and retain the original photographs, then download the
   **YOLO ZIP**. The ZIP contains finished annotations with review still pending.
   Original image bytes are preserved.

Record contributor, capture date, scene, device and collection provenance in your
collection register. The annotation tool's notes do not replace that register.
Use validation photographs in the demo. Keep test photographs out of generator
inputs, prompt design, model selection and routine inference until final evaluation.

## Import the export

```bash
python -m hide_duck.data.dataset prepare \
  ~/Downloads/hide-the-duck-annotations.zip \
  --output data/real-v1 --source-kind real
```

The command checks image decoding, image/label pairs, class IDs, normalised
coordinates, annotation metadata, checksums and capture-group splits. It imports
the dataset into a new directory and creates `data.yaml`,
`dataset-manifest.json` and `reviews.csv`. It does not overwrite an existing
dataset or approve labels. `--source-kind real` is your declaration that this
batch consists of photographs; the code cannot prove photographic provenance.

An extracted website export is also accepted as the input directory. Exports
without complete group/split assignments need correction in the annotation
workspace. Both training and validation must contain positive duck examples.
Include reviewed negatives in each split where practical.

For the first pilot, export only training/validation images and prepare the sealed
test collection separately. Every image included in a prepared version must pass
independent review before that version is used for training.

For more than one website batch or contributor, pass all exports together:

```bash
python -m hide_duck.data.dataset prepare \
  ~/Downloads/member-one.zip ~/Downloads/member-two.zip \
  --output data/real-v1 --source-kind real
```

The importer checks the combined set. It rejects duplicate images and conflicting
capture-group splits across exports. Give shared scenes the same capture-group
ID and use distinct group names for independent sessions.

## Review the labels

Open `data/real-v1/reviews.csv`. A second person checks every photograph against
its boxes, including missed small ducks and empty negative labels. Fill in the
reviewer's name, set the status to `approved` only for correct records, and keep
issue notes. The reviewer must differ from the original annotator.

For visual review, the second person can restore each contributor's saved project
JSON in their own annotation workspace after adding the matching original
photographs. Inspect the drawn boxes there. `annotations.json` in the prepared
dataset maps original filenames to full image IDs and exported paths. A prepared
filename uses the first 16 characters of its `image_id`, which identifies the
corresponding CSV row. Save approval in the CSV after checking the image; browser
annotation completion alone does not record that second review.

If a box or target is wrong, correct it in the annotation workspace, export again
and prepare a new version. Do not approve a faulty label to make training start.
Reviewing a test annotation is data curation; use no detector predictions to make
that decision.

```bash
python -m hide_duck.data.dataset validate data/real-v1/data.yaml
```

Validation reads `reviews.csv` beside the dataset by default. It reports image,
object, negative and capture-group counts, condition coverage and a dataset
fingerprint. Training repeats the checks. Pending reviews, invalid labels and
split leakage stop training before the model is loaded.

## Train

```bash
python -m hide_duck.detection.baseline train \
  --data data/real-v1/data.yaml \
  --device mps
```

Defaults in `configs/baseline.yaml` use YOLO11n, 640 px input, batch size 8,
50 epochs, seed 42 and an explicit AdamW optimiser. The first run may download
the generic pretrained `yolo11n.pt`; those starting weights are then fine-tuned
on your single duck class. This is standard transfer learning. Local run records
are written without requiring a W&B account. Optional W&B logging is available
with `--tracking online` or `--tracking offline`; see [W&B setup](wandb.md).

Before a full run, check the mechanics with a short run:

```bash
python -m hide_duck.detection.baseline train \
  --data data/real-v1/data.yaml \
  --device mps --epochs 2 --batch 4 \
  --output outputs/pilot
```

Then run the full baseline from the original pretrained checkpoint, rather than
calling that pilot your final experiment. Reduce `--batch` to 4 or 2 if memory
is insufficient and record the change. Do not tune against the real test set.

Each run has a separate directory under `outputs/baseline/`. It contains the
effective settings, environment versions, dataset audit, checkpoint identities,
training logs and validation results. The run prints its exact checkpoint path:

```text
outputs/baseline/<run>/train/weights/best.pt
outputs/baseline/<run>/train/weights/last.pt
```

The trainer uses an absolute train/validation-only data configuration. The test
path is deliberately absent. `best.pt` is selected using validation performance.
Ultralytics precision/recall summaries use its metric operating point; they are
not automatically precision and recall at the demo's default confidence 0.25.
Freeze a shared validation-selected threshold before final comparisons.

`last.pt` is retained for recovery, but this wrapper does not resume optimiser
state. A new `train` command starts a separately recorded run.

To rerun validation on the saved baseline:

```bash
python -m hide_duck.detection.baseline validate \
  --data data/real-v1/data.yaml \
  --checkpoint outputs/baseline/<run>/train/weights/best.pt \
  --device mps
```

This command evaluates validation only. Final sealed-test evaluation, matched
synthetic continuations and repeated-seed comparisons remain separate work.

## Use the detector

The project retained original B1 for local inference. Install the dependencies above and run these commands from the repository root. Windows users can follow the [PowerShell setup](https://holsoma.github.io/hide-the-duck/guide/#local-setup).

Single image or a folder of JPEG/PNG images:

```bash
python -m hide_duck.detection.predict \
  checkpoints/b1.pt \
  data/demo-images --output outputs/demo-predictions --device mps
```

The command writes annotated PNGs and JSON predictions. Each prediction contains
the checkpoint identity, image dimensions, pixel boxes, confidence and timing.
An empty detection result is valid; it does not prove the absence of a duck.
Generic COCO checkpoints are rejected by the duck inference adapter.

For detector uploads and website presets:

```bash
python app/serve.py \
  --checkpoint checkpoints/b1.pt \
  --device auto --conf 0.25
```

For a new training run, replace the checkpoint path with its saved
`outputs/baseline/<run>/train/weights/best.pt`.

Open [the Pages detector](https://holsoma.github.io/hide-the-duck/detector.html),
leave the local model address as `http://127.0.0.1:8000` and select **Check
connection**. The indicator distinguishes an unreachable server, a running server
without a checkpoint and a loaded duck checkpoint. Allow local network access if
your browser asks. If the browser blocks the connection, use
[the local detector](http://127.0.0.1:8000/detector.html).

Choose a website preset or upload a JPEG/PNG validation photograph, then select
**Run detector**. The Pages interface sends image bytes directly to the local
Python server. Checkpoints remain on your computer. The server processes uploads
in memory and does not retain them. Presets are resized copies of known training
photographs; their predictions demonstrate inference and cannot measure accuracy
on unseen images. Keep sealed test photographs out of the demo during development.

Results show duck boxes, confidence, model identity, device and prediction settings.
Download JSON and the annotated PNG if needed. Timings separate preprocessing,
model inference and postprocessing from PNG rendering, total server processing
and the complete browser request. Server total excludes checkpoint loading,
queueing, response encoding and transfer. The browser duration includes upload,
server processing, response download and JSON parsing. The first request may
include model warm-up; individual requests are not a latency benchmark.

The API allows the exact Pages origin `https://holsoma.github.io` and checks that
requests to a loopback server use a loopback Host. For a website preview on another
origin, explicitly allow its scheme, host and port:

```bash
python app/serve.py \
  --checkpoint checkpoints/b1.pt \
  --device auto --allowed-origin http://127.0.0.1:8080
```

Repeat `--allowed-origin` for additional previews. Origins have no path component;
wildcards and unapproved origins are rejected. GitHub Pages serves the interface
and static assets while the Python process performs inference locally.

## Show training performance on the website

The detector page includes a training-results section at `detector.html#training`.
It describes the first 55-image dataset assembled from three annotation imports
of 30, 15 and 10 photographs, its 45-image training and 10-image validation split,
and the single-class YOLO11n detector architecture. All 55 annotation reviews are
approved. It works locally and on GitHub Pages, with the
[CoreWeave pilot report](https://forge.coreweave.com/wandb/monkeyyey-singapore-institute-of-technology/hide-the-duck/reports/Hide-the-Duck-real-image-pilot-baseline--VmlldzoxODA3MTIzMg)
embedded at full width and 1024 px high. The report also has a direct open link.
Saved validation metrics and plots are exported from W&B run
[`y9c7q3bn`](https://wandb.ai/monkeyyey-singapore-institute-of-technology/hide-the-duck/runs/y9c7q3bn).
The run completed 27 epochs. Its selected checkpoint's validation results are
85.6% precision, 85.2% recall, 86.1% AP50 and 75.8% AP50-95. These measurements use
the ten-image validation split with seven labelled ducks. There are no heavily
occluded ducks in that split, and the evaluator selects the confidence operating
point for precision and recall. The results do not measure the demo's default
confidence threshold or held-out test performance. Repository training defaults
remain separate from the completed run's recorded settings.

To refresh the saved results, replace `<run>` with a completed training directory:

```bash
python app/export_training.py --run "outputs/baseline/<run>"
```

This replaces `app/site/assets/training/summary.json` and copies available training
curves, the validation confusion matrix and precision–recall plot. It exports
validation metrics, completed epoch count, train/validation counts, fingerprints
and the W&B run URL. It excludes model weights, photographs, reviewer records,
API keys and absolute machine paths. Reload the local page to see the results.
The current summary is replaced by each export. The configured CoreWeave pilot
report remains the default; pass `--report-embed-url` to replace it.

For a W&B embed, create a report containing the run's training loss and validation
metric charts. Use **Share** and copy the URL in the iframe's `src` attribute,
then pass that exact URL:

```bash
python app/export_training.py --run "outputs/baseline/<run>" \
  --report-embed-url "https://wandb.ai/<entity>/<project>/reports/<report>?view=embed"
```

The command's example is a placeholder for a replacement report. The current
CoreWeave pilot report is already configured. The form and exporter accept HTTPS
reports on `wandb.ai`, or on `forge.coreweave.com` under
`/wandb/monkeyyey-singapore-institute-of-technology/hide-the-duck/reports/`.
A normal `/runs/` link cannot be embedded as a report. The page also lets you paste
a report URL to preview it in the current tab without changing the shared site
configuration.
Visitors must have permission to view the W&B report. Check public access in a
signed-out browser if assessors need to view it without an account. The site
does not authenticate visitors to W&B or include API credentials.
See [W&B report embedding](https://docs.wandb.ai/support/models/articles/embedding-reports).

To share the exported results, commit `app/site/assets/training/` and merge the
changes into `main`. The Pages workflow runs `app/export_site.py`, uploads its
output and deploys the static site. Pull requests check the export without
publishing it. Selected plots remain available as static images even if the W&B
embed cannot load. The workflow can also be run manually from the Actions tab.

To run predictions while viewing the published training results, keep the local
server running with the trained checkpoint and select **Check connection** on
the Pages detector. Its requests go to your localhost address. Published metrics
and plots remain available when the local detector is stopped. Model weights
remain local and are excluded from the Pages export.

## Completion checks

- Reviewed real photographs cover independent scenes and the intended conditions.
- No exact duplicate or capture group crosses splits; near-duplicates are checked.
- The baseline trains, saves `best.pt` and reports validation results.
- A separate validation photograph runs through the saved model in the local demo.
- False positives on negative scenes and failures on occluded ducks are recorded.
- Exact dataset, model and settings are frozen before the final real-test comparison.

## Implementation verification

On 6 October 2026, 142 Python tests and seven browser-export core tests passed.
The scoped Python lint check passed for `src/`, `app/` and `tests/`. The baseline
console commands were registered through a fresh editable install.

A separate technical check used three artificial drawings for one epoch on the
available Windows CUDA machine. It saved `best.pt` and `last.pt`, reloaded the
single duck-class checkpoint, ran the inference adapter and exercised the local
HTTP/browser upload path. A ZIP built with the website's actual export code also
passed preparation and audit as synthetic, pending-review data; the baseline
training command correctly refused it. These checks establish software operation,
not duck accuracy or a reviewed real dataset. Apple MPS still requires the short
pilot run on the user's Mac.

Sources: [Ultralytics training](https://docs.ultralytics.com/modes/train/),
[prediction](https://docs.ultralytics.com/modes/predict/) and
[validation](https://docs.ultralytics.com/modes/val/).
