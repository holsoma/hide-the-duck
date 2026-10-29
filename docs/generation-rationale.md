# Reasons for choosing generation conditions

Each generation batch should explain which detector errors it is intended to
address and why its conditions were chosen. Record the reasoning before
generation, then add the outcome after evaluation.

The detector has one class, `duck`. Low lighting, head occlusion, colour and
small size are conditions within that class. An image or duck can have several
condition tags. Use these tags to explain the generation choices without
changing the detector's class labels.

## What the current evidence establishes

The [generator evidence](generator-evidence.md) and
[occlusion pilot review](../experiments/flux2-occlusion-pilot-20261022-review/results.md)
record whether generated images contain recognisable ducks and the requested
conditions. They do not establish that low lighting or head occlusion is a
measured weakness of the real-image baseline. The existing occlusion recipe
therefore remains a hypothesis about useful training conditions until a
detector error analysis supports it.

A generator failing to hide a duck's head and a detector failing to detect a
real duck with its head hidden are different observations. Record them
separately.

## One note for each proposed condition

Copy the [generation rationale template](../experiments/template/generation-rationale.md)
into the experiment directory. Complete one note per proposed condition, with
links to the predictions and reviewed annotations that support it.

1. **Observation:** describe the error, the affected condition and its frequency.
   Record the model, dataset version, evaluation settings, image IDs and capture
   groups so another person can check the finding.
2. **Comparison:** count errors among all evaluated ducks with the condition,
   including correctly detected ducks. Compare with suitable examples without
   the condition. Record independent scene counts as well as object counts.
3. **Possible explanation:** state what might explain the difference and which
   other factors could account for it. An association does not establish a cause.
4. **Generation decision:** specify what to generate, what to vary, the proposed
   quantity and why that allocation is justified by the evidence and budget.
5. **Follow-up:** state which real development or validation results would support
   the explanation, then record what happened after fine-tuning.

"Most missed ducks were in dim scenes" alone is insufficient: most evaluated
ducks might also have been in dim scenes. Record the missed-duck rate in each
condition. Low confidence can flag an image for review, but errors must be
checked against reviewed labels. Include missing boxes and confident false
detections. For false detections on no-duck photographs, use a separate count
and denominator such as false boxes per image.

Record head visibility per duck, using a stable annotation identifier or a
versioned box index. An image containing one visible head and one hidden head
cannot assign both ducks to the same head-visibility condition. Keep uncertain
identity separate, and follow the existing visible-extent annotation rules.
Overlapping condition groups must not be added as though they were disjoint.

## Example notes

These are examples of wording, not findings from the current detector. Replace
the bracketed fields with measured counts and evidence links before using them
as experiment conclusions.

### Low lighting

> On [real development dataset version], B0 missed [a] of [n] ducks in low
> lighting across [g] capture groups, compared with [b] of [m] ducks in adequate
> lighting across [h] groups, using the same evaluation settings. Examples and
> predictions are linked at [evidence].
>
> Low lighting may contribute to these errors. The affected ducks also tend to
> be [other observed condition], so we have not isolated lighting as the cause.
> We will generate [quantity] dimly lit scenes using eligible training
> references, varying background, duck colour and size. Include comparable
> adequately lit cases to examine whether the effect depends on lighting.
> Review that the ducks remain identifiable. After fine-tuning, compare recall
> on the fixed real low-light and adequately lit validation groups, and check
> false detections on no-duck photographs.

### Head occlusion

> On [real development dataset version], B0 missed [a] of [n] identifiable ducks
> with their heads hidden across [g] capture groups, compared with [b] of [m]
> ducks with visible heads across [h] groups. The comparison uses per-duck
> visibility labels and shared evaluation settings. Examples and predictions
> are linked at [evidence].
>
> One explanation is that the detector relies heavily on head features. Greater
> overall occlusion or smaller visible targets could also explain the result.
> We will generate [quantity] scenes where an opaque object hides the head but
> enough of the duck remains visible for reliable identification. Include
> comparable body-occluded cases with visible heads, keeping target size and
> overall visibility as similar as practical. Review the actual outputs rather
> than assuming the prompts were followed. Evaluate head-hidden and
> head-visible ducks separately on real validation data after fine-tuning.

## Use and record the decision

Use real development evidence for failure discovery. Keep the sealed test out
of these notes, prompts and generation decisions. For a new diagnostic
collection, assign independent capture groups to development before examining
detector results; do not move existing sealed-test groups into development.
Results from original training images describe training behaviour, not unseen
scene performance. Keep generator reference images eligible under the
[current workflow](diagnostic-workflow.md).

Condition selection happens before candidate generation. Candidate acceptance
still checks recognisability, scene validity, actual condition and annotation
quality under the recorded selection rules. Finding a real weakness does not
justify accepting malformed generated images or selecting generated images
solely because B0 misses them.

Link each rationale ID to its prompt cases and generation manifest. Keep the
original reasoning when adding outcomes, including no improvement or losses
elsewhere. If evidence is insufficient, record the condition as an exploratory
hypothesis or collect more real examples before allocating a large batch.
Use the [current diagnostic-led workflow](diagnostic-workflow.md) for the B1
comparison. The earlier SF55/SF100 design remains historical evidence.
