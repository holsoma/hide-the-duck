# Eight-week plan

> Historical plan or procedure. On 29 October 2026 the main project direction changed to [diagnostic-led retraining](diagnostic-workflow.md). Use the [collection and execution plan](collection-plan.md) for current work. The records and older commands below are retained; SF55/SF100 commands do not implement the new B1 comparison.

Assumption: four contributors use the roles in the [project plan](project-plan.md). Hours are active person-hours and exclude unattended compute. Reassign named roles if availability changes, but keep each output owned and reviewed.

The assessed sequence establishes a real-data baseline, a versioned hard-example collection and matched real-only and hard-example continuations. The intended end product is a semi-automatic CI/CD retraining pipeline connecting review and annotation, approved collection updates, fine-tuning, validation, run logging and checkpoint promotion. Build those connections after the assessed outputs work; their inclusion in this plan does not imply they are implemented.

## Week 1: feasibility and foundations

| Task | Owner | Hours | Output and completion check | Fallback |
| --- | --- | ---: | --- | --- |
| Confirm scope, roles and decisions | All, led by deployment/evaluation | 4 | Roles assigned; segmentation removed; issue list created | Cut optional work before changing assessed scope |
| Environment and W&B setup | Model lead | 5 | All members pass configuration tests and can access one W&B project | Share a recorded setup session; use offline W&B mode temporarily |
| Detector smoke test on sample images | Model lead | 7 | Pretrained detector runs; device, latency, licence and checkpoint recorded | Use a smaller supported detector |
| Generator feasibility spike | Synthetic lead | 10 | Small offline batch reviewed for input modes, duck quality, licence, time and VRAM | Stop after time box; test one smaller checkpoint or suspend synthetic branch |
| Annotation and split protocol draft | Data lead | 6 | Pilot labels and scene-group scheme pass team review | Narrow conditions, not review quality |
| Interface contract and wireframe | Deployment/evaluation lead | 4 | Inputs, outputs, errors and comparison layout agreed | Use static image upload only |

Week check: G1 evidence exists, a model choice is proposed rather than assumed, and data collection can start.

## Week 2: collect and calibrate

| Task | Owner | Hours | Output and completion check | Fallback |
| --- | --- | ---: | --- | --- |
| Collect diverse capture sessions | Data lead, all collect | 24 total | Register covers ordinary and difficult conditions across independent scenes | Reduce images per scene and increase scene diversity |
| Annotation calibration | Data lead | 6 | All label a common sample; disagreements adjudicated | Add examples to the rules and repeat on a smaller sample |
| Implement manifest checks | Deployment/evaluation lead | 7 | Duplicate IDs and group overlap fail validation | Manual spreadsheet audit plus checksums |
| Baseline training adapter plan | Model lead | 5 | Dataset format and exact command/API recorded | Use detector-native data format with a thin adapter |
| Generator prompt matrix | Synthetic lead | 4 | Factors cover occlusion, clutter, small targets, viewpoints and distractors | Prioritise two weakest validation conditions later |

Week check: collection register, label guide and initial reviewed annotations exist.

## Week 3: freeze real data and train baseline

| Task | Owner | Hours | Output and completion check | Fallback |
| --- | --- | ---: | --- | --- |
| Finish labels and two-person review | Data lead, all review | 24 total | Positives and negatives reviewed; issues closed | Freeze a smaller clean version and version later additions separately |
| Assign grouped splits and publish artefact | Data + evaluation leads | 6 | No group or duplicate crosses splits; counts documented | Rebalance whole groups, never individual images |
| Baseline training and recovery check | Model lead | 10 | Exact config, run URL, checkpoints and resume test recorded | Reduce model size or resolution and record change |
| Validation failure analysis | Evaluation lead | 7 | False positives/negatives tagged by condition | Review a stratified sample if all errors cannot be tagged |
| Start interface with baseline | Deployment lead | 6 | Same inference contract planned for both models | Use mocked second-model output |

Week check: G2 and G3 pass. Test artefact is access-controlled and baseline weaknesses drive generation targets.

## Week 4: generate and curate hard examples

| Task | Owner | Hours | Output and completion check | Fallback |
| --- | --- | ---: | --- | --- |
| Generate offline candidate batches | Synthetic lead | 10 | Batch manifests include seed, checkpoint, prompt and settings | Reduce candidate count and focus on highest-value conditions |
| Score candidates with baseline | Model lead | 5 | Detector outputs stored with exact baseline version | Score a representative subset |
| Manual validity and plausibility review | Synthetic + data leads | 14 | Each candidate has accept/reject reason; invalid targets rejected | Require consensus for ambiguous images |
| Annotate and review accepted images | Data lead | 10 | Accepted examples have reviewed boxes and condition tags | Lower accepted count rather than accept uncertain labels |
| Version the hard-example collection | Synthetic lead | 4 | Selected synthetic images, reviewed labels, selection records and provenance manifest have an exact version | Store manifest first; upload images when quota allows |

Week check: G4 passes; no test input or result influenced generation or curation.

## Week 5: controlled continuation experiments

| Task | Owner | Hours | Output and completion check | Fallback |
| --- | --- | ---: | --- | --- |
| Review matched configurations | Model + evaluation leads | 4 | Only dataset composition differs as intended | Block launch until differences are justified |
| Run real-only continuation | Model lead | 5 | Run completes or resumes; exact baseline checkpoint recorded | Smaller batch with matched gradient accumulation |
| Run hard-example continuation | Model lead | 5 | Same optimisation budget and recorded sampling ratio | Reduce synthetic count but keep comparison matched |
| Validation comparison and errors | Evaluation lead | 10 | Requested metrics and condition counts recorded | Use one seed and state uncertainty |
| Review hard-example selection records | Synthetic lead | 5 | Selected examples have reviewed annotations and recorded baseline failure evidence | Reduce the collection to examples with complete evidence |
| Select deployment candidates | All | 3 | Selection uses validation only and is documented | Deploy baseline and best valid continuation |

Week check: G5 passes. No one has inspected test metrics.

## Week 6: local deployment and interface

| Task | Owner | Hours | Output and completion check | Fallback |
| --- | --- | ---: | --- | --- |
| Implement side-by-side interface | Deployment lead | 14 | Upload produces both labelled outputs, confidence, latency and errors | Support images only; omit camera/video |
| Export and optimise local models | Deployment + model leads | 10 | Source-versus-export parity and target-device latency recorded | Use unoptimised PyTorch model with honest latency |
| Add result download and metadata | Deployment lead | 5 | User can save predictions and model versions | Provide JSON only |
| Usability test | Data lead | 4 | Two non-developers complete a comparison task | Fix blocking issues, defer styling |

Week check: local path satisfies the interface contract and accuracy has been rechecked after export.

## Week 7: cloud deployment and evaluation freeze

| Task | Owner | Hours | Output and completion check | Fallback |
| --- | --- | ---: | --- | --- |
| Deploy cloud inference | Deployment lead | 12 | Health check, authenticated endpoint, version and logs work | Single small CPU instance with file-size limits |
| Cloud accuracy and latency test | Evaluation lead | 7 | Same samples pass parity; cold and warm latency recorded | Report local deployment as primary and document cloud limits |
| Security and failure handling | Deployment lead | 5 | No secrets in client/repo; timeouts and invalid inputs handled | Restrict access and supported file types |
| Freeze final protocol and artefacts | Evaluation lead | 5 | Model versions, thresholds, test script and report table locked | Delay test access until complete |
| Documentation audit | All | 8 total | Links, commands, ownership and status verified | Focus on assessed evidence paths |

Week check: G6 passes and the team signs off the one-time test procedure.

## Week 8: final test and submission

| Task | Owner | Hours | Output and completion check | Fallback |
| --- | --- | ---: | --- | --- |
| Run authorised hold-out evaluation | Evaluation lead, witnessed by data lead | 5 | One complete result set linked to fixed artefacts | If execution fails, repair infrastructure only; do not tune models |
| Analyse and write limitations | Evaluation + model leads | 8 | All requested metrics, counts, ordinary scenes and failures reported | Reduce prose, retain complete tables |
| Final interface and deployment check | Deployment lead | 5 | Fresh-machine path and endpoint demo pass | Record local demo and cloud incident clearly |
| Evidence and submission audit | All | 10 total | Rubric evidence linked; no invented results; licences checked | Remove incomplete optional features |
| Plan the final retraining pipeline | Deployment lead | 4 | After all checks above, record the review queue, approved collection updates, fine-tuning, validation, logging and promotion steps and any implementation gaps | Deliver the agreed pipeline plan with unimplemented stages clearly marked |

Week check: G7 and all [acceptance criteria](project-plan.md#acceptance-criteria) pass.

## Intended final system

The pipeline queues low-confidence predictions and human- or annotation-confirmed missed ducks for human review and annotation. Approved, training-eligible examples enter a new version of the hard-example collection. A recorded checkpoint is fine-tuned, validation results and run inputs are logged, and a candidate is promoted only when the agreed validation and deployment checks pass. Preserve the previous deployed checkpoint and keep the fixed hold-out test set outside routine retraining.

The assessed schedule above remains the first delivery sequence. Pipeline implementation follows those working stages. Report its actual completion status separately from the baseline and continuation results.

