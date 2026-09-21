# Evaluation protocol

## Validation versus hold-out test

Validation data may be used to choose checkpoints, thresholds, synthetic difficulty targets, sampling ratios, deployment formats and other settings. Every such choice must be recorded.

The real hold-out test set is sealed until data, models, thresholds, evaluation code and condition definitions are frozen. It must not be used for training, generator inputs, prompt design, candidate selection, failure discovery or tuning. One authorised final evaluation compares the frozen baseline and selected fine-tuned detector. Infrastructure-only reruns must use identical artefacts and settings and be documented.

## Metrics

Report for baseline, real-only continuation and hard-example continuation:

- AP50-95 as the primary aggregate detection metric;
- AP50;
- precision and recall at one predeclared confidence threshold;
- image, object and capture-group counts;
- latency separately from accuracy.

Define the IoU range, confidence threshold, maximum detections, image size and evaluator version in the report. Do not choose a different threshold for each model on test data. A shared threshold selected on validation is preferred for direct comparison. If model-specific validation-selected thresholds are operationally necessary, report both the shared-threshold and operational results.

## Condition breakdowns

Use annotation-time tags fixed before test access:

| Required group | Example definition to finalise |
| --- | --- |
| Ordinary | Clear, unoccluded, familiar viewpoint, non-cluttered scene |
| Occluded | Target visibility below an agreed fraction |
| Cluttered | Multiple nearby objects or complex background |
| Small | Box area or side length below a validation-chosen fixed boundary |
| Unusual viewpoint | Predefined high, low, rear or severe rotation category |
| Distractor/negative | Similar non-target object or no target |

`PENDING`: fix numeric small-target and occlusion boundaries from annotation practice before final evaluation, not from test performance. Multi-tag images may appear in more than one diagnostic breakdown; state this clearly. Ordinary-scene performance is a guardrail against improving hard cases while harming common cases.

## Final procedure

1. Record sign-off for exact model, dataset and code artefact versions.
2. Verify test manifest checksum and absence from prior run inputs.
3. Run both detectors through the same evaluator, resolution and hardware path.
4. Save raw predictions before inspecting aggregate results.
5. Produce the aggregate and fixed-condition tables.
6. Measure source and deployed models for prediction parity.
7. Record failures, counts and uncertainty; do not tune and rerun.
8. Publish a concise report linked to immutable prediction artefacts.

## Accuracy and latency checks

For exported local and cloud models, rerun accuracy on a fixed non-test parity set first. Require matching class IDs and box post-processing. Agree numeric tolerances before optimisation. Measure preprocessing, model, post-processing and end-to-end latency separately using warm-up requests, then report median and p95, batch size, image size, hardware, concurrency and cold-start treatment.

Ultralytics is only a candidate detector framework at present. Its official validation documentation reports mAP50 and mAP50-95 and supports explicit validation arguments; this does not replace the frozen project protocol. Source: [Ultralytics validation mode](https://docs.ultralytics.com/modes/val).

