# Two-week completion plan

> Historical plan or procedure. On 29 October 2026 the main project direction changed to [diagnostic-led retraining](diagnostic-workflow.md). Use the [collection and execution plan](collection-plan.md) for current work. The records and older commands below are retained; SF55/SF100 commands do not implement the new B1 comparison.

This is the current delivery schedule for Hide the Duck. It supersedes the timing and four-person allocation in the [eight-week plan](weekly-plan.md), while retaining the dataset and evaluation rules in the existing guides.

Planning starts on 6 October 2026. The dates below assume the check-in is on 9 October and submission is on 20 October, based on three days and two weeks remaining. Confirm the actual course dates at the check-in.

## Aim and scope

Test whether continuing a real-data baseline with reviewed and annotated synthetic hard examples improves rubber-duck detection on unseen real photographs, compared with an equally budgeted real-only continuation.

Use one detector, one `duck` class and partial occlusion as the main difficulty. Fine-tune pretrained weights on team-collected photographs. Keep generation offline. The site documents the raw photographs, annotation decisions, baseline training, synthetic experiments and final evidence.

The intended end product is a semi-automatic CI/CD retraining pipeline. It queues low-confidence predictions and human- or annotation-confirmed missed ducks for review and annotation, adds approved examples to the hard-example collection, fine-tunes a candidate checkpoint, validates and logs the run, and promotes the candidate only when the agreed checks pass. This is planned work. Complete the assessed dataset, comparison, inference and evaluation evidence first, then build on those stages to connect the pipeline.

Pause SDXL tuning until the real baseline and local demonstration work. Further generation work must pass a bounded screening trial before bulk curation starts. An improvement is a hypothesis, not a promised result.

## Starting evidence

- One raw local sample exists at `data/samples/duck-smoke.jpg`.
- A local generic `yolo11n.pt` smoke run is recorded in `outputs/smoke/detector/report.json`, with a saved prediction image. This establishes that a detector command ran; it does not establish rubber-duck accuracy, a duck-specific checkpoint or a trained baseline. The recorded duration includes initialisation and is not a deployment latency benchmark.
- No reviewed duck dataset or completed duck-training experiment is established by those files.
- Both LlamaGen 512 px prompt batches and both completed SDXL retries now have uploaded manifests and five images each. Independent reviews remain pending. The original SDXL directory has an incomplete manifest and no candidate images. The [generator evidence guide](generator-evidence.md) separates recorded settings and inspected files from pending acceptance decisions.
- The first local site is a documentation and evidence viewer. Annotation examples, trained-baseline results and live duck inference must be added with real artefacts, rather than invented outputs.

The sample, smoke report, prediction image, uploaded generator evidence and model weights are ignored local files. A fresh checkout needs its own inputs or deliberately packaged demonstration assets. See the [app README](../app/README.md) for the site command, public export and available evidence.

## People and review

| Owner | Main work | Review |
| --- | --- | --- |
| Project lead | Training, experiment settings, website, local/cloud inference and report | Review the second member's annotations and capture-group splits |
| Collection and annotation member | Photograph collection, annotation, provenance register and condition tags | Review a shared label sample, accepted synthetic candidates and demonstration behaviour |

Keep one short record of completed tasks, unresolved issues and the next output. Training can run unattended while the lead works on the site. Do not allow generator tuning to delay collection or the first training run.

## Three-day check-in

| Date | Main task | Required output |
| --- | --- | --- |
| 6 October, now | Build the documentation site and agree the collection checklist | A local page explaining the aim and the raw-image, annotation and baseline stages; missing evidence is labelled |
| 7 October, day 1 | Calibrate labels, collect the pilot and run a small training trial | Reviewed pilot labels; training loads the data, completes and saves a checkpoint; hardware and runtime are recorded |
| 8 October, day 2 | Train the first real-only baseline and connect local inference | A saved duck-specific model, validation predictions and an upload path that runs the model |
| 9 October, day 3 | Review failures and rehearse the check-in | A repeatable local demonstration, dataset counts, completed training record, validation failures and the next experiment explained |

For the pilot, target 120 to 180 distinct training and validation photographs, with roughly 30 to 50 reserved for validation. These are workload targets, not guarantees of accuracy. Start training on a smaller reviewed batch as soon as it exists. Prefer independent scenes over many near-identical frames.

Calibrate both annotators on 15 to 20 varied images before bulk labelling, then review the completed pilot together. Apply the [visible-extent box rules](data-guide.md#bounding-box-rules) consistently. Include clear ducks, identifiable partial occlusions, clutter, small ducks and confirmed negatives.

Assign whole capture setups to a split. A clear photograph and its occluded versions belong in the same split. Save capture-group IDs, review status and checksums. Collect separate held-out test scenes during this period, but use validation photographs for the demonstration and model decisions.

The check-in is complete when the lead can upload a validation photograph, show the duck model's result and trace it back to real data and a saved training run. The initial evidence viewer alone does not meet that training and inference milestone. If inference integration slips, demonstrate the actual saved validation predictions and state exactly what remains unfinished.

## Remaining schedule

| Date | Work | Completion check |
| --- | --- | --- |
| 10 to 11 October, days 4 to 5 | Finish the real dataset; start cloud inference using the stable adapter | Reviewed, grouped splits; reproducible real baseline; cloud upload runs an actual model |
| 12 October, day 6 | Run one bounded SDXL trial or select controlled pasted occlusions | Documented method decision, reviewed candidate batch and recorded generation/review time |
| 13 to 16 October, days 7 to 10 | Curate the hard-example collection and run the two matched continuations | Valid annotations, fixed selection rule, baseline plus two continuation checkpoints and validation tables |
| 17 to 18 October, days 11 to 12 | Freeze choices, run final real-test evaluation and verify deployment | Fixed aggregate/condition results; source/export comparison; local/cloud latency measurements |
| 19 to 20 October, days 13 to 14 | Finish the report, rehearse and fix blocking faults | Evidence links, limitations, reproducible commands and working demonstration |

Target 250 to 400 distinct real photographs overall, including roughly 60 to 100 held-out test images across independent scenes. Preserve diversity and review quality if collection falls below this target. Report image, object and capture-group counts; small condition groups cannot support strong conclusions.

Seal the test set against training, prompt design, generation references, candidate selection and tuning. The separate final test evaluation begins only after checkpoints, thresholds, settings and condition tags are frozen. Follow the [evaluation protocol](evaluation.md).

## Bounded synthetic trial

Allow at most four active working hours for one new constrained SDXL inpainting trial. This is a new planned experiment, separate from the older five-prompt trial.

1. Select five clearly visible real training photographs from different scenes.
2. Use masks to request one plausible foreground occluder while leaving distinctive duck features visible.
3. Generate a fixed batch of 20 candidates, recording source IDs, masks, prompts, checkpoints, settings and seeds.
4. Have both members review recognisability, visible-extent annotation feasibility, plausible overlap and the intended partial occlusion.
5. Continue only if at least 15 candidates are usable, with at least two accepted from each source scene, within the time allowance. This is a practical screening threshold, not evidence of detector improvement.

If the trial fails, stop SDXL tuning for this submission. Use controlled foreground cut-outs pasted onto real training images, with reviewed visible-extent boxes and source records. Describe the method as composited synthetic occlusion, and update the research wording accordingly. Avoid making claims about diffusion generation if the final experiment uses compositing.

Record acceptance counts, rejection reasons, active review time and generation time. Review validity before measuring difficulty. A missing or malformed duck is not a valid hard example.

Store selected synthetic examples in a versioned hard-example collection only after their target identity, intended condition and boxes have been reviewed. Retain generation provenance, acceptance decisions, annotations and the baseline outputs used to justify selection.

## Controlled training comparison

Save one real-data baseline, then start both continuation runs from identical copies of that checkpoint.

| Run | Additional training inputs | Question |
| --- | --- | --- |
| A | Real training images | What changes through additional training alone? |
| B | Real training images plus selected, reviewed and annotated synthetic examples from the hard-example collection | What changes when curated hard examples are added? |

Use the fixed baseline to score synthetic candidates against reviewed annotations. Define missed-detection and box-error rules on validation before selecting candidates. Record the selected count, the selection rule and the real-to-synthetic sampling ratio for B. Low confidence can flag an example for review, but does not establish that a duck was missed or that the example is a valid hard case.

Match optimiser steps, effective batch size, resolution, optimiser, learning-rate schedule and ordinary augmentations across A and B. Match steps explicitly because different dataset sizes make equal epoch counts unequal training budgets. Record the data composition and exact checkpoints for every run.

B versus A measures the effect of adding the curated hard-example collection under matched training budgets. It does not isolate selection from the effect of adding synthetic images. Treat one seed as preliminary evidence, and add repeated seeds only when the required report and deployments are secure. Report a small or insufficiently varied hard-example collection as a limitation.

The baseline, A and B receive the same frozen final evaluation. Report AP50-95, AP50, precision and recall at a shared validation-selected threshold, ordinary/occluded scene results and negative-image false detections, with counts. State whether differences are consistent across independent scenes and avoid claiming statistical certainty from a small single-seed study.

## Website and deployment stages

1. **Documentation now:** describe the goal and timeline; display available raw and smoke evidence; explain box rules; label missing annotations, metrics and trained results.
2. **Local baseline by the check-in:** upload JPEG/PNG, run the trained duck checkpoint, display boxes, confidence and model identity, and handle empty detections and invalid files.
3. **Comparison after training:** send the same decoded image to the baseline and selected continuation; show both outputs; permit prediction and annotated-image download.
4. **Local and cloud delivery:** use the same inference adapter, identify the backend, and measure deployment behaviour. Validate an export such as ONNX if it suits the actual hardware; measure accuracy and timing before claiming an improvement.
5. **Intended retraining pipeline:** after the assessed stages work, connect the review queue, approved hard-example collection, fine-tuning, validation, run logging and checkpoint promotion. Preserve the frozen evaluation protocol and use new training-eligible inputs for feedback.

Document hardware, resolution, batch size, warm-up, cold starts and median/p95 latency. The initial generic smoke duration includes model initialisation and cannot stand in for these measurements. Keep test photographs out of a public demo upload set until the frozen evaluation is complete, and document whether any final examples are later published.

## Rubric evidence and limits

| Criterion | Evidence to finish |
| --- | --- |
| Dataset | Own photographs, provenance register, reviewed annotations and grouped split manifest |
| Model development | Justified pretrained starting weights, own fine-tuning and matched selection experiments |
| Deployment | Actual local and cloud inference; measured export accuracy and latency |
| User interface | Clear upload flow, useful results, errors and a tested comparison view |
| Scalability | Configurable class names, datasets and checkpoints; folder processing and documented steps for another class |

Standard YOLO fine-tuning aligns with the rubric's satisfactory model-development description. At the check-in, ask whether the evaluated synthetic-selection training procedure can satisfy the excellent criterion and whether an architecture change is required. Do not assume that a familiar method becomes novel because it uses rubber ducks or SDXL.

Prepare a concise account of related hard-example methods and describe the contribution as a controlled study unless stronger evidence exists. Defer new architectures, segmentation, video input, elaborate motion and automatic generation loops until the assessed outputs work. The semi-automatic CI/CD retraining pipeline is the intended end product, built from the reviewed data, repeatable training and validated deployment stages. State which parts are implemented at submission and which remain planned.

## Submission check

- [ ] Collection and annotation evidence links to the exact real dataset version.
- [ ] No capture group or duplicate crosses training, validation and test.
- [ ] Trained models and runs can be traced to settings, checkpoints and reviewed inputs.
- [ ] Synthetic generation/compositing records and rejected candidates are retained.
- [ ] Results compare matched runs and report counts, failures and limitations.
- [ ] Real-test choices were frozen before evaluation.
- [ ] Local and cloud inference work; optimisation claims have measurements.
- [ ] The website identifies current evidence and unfinished work accurately.
- [ ] A fresh-machine setup and the final demonstration have been rehearsed.
