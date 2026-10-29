# Project plan

> Historical plan or procedure. On 29 October 2026 the main project direction changed to [diagnostic-led retraining](diagnostic-workflow.md). Use the [collection and execution plan](collection-plan.md) for current work. The records and older commands below are retained; SF55/SF100 commands do not implement the new B1 comparison.

## Aim and hypothesis

Measure whether continuing a baseline detector with real images plus manually curated synthetic hard examples improves detection on unseen real rubber-duck photographs, compared with an equally budgeted real-only continuation.

Improvement is a hypothesis, not a promised outcome. The fixed real hold-out test set is the decision endpoint.

The intended end product is a semi-automatic CI/CD retraining pipeline. Low-confidence predictions and human- or annotation-confirmed missed ducks enter a review and annotation queue. Approved examples are added to the hard-example collection, then used to fine-tune a candidate checkpoint. Validation results, inputs and model versions are logged before the candidate can be promoted to the inference deployment. This pipeline is planned; the assessed dataset, matched experiments, interface and deployment evidence come first.

## In scope

- Team-collected, reviewed bounding-box dataset with grouped train, validation and test splits
- One justified detector baseline and controlled continuation runs
- Offline candidate generation, baseline scoring, manual acceptance and annotation, with selected synthetic examples stored in a versioned hard-example collection
- AP50-95, AP50, precision, recall, condition breakdowns and ordinary-scene performance
- Side-by-side interface and measured local and cloud inference deployments
- Package and data design that can accept more detection classes later
- A planned retraining pipeline connecting human review, approved collection updates, fine-tuning, validation, logging and checkpoint promotion

## Out of scope

- Segmentation
- Generation during inference
- Using test images or their results to select candidates or settings
- Claims of novelty or guaranteed improvement

Optional only after assessed deliverables: repeated seeds, multiple detector architectures, automated adaptive generation and paper preparation. The retraining pipeline is the intended final system, with implementation sequenced after the assessed stages rather than treated as a separate optional idea.

## Deliverables and rubric mapping

| Deliverable | Evidence | Rubric value |
| --- | --- | --- |
| Real dataset | Collection register, reviewed labels, group manifest, exact artefact | Own collection and annotation |
| Model development | Baseline, matched continuations, configurations, run records | Justified training process |
| Evaluation | Frozen protocol, fixed real test artefact, breakdown tables | Valid comparison |
| Local and cloud inference | Export records, endpoint configuration, latency and accuracy checks | Optimised deployment |
| Comparison interface | Same input to both detectors, boxes, confidence, latency, errors | Usable interface |
| Documentation | Cross-linked guides, limitations and reproducible versions | Team handover and evidence |

## Responsibilities

Assign one person to each role. Ownership means coordination and review, not exclusive implementation.

| Role | Primary responsibility | Required cross-review |
| --- | --- | --- |
| Data lead | Collection, labelling rules, review and versions | Evaluation lead reviews splits |
| Model lead | Detector, training configuration and failure analysis | Deployment lead reviews inference contract |
| Synthetic lead | Generator feasibility, candidate batches and curation records | Data lead reviews accepted labels |
| Deployment and evaluation lead | Metrics, interface, export, local/cloud measurements | Model lead reviews parity tests |

## Dependencies and decision gates

| Gate | Depends on | Exit evidence |
| --- | --- | --- |
| G1 feasibility | Repository, environment, detector and generator checks | Detector predicts; generator sample reviewed; resources measured |
| G2 frozen data | Collection and two-person label review | Versioned split manifest with no group overlap |
| G3 baseline | G2 and selected detector | Reproducible run and validation error analysis |
| G4 hard-example collection | G3 and generator | Selected synthetic examples with acceptance log, reviewed boxes, selection records and exact artefact |
| G5 controlled comparison | G3 and G4 | Matched real-only and hard-example continuations |
| G6 deployment | Stable model contract | Local and cloud accuracy/latency evidence |
| G7 final result | All choices frozen | One authorised hold-out evaluation and report |

## Intended retraining pipeline

Implement the following stages after the assessed outputs pass their checks. Do not describe a planned stage as implemented merely because its inputs or commands exist.

1. Queue low-confidence predictions and missed ducks confirmed by a person or a comparison with reviewed annotations. Low confidence is a review signal, not proof of a missed duck.
2. Have a person review target identity and difficulty, annotate or correct boxes, and confirm that the input is eligible for training. Reject invalid examples and keep the reason.
3. Add approved inputs to a new version of the hard-example collection. Preserve provenance, annotations and the predictions that caused the review. Frozen validation and test images remain outside this collection.
4. Fine-tune from a recorded checkpoint using the approved collection version and a fixed training configuration.
5. Validate against the fixed validation protocol and log the collection, configuration, checkpoint, metrics and failures. Routine retraining does not reopen the final hold-out test set.
6. Promote the candidate checkpoint only when the agreed validation and deployment checks pass. Retain the previous deployed checkpoint so it can be restored if the new version fails.

## Main risks

| Risk | Early signal | Mitigation or fallback |
| --- | --- | --- |
| Generator cannot make recognisable ducks | Low acceptance in small feasibility batch | Time-box it; use fewer controlled prompts or stop synthetic work and finish baseline/deployment |
| Synthetic-real domain gap | Validation improves only on synthetic-like conditions | Tighten manual plausibility rules and preserve ordinary-scene reporting |
| Scene leakage | Similar backgrounds in multiple splits | Group by capture session before assigning images |
| Too little real data | Wide confidence intervals and unstable breakdowns | Prioritise diverse sessions and report counts; avoid fine-grained claims |
| Annotation inconsistency | Reviewer disagreement | Calibrate on a shared sample and adjudicate before bulk labelling |
| Unfair continuation comparison | Run settings differ | Generate both configs from the comparison table and review diffs before launch |
| Deployment changes predictions | Exported output differs from source model | Run parity and metric checks before latency optimisation |
| Schedule overrun | G2 or G3 misses its week | Reduce optional synthetic volume and UI polish, not dataset validity or test isolation |

## Acceptance criteria

- [ ] Every real image has a capture-group ID, provenance and reviewed detection annotation or verified negative status.
- [ ] Group IDs do not cross train, validation and test splits.
- [ ] Test images never enter training, prompts, generator conditioning, candidate selection or tuning.
- [ ] Baseline, real-only continuation and hard-example continuation use exact versioned inputs.
- [ ] Both continuation runs share starting checkpoint, optimiser steps, optimiser, learning-rate schedule, batch size, resolution and ordinary augmentation.
- [ ] Real-to-synthetic sampling ratio is recorded.
- [ ] Selected synthetic training examples belong to a versioned hard-example collection with reviewed annotations and selection records.
- [ ] Final report includes requested metrics, condition sample counts, ordinary-scene results and limitations.
- [ ] Interface compares both models on the same input and reports errors without exposing credentials.
- [ ] Local and cloud targets pass post-export accuracy checks and measured latency tests.
- [ ] Documentation distinguishes implemented features, planned work and optional work.
- [ ] The intended retraining pipeline specifies review, collection updates, fine-tuning, validation, logging and promotion without claiming unimplemented automation.

For weekly execution, continue to the [eight-week plan](weekly-plan.md).
