# Historical SF55/SF100 evaluation protocol

Preserved from the earlier design. The [current protocol](evaluation.md) applies to diagnostic-led development.

# Evaluation protocol

## Validation versus hold-out test

Under the [current experiment protocol](occlusion-experiment.md), SF55 and SF100
share the same 50 approved synthetic validation images for checkpoint and
setting selection. Generate these separately from the 100 synthetic training
images and freeze them before either run. New real photographs supply the
sealed final test only; they cannot enter training, generator references or
prompt development. The original ten real baseline validation photographs
remain historical development evidence and cannot become a new test set.

Synthetic validation may favour features shared with generated training
images. Different generator seeds and reference image IDs do not establish
independent real scenes, especially where original capture groups are shared.
Its results select models; real-test results determine whether they transfer
to the target photographs.

The real hold-out test set is sealed until data, models, thresholds, evaluation code and condition definitions are frozen. It must not be used for training, generator inputs, prompt design, candidate selection, failure discovery or tuning. One authorised final evaluation compares B0, SF55 and SF100 on the same real images. Infrastructure-only reruns must use identical artefacts and settings and be documented.

## Metrics

Report for B0 (unchanged saved real-trained baseline), SF55 (fine-tuned from B0
on 55 approved synthetic images) and SF100 (independently fine-tuned from B0 on
those same 55 images plus 45 further approved synthetic images):

- AP50-95 as the primary aggregate detection metric;
- AP50;
- precision and recall at one predeclared confidence threshold;
- recall on partial- and heavy-occlusion scenes at the shared threshold and
  IoU 0.50, using the currently available image-condition labels;
- false detections on no-duck images and multi-duck scene results;
- image, object and capture-group counts;
- latency separately from accuracy.

Define the IoU range, confidence threshold, maximum detections, image size and evaluator version in the report. Do not choose a different threshold for each model on test data. A shared threshold selected on validation is preferred for direct comparison. If model-specific validation-selected thresholds are operationally necessary, report both the shared-threshold and operational results.

The comparison command uses shared confidence 0.25 by default. This is a
predeclared operating point, not an automatically optimised threshold. Full-set
AP uses predictions from the lower confidence floor across score thresholds;
fixed-threshold precision and recall are reported separately.

For SF55 versus SF100, match total optimiser updates, effective batch size,
sampling policy and all other planned training settings. Both start from the
same B0 bytes with fresh optimisers. Verify exact inclusion of the frozen
55-image set in the 100-image set. Report epochs and per-image exposure, which
differ under the matched update budget. An equal-epochs follow-up must be
reported separately, with its unequal total update counts.

Compare each fine-tuned model with B0 and compare SF100 with SF55 on the same
real capture groups. Report signed differences and paired uncertainty by group
where feasible. B0 receives no extra updates, so its comparison with either
fine-tuned model does not isolate synthetic content from the effect of extra
training. The size comparison measures this particular nested collection;
more images are not assumed to improve the detector.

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

The current comparison groups images by their recorded scene condition and
target count. It does not assign occlusion to individual boxes. A mixed scene
containing one clear duck and one hidden duck therefore contributes both
targets to its scene recall. Object-specific occlusion claims require a reviewed
per-box condition sidecar and a corresponding evaluator; do not rename scene
metrics as object-condition recall.

## Final procedure

1. Record sign-off for exact model, dataset and code artefact versions.
2. Verify test manifest checksum and absence from prior run inputs.
3. Run all three detectors through the same evaluator, resolution and hardware path.
4. Save raw predictions before inspecting aggregate results.
5. Produce the aggregate and fixed-condition tables.
6. Measure source and deployed models for prediction parity.
7. Record failures, counts and uncertainty; do not tune and rerun.
8. Publish a concise report linked to immutable prediction artefacts.

Use `python -m hide_duck.detection.compare plan` to audit the run records,
shared validation, nested training sets and isolated real test before running
the matching `evaluate` command. The [complete commands](synthetic-finetuning.md)
save predictions, JSON, CSV and a local report. The separate `publish` command
creates the consolidated CoreWeave/W&B Report after results exist, including
the unchanged B0 and both independent fine-tuning runs. Publishing does not
re-evaluate the test set.

## Accuracy and latency checks

For exported local and cloud models, rerun accuracy on a fixed non-test parity set first. Require matching class IDs and box post-processing. Agree numeric tolerances before optimisation. Measure preprocessing, model, post-processing and end-to-end latency separately using warm-up requests, then report median and p95, batch size, image size, hardware, concurrency and cold-start treatment.

The saved baseline uses Ultralytics. Its official validation documentation reports mAP50 and mAP50-95 and supports explicit validation arguments; this does not replace the frozen project protocol. Source: [Ultralytics validation mode](https://docs.ultralytics.com/modes/val).
