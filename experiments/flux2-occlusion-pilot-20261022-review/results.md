# FLUX.2 occlusion pilot: review on 22 October 2026

The first pilot generated 30 files, but did not establish reliable control of
occlusion. Stop before the 53-image main stage. Test the revised six-image
controlled probe before generating another full pilot.

This is a visual feasibility review, not dataset approval or detector
evaluation. All 30 candidates remain `generated_unreviewed`. No approved
synthetic dataset, measured visible-area fraction or detector improvement is
reported here. No original image, prompt or generation manifest was changed
as part of this review.

## Recorded inputs and integrity checks

Local evidence is retained under
`outputs/generator/flux2-occlusion-pilot-20261022T060857704375Z/`.
The batch plan and per-reference manifests record six candidates for each of
partial occlusion, heavy occlusion, multiple ducks, no duck and ordinary views.
Ten original real training images supplied the references, drawn from two
capture groups. Ten reference images do not represent ten independent scenes.

The audit verified all 30 PNG hashes against their per-reference manifests,
the case IDs, seeds and prompts against the batch plan, and the reference
checksums and group IDs against the local original dataset. The recorded
dataset-manifest hash also matches. This confirms file identity and recorded
settings, not image validity or annotation quality.

The 30 recorded generation calls total 829.1 seconds, with median 29.11 seconds
and range 21.0 to 29.8 seconds. These are per-image call measurements, not
end-to-end batch time, review effort or a benchmark for the unrun probe.

| Recorded item | SHA-256 or identifier |
| --- | --- |
| `batch-plan.json` | `ddc39fa796ae85525f077f73449c1a80a94632228b81ac12119bd9173d016d1a` |
| Original dataset manifest | `fa01ce301de2a8dd3b1e297c41f46d54cfa38e5192c8f0842c0aa81372e7bc08` |
| Generator | `black-forest-labs/FLUX.2-klein-4B`, community 4-bit conversion |
| Quantised model revision | `860e87183ceb29e39627c0612ebd66d8ea66e68c` |

Raw PNGs and manifests remain local. This report does not publish the full
image batch, copy personal filesystem paths or turn generated files into
approved training data.

## Visible failures and unresolved cases

The contact sheets and key full-resolution images show these issues:

| Candidates | Observation and review implication |
| --- | --- |
| `partial-001`, `partial-003`, `heavy-003`, `heavy-005`, `heavy-006` | The duck is on a book or box instead of being hidden behind it. A support surface is not an occluder merely because the prompt named that object. |
| `heavy-001`, `heavy-002` | A mug visibly hides part of the duck's body. These are actual occlusion candidates, but independent reviewers must determine severity and visible box extent. No numeric hidden fraction was measured. |
| `partial-006` | The output combines a duck with a yellow mug-like block and a large numeral 1. The result has malformed target geometry and should be flagged for review rather than assumed to be a valid occluded duck. |
| `multiple-002` | One duck is visible although the prompt requests two. The requested count is not an annotation. |
| `multiple-003`, `multiple-005` | Two ducks are visible although each prompt requests three. Other multi-duck outputs also do not reliably provide the requested occlusion. |

`partial-003`, `partial-006` and `heavy-005` explicitly request overhead views.
That camera choice conflicts with the intended effect of a foreground object
hiding the duck's body. The original prompts also vary scene, target size,
viewpoint, lighting and occluder together, making failures difficult to diagnose.

The sixth source reference, image ID
`3731dcf3d941326cdedcfa40b956ca95beb848635b39338019b15e7b743e8043`,
shows a duck on a yellow block marked 1. `partial-006` uses that reference and
also contains a yellow block-like form and numeral 1. Reference-context
carry-over is a plausible explanation, inferred from their visual similarity.
It is not a demonstrated causal result. A matched full-reference versus
cropped-reference probe is needed to test that explanation.

Selected file identities for later reconciliation:

| Candidate | PNG SHA-256 |
| --- | --- |
| `partial-006`, seed 640006 | `a8d27eac19e5d08dd13c9c33151dd7f2325b0ea57c188d174a3f05adb150abac` |
| `heavy-001`, seed 640007 | `99bf4e4726af9816504cd64a022dbff8227b4c71340faa0040b1ef709be6b47b` |
| `heavy-002`, seed 640008 | `906131eeaaf1af3b4cf0c60b84ac511d933b6ff7eb7bf840877715a37d08f505` |
| `multiple-002`, seed 640014 | `c01eb9e4a9ec8173ac4df2433b86729586de7d1f445e0bd937be92bf62f4c28c` |

## Revised check before bulk generation

Use the [controlled occlusion probe](../../docs/flux2-klein-mac.md#controlled-occlusion-probe)
with three partial and three heavy cases. It fixes a straight-on camera, plain
wooden table, medium target size and opaque upright card between camera and
duck. Its default reference is a padded crop around an existing training duck,
with original-source checksums, group and crop coordinates preserved.

Use new case IDs, seeds and directories. The old pilot remains a separate
prompt-revision record. The probe is not a mask or inpainting operation and
does not guarantee that the model will obey the new geometry.

As a practical initial gate, require at least two of three usable partial cases
and two of three usable heavy cases, then repeat with a second reference before
returning to a full pilot. Review actual foreground overlap, duck identity,
count and visible-extent annotation with detector scores hidden. This gate is
a diagnostic decision, not a statistically established acceptance rate.

The approved collection targets remain 55 and 100 images. The original
83/150-candidate allowances assumed a much better usable-condition yield than
this pilot supports. Do not promise those totals will fill the quotas. After
the probe gate, measure review yield by actual condition and revise candidate
budgets transparently. Do not lower review rules or replace frozen members of
an approved 55-image set to reach the 100-image target. No such approved set
exists from this pilot.
