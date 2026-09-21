# Project plan

## Aim and hypothesis

Measure whether continuing a baseline detector with real images plus manually curated synthetic hard examples improves detection on unseen real rubber-duck photographs, compared with an equally budgeted real-only continuation.

Improvement is a hypothesis, not a promised outcome. The fixed real hold-out test set is the decision endpoint.

## In scope

- Team-collected, reviewed bounding-box dataset with grouped train, validation and test splits
- One justified detector baseline and controlled continuation runs
- Offline visual autoregressive candidate generation, baseline scoring, manual acceptance and annotation
- AP50-95, AP50, precision, recall, condition breakdowns and ordinary-scene performance
- Side-by-side interface and measured local and cloud inference deployments
- Package and data design that can accept more detection classes later

## Out of scope

- Segmentation
- Generation during inference
- Using test images or their results to select candidates or settings
- Claims of novelty or guaranteed improvement

Optional only after assessed deliverables: random-valid-synthetic control, repeated seeds, multiple detector architectures, automated adaptive generation, paper preparation and CI/CD.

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
| G4 curated synthetic set | G3 and generator | Acceptance log, reviewed boxes and exact artefact |
| G5 controlled comparison | G3 and G4 | Matched real-only and hard-example continuations |
| G6 deployment | Stable model contract | Local and cloud accuracy/latency evidence |
| G7 final result | All choices frozen | One authorised hold-out evaluation and report |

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
- [ ] Final report includes requested metrics, condition sample counts, ordinary-scene results and limitations.
- [ ] Interface compares both models on the same input and reports errors without exposing credentials.
- [ ] Local and cloud targets pass post-export accuracy checks and measured latency tests.
- [ ] Documentation distinguishes implemented features, planned work and optional work.

For weekly execution, continue to the [eight-week plan](weekly-plan.md).
