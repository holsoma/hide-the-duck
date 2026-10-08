# Deployment plan

Deployment begins with the baseline so interface work does not wait for final training. Generation remains offline and is absent from every serving path.

## Website publication from main

Website source in `app/site/` and the public evidence files are kept on `main`. The
[`pages.yml` workflow](../.github/workflows/pages.yml) exports the static website
with Python 3.11 using `python app/export_site.py --output outputs/pages`.
The export uses only the standard library and does not install or run models.

Changes to the website, public documentation or experiment files on `main`
trigger export, artefact upload and GitHub Pages deployment. Pull requests run
the export check with read-only repository access and cannot deploy. The
deployment job requires a successful export, uses the `github-pages`
environment and grants only the Pages and identity-token permissions required
to publish. Deployments from `main` are queued rather than cancelled by a later
push.

Set **Settings > Pages > Build and deployment > Source** to **GitHub Actions**.
The workflow publishes its generated artefact directly. It does not copy source
or generated files to `gh-pages`, and that old branch is no longer required.
To republish, run **Publish project website** from the **Actions** tab on `main`.
For a local preview, `python app/export_site.py` creates a fresh directory under
`outputs/` without deploying it.

Pages hosts the interface, public documents and recorded evidence. Live
predictions still require the local Python detector server or a future cloud
inference service. This website publication workflow does not implement the
envisioned detector retraining pipeline below.

## Common inference contract

Input: one JPEG or PNG image within documented size limits. Output for each model: model/version, image dimensions, boxes in pixel coordinates, class, confidence, preprocessing time, inference time and post-processing time. Errors use a stable code plus a direct user message.

The package should expose this contract independently of Gradio, HTTP or a detector library. Both models must receive identical decoded pixels and preprocessing.

## Stage 1: local reference

1. Implement the detector adapter and unit tests.
2. Run baseline and candidate checkpoints in the source framework.
3. Build an image-upload interface in `app/`.
4. Display original image, baseline result and fine-tuned result side by side.
5. Show boxes, labels, confidence, model versions and per-model latency.
6. Permit JSON and annotated-image download.

The interface must handle no detections, invalid files, large images, model load failure and inference timeout without a blank screen. It must not log uploaded images by default.

## Stage 2: local optimisation

Select an export format for measured target hardware, not from generic speed claims. Candidate paths include ONNX Runtime or OpenVINO for CPU and TensorRT for supported NVIDIA GPUs. Record converter, opset, precision, dynamic/static shapes and post-processing.

Before accepting an export:

- compare boxes, scores and classes on a fixed parity set;
- rerun validation accuracy within a predeclared tolerance;
- measure median and p95 end-to-end latency after warm-up;
- record memory, model size and load time;
- retain a clear fallback to the source checkpoint.

## Stage 3: cloud inference

Package the same adapter behind a versioned HTTP endpoint with a health check. Store model artefacts outside the container image when startup download and integrity checks are reliable; otherwise pin them in a versioned image without Git. Keep credentials in the cloud secret store.

Set file-size, pixel-count, content-type, concurrency and timeout limits. Use authentication for non-public endpoints, avoid retaining images, redact request data in logs and record model version on every response. Measure cold and warm latency plus error rate at expected concurrency.

## Stage 4: interface integration

The interface may call local adapters or cloud endpoints through the same contract. It must identify which backend produced each result and must not silently compare local baseline latency with remote fine-tuned latency as if hardware were equal.

## Acceptance checks

- [ ] Both models process the exact same input and settings.
- [ ] Versions, confidence values and latency are visible.
- [ ] Empty detections and errors are usable.
- [ ] Source, local export and cloud output pass parity checks.
- [ ] Accuracy is remeasured after optimisation.
- [ ] Median and p95 latency include named hardware and request conditions.
- [ ] No credential or private path appears in client code, Git or logs.
- [ ] Generator code and weights are absent from serving images.

The single-model local adapter and upload demo are implemented. Start
`python app/serve.py --checkpoint <best.pt>` and open `/detector.html`, following
the [baseline guide](baseline.md). The server accepts one inference request at a
time and retains no uploads. Requests and decoded images have size limits. The
browser stops waiting after two minutes; this does not cancel computation already
running in the Python process. Use the supplied local bind address for the demo.

## Envisioned CI/CD retraining pipeline

The intended end product partly automates detector retraining while retaining human review and annotation. It follows this sequence:

1. Record the current detector's predictions and flag low-confidence duck detections. Also accept missed-duck reports from people or comparisons with existing reviewed annotations.
2. Place flagged images in a human review queue with the prediction, model version and flag reason.
3. Have a person confirm the image contents and draw or correct the duck boxes. Add approved images to a versioned hard-example collection, alongside selected synthetic hard examples.
4. Trigger fine-tuning with the approved collection and real training photographs. Record the input dataset versions, starting checkpoint, configuration and resulting candidate checkpoint.
5. Validate the candidate model on fixed validation scenes and check ordinary-scene performance as well as the difficult conditions. Log the results and deploy the candidate when the agreed checks pass.
6. Retain the previous checkpoint and repeat the review and retraining cycle as approved examples become available.

This describes the envisioned model pipeline. The held-out real test remains outside feedback selection, training and routine model promotion. Dataset approval by a person precedes automatic fine-tuning.

The two-model comparison, export optimisation and cloud deployment remain planned.
Ultralytics documents the supporting modes in [configuration and modes](https://docs.ultralytics.com/usage/cfg)
and [benchmark mode](https://docs.ultralytics.com/modes/benchmark).

