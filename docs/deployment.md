# Deployment plan

Deployment begins with the baseline so interface work does not wait for final training. Generation remains offline and is absent from every serving path.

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

The two-model comparison, export optimisation and cloud deployment remain planned.
Ultralytics documents the supporting modes in [configuration and modes](https://docs.ultralytics.com/usage/cfg)
and [benchmark mode](https://docs.ultralytics.com/modes/benchmark).

