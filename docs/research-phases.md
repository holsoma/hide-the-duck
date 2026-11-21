# Research phases

The final deliverable is a semi-automated pipeline for synthetic image generation,
review and detector retraining. The [current workflow](diagnostic-workflow.md) replaces SF55/SF100 as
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

## 6. Build and demonstrate the semi-automated retraining pipeline

Use the working generation and training steps from phase 4 to build a local
command that can pause for review and resume the same run. Demonstrate one
cycle on a versioned set of labelled real diagnostic photographs.

1. Run the current detector and report misses, false detections and the physical
   setups affected. A reviewer chooses a recurring condition to investigate.
   Where useful, attach a Week 8 Grad-CAM example and a controlled occlusion
   check to explain the choice.
2. Given the approved condition, select reviewed synthetic images and generate
   candidates for any gaps. In the demonstration, generate at least one new
   candidate. Record its prompt, seed and any training-image reference.
3. Pause while a person checks the images, corrects duck boxes and accepts or
   rejects each example. On resume, verify the approved files and train a
   candidate from the recorded starting weights.
4. Compare the candidate with the current detector on the same fixed real
   validation set. Report targeted misses, ordinary-scene recall and false
   detections on duck-free photos. Apply acceptance criteria written before
   training. A reviewer decides whether to release a passing candidate.

The demonstration is complete when a run produces a new image, records review
decisions, trains from the approved batch and saves a validation comparison
and a release or retain decision. A candidate can fail validation and still
demonstrate a working pipeline. Save the dataset versions, both checkpoints
and the run record so the decision can be traced and a release reversed.
Keep the sealed final test outside this loop.
