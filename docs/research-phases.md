# Research phases

Hide the Duck tests whether synthetic-only fine-tuning improves rubber-duck
detection on new real photographs, especially occluded ducks. Compare the saved
real-trained baseline (B0), its fine-tuned version using 55 approved synthetic
images (SF55), and a separate version using those same 55 images plus 45 more
(SF100). These phases follow the
[current experiment protocol](occlusion-experiment.md).

## Phase 1: Real-data baseline

Keep the completed real-trained checkpoint at `checkpoints/baseline-20261006.pt`
as B0. Preserve the original pilot's training and validation groups. Collect new
real photographs covering unobscured ducks, occlusion, clutter, varied viewpoints
and confirmed negatives. Assign their whole capture groups to real validation or
sealed test only. They must not enter SF55 or SF100 training or generator references.
Follow the [data guide](data-guide.md).

## Phase 2: Hard-example collection and fine-tuning

Generate candidates using original real training references only. Plan 30 pilot
candidates and 53 further candidates for the first 55 approved images. For the
planned 100-image approved collection, generate 67 additional candidates,
making 150 total. Fix acceptance rules, condition quotas and selection order
before scoring. Keep detector scores hidden during candidate selection.

Review duck identity, scene validity, visible-extent annotation and the intended
difficulty. Annotate accepted examples and review their labels, then approve them
into a versioned hard-example collection with source records and capture groups.
Retain rejected examples as feasibility evidence.

Freeze the first 55 approved images, then retain all 55 and add 45 to form the
100-image collection. Use baseline proposals for annotation after image
selection. Fine-tune SF55 and SF100 independently from the exact B0 weights,
each with a fresh optimiser. SF100 does not continue from SF55. Neither uses
real images in training batches, replay or augmentation sources. Match total
optimiser updates, schedule, effective batch size, resolution and ordinary
augmentation. The shared trainer draws 80 images per sampling epoch, giving
both runs 20 sampling epochs and 200 optimiser updates. Report their unequal
equivalent full-dataset passes and actual per-image exposure. Use the
[synthetic fine-tuning guide](synthetic-finetuning.md) for reviewed single-split
dataset preparation, the plan audit and the SF55/SF100 training commands.
Follow the [experiment procedure](experiments.md) before running them.

## Phase 3: Real-world evaluation

Freeze choices using validation before opening the real test set. Compare the
three models using the same protocol. Report ordinary and occluded
scene results, false detections on negatives, independent scene counts and failures.
Report generation and review effort as well as detector results. A small or
single-seed study supports a limited conclusion. See [evaluation](evaluation.md).

B0 versus either fine-tuned model measures change after extra synthetic
training; it does not isolate synthetic content from extra updates. SF100 versus
SF55 compares the larger nested collection under the matched update budget.
Any equal-epochs follow-up must be reported separately because it gives the
larger collection more total updates.

## Phase 4: Envisioned CI/CD retraining pipeline

The intended end product is a continuous integration and delivery (CI/CD)
retraining pipeline. It would queue low duck-confidence outputs and human- or
annotation-confirmed missed ducks, send them for human review and annotation, then
approve accepted examples into the hard-example collection.

Each approved synthetic collection version would trigger fine-tuning from a
recorded checkpoint. The pipeline would validate and log the candidate checkpoint, dataset
version, settings, metrics and failures. It would promote the candidate only when
predeclared validation and deployment checks pass, retaining the current checkpoint
when they fail.

Human approval controls training inputs, and the real validation set controls
promotion. Keep the held-out real test photographs, annotations and results out of
the feedback collection, retraining and promotion decisions. Use the test set only
for the frozen final evaluation described in Phase 3.
