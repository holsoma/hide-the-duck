# Week 1 feasibility record

This record distinguishes completed repository work from checks that each team member or the
model owner must run on the target machine. Do not replace `PENDING` values with estimates.

## Scope and ownership

Bounding-box detection is in scope. Segmentation, online generation and guaranteed improvement
claims are excluded. Record names before collection starts.

| Role | Owner | Reviewer | Status |
| --- | --- | --- | --- |
| Data lead | PENDING | Deployment and evaluation lead | **Incomplete** |
| Model lead | PENDING | Deployment and evaluation lead | **Incomplete** |
| Synthetic lead | PENDING | Data lead | **Incomplete** |
| Deployment and evaluation lead | PENDING | Model lead | **Incomplete** |

The initial issue list is: assign roles, choose the annotation tool, approve the target definition,
run the detector smoke test, complete the generator spike and confirm W&B access for all members.

## Environment and W&B

Run from the repository root after following [setup](setup.md):

```powershell
python scripts/check_environment.py
wandb status
```

Each member must attach the JSON output and confirm access to the same W&B project. A passing local
configuration test does not prove W&B access. Offline mode is allowed only as a temporary fallback.
Status: **Incomplete**. No member-by-member access register has been completed.

## Detector smoke test

Candidate proposal: start with the smallest supported Ultralytics detection checkpoint for the
smoke test because it minimises download, memory and latency costs. This is a proposal, not the
model selection. Adoption requires a successful prediction, an acceptable licence review and a
recorded checkpoint identifier.

```powershell
python -m hide_duck.detection.smoke path/to/team-owned-sample.jpg `
  --checkpoint yolo11n.pt --output-dir outputs/smoke/detector
```

Review `prediction.jpg` and commit only a concise redacted report. Do not commit downloaded weights,
private images or absolute personal paths. Record device, first-run latency, steady-state latency
from at least ten further predictions, peak VRAM or memory, checkpoint source and licence outcome.

Current repository result: **not run**. The local environment inspected during implementation had
W&B installed but lacked PyTorch and Ultralytics. G1 therefore remains open.

## Generator feasibility spike

Time-box this work to ten person-hours. Evaluate one primary checkpoint and at most one smaller
fallback. Use only team-owned or licence-compatible conditioning inputs. Generate a small offline
batch that covers text-only, image-conditioned and unsupported input modes explicitly.

Record checkpoint and source, code revision, licence, prompt or input, seed, settings, image count,
wall time, peak VRAM and failures. Two reviewers classify each output as recognisable duck,
annotation-feasible, plausible and usable as a named hard case. Report counts, not impressions.

Stop the synthetic branch when no tested checkpoint meets the target definition or licence and
resource limits. Do not let generator work delay real-data collection, baseline work or deployment.

Current repository result: **not run**. No generator checkpoint is selected, so no output quality,
time or VRAM claim is made. G1 therefore remains open.

### Generator spike checklist

1. Select one candidate visual autoregressive checkpoint and one smaller fallback at most.
2. Record the exact source URL, commit or release, checkpoint identifier and licence before running it.
3. Test each supported input mode separately: text-only, image-conditioned and any reference or
   layout mode the checkpoint documents. Mark unsupported modes as `not supported`, not as failures.
4. Use a fixed, offline batch of prompts covering occlusion, clutter, small targets, viewpoints and
   distractors. Record prompt, seed and settings for every image.
5. Measure wall-clock time per image, peak VRAM and failure count on the named hardware.
6. Have two reviewers score each image for recognisable duck, annotation feasibility, plausibility,
   hard-example relevance and diversity. Record accept or reject plus one primary rejection reason.
7. Stop if the checkpoint fails the target definition, licence review or resource budget. Do not
   expand the batch to rescue a weak result.

Evidence required: a redacted run manifest, resource measurements, licence decision, reviewer log
and a short decision of `proceed`, `fallback` or `stop`.

## Annotation and split protocol

The pilot follows [the data guide](data-guide.md): 30 to 50 shared images, tight visible-extent boxes,
verified negatives, a second reviewer for every image and adjudication before bulk labelling. Each
image receives an immutable image ID and capture-group ID. Whole capture groups and duplicate
clusters are assigned to one split only. Test images are barred from training, prompting,
conditioning, curation and tuning.

The annotation tool and split proportions remain pending team review. Start with the proposed
70/15/15 group allocation only after the number and diversity of independent scenes are known.

### Team review checklist

- Annotation tool: name the tool, test one export and confirm that boxes, class names, negatives,
  reviewer status and issue codes can be represented.
- Target definition: approve whether non-rubber-duck toys count. The default is to exclude them,
  record them as distractors and resolve uncertain cases before training.
- Pilot: all annotators label the same 30 to 50 varied images, compare disagreements and add examples
  to the guide before bulk labelling.
- Split protocol: review group isolation, duplicate checks, approximate 70/15/15 allocation and the
  rule that hold-out test images cannot influence training, prompting, curation or tuning.
- Sign-off: each reviewer records name, date, decision and unresolved issue. A single unresolved
  target-definition or leakage issue keeps the protocol incomplete.

Evidence required: approved tool name and export sample, signed target-definition decision, pilot
disagreement log and reviewed split-protocol checklist.

## Interface contract and wireframe

The implemented Python contract is in `hide_duck.inference`. It accepts one JPEG or PNG as bytes and
returns model/version, image dimensions, pixel-coordinate boxes, label, confidence and three timing
components. Stable errors contain a code and direct message.

```text
+----------------------+----------------------+----------------------+
| Original             | Baseline             | Fine-tuned           |
| same decoded pixels  | boxes and confidence | boxes and confidence |
|                      | model/version        | model/version        |
|                      | timing or error      | timing or error      |
+----------------------+----------------------+----------------------+
| Download baseline JSON | Download fine-tuned JSON | Clear input     |
+--------------------------------------------------------------------+
```

Initial implementation supports static JPEG and PNG upload only. Camera and video inputs are not
part of the Week 1 contract.

## Week check

- G1 evidence: **incomplete**, pending real detector and generator runs.
- Model choice: **candidate proposed, not selected**.
- Data collection readiness: **protocol drafted**, pending owners, annotation tool and team review.
- Interface: **contract and wireframe complete**.
