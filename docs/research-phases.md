# Research phases

The end goal is an automated retraining pipeline with human review of generated
images. The [current workflow](diagnostic-workflow.md) replaces SF55/SF100 as
the main study. The [earlier protocol](occlusion-experiment.md) and generation
trials remain historical evidence. Detailed counts and responsibilities are in
the [collection plan](collection-plan.md).

## 1. Preserve and review existing evidence

Keep B0, the original 55 reviewed real photographs and the 100 labelled synthetic
images. Review actual synthetic conditions and annotations, recover missing
metadata and preserve the original generation chronology.

## 2. Measure B0 on real diagnostics

Collect ten independent groups of eight diagnostic photographs. Review labels,
save predictions and document successes, missed ducks and false detections.
Condition choices in this first round are hypotheses suggested by earlier work.

## 3. Establish the broader real baseline B1

Collect 120 additional real training images with ordinary examples as the
largest category, and 40 additional real validation images. Train B1 on 165
real images and select its checkpoint on 50 real validation images. Collect
100 independent final-test images and keep their predictions sealed.

## 4. Explain B1 failures and compare synthetic strategies

Repeat diagnosis on B1. Record a rationale before selecting or generating the
next batch. Compare general and targeted 40-image synthetic continuations
starting independently from B1, with matched settings and real validation.
The existing SF55/SF100 runners need adaptation before this comparison.

## 5. Freeze and evaluate

Compare the frozen models on the same sealed real test, including ordinary
performance, targeted conditions, negatives, sample counts and uncertainty.
No synthetic improvement is assumed in advance.

## 6. Connect continuous operation

Version incoming real diagnostics, automate evaluation and generation proposals,
require human image and label review, then trigger recorded retraining. Promote
only when real validation and deployment checks pass. Reject invalid images,
keep the current model when checks fail and retain a rollback checkpoint.
Automation remains planned; the website does not run this pipeline.
