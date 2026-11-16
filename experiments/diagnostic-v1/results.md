# B0 and B1: diagnostic failures

**Provisional annotation evidence.**

80 images, 75 labelled instances, ten negative images and ten recorded groups. The sealed final test has not been used. B1 results appear only after training and evaluation have completed.

Existing detector default 0.25; not selected on diagnostic data. Provisional until a shared operating threshold is selected on real validation.

AP uses confidence 0.001 and a confidence sweep. Fixed counts use confidence 0.25, one-to-one matching at IoU 0.50, NMS IoU 0.70 and image size 640.

| Model | AP50 | AP50-95 | Precision | Recall | Missed ducks | False boxes | Negative images with false boxes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| B0 | 0.828 | 0.580 | 0.898 | 0.587 | 31 | 5 | 3/10 |

## Failure points by primary category

Each image has one primary category. Additional conditions can overlap. These differences do not isolate lighting, scale or occlusion as causes.

| Model | Category | Images | Objects | Recorded groups | Recall | Missed | False boxes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| B0 | ordinary | 20 | 20 | 10 | 0.950 | 1 | 2 |
| B0 | low-light | 10 | 10 | 10 | 0.700 | 3 | 0 |
| B0 | head-occluded | 10 | 10 | 10 | 0.300 | 7 | 0 |
| B0 | body-occluded | 10 | 10 | 10 | 0.400 | 6 | 0 |
| B0 | small-target | 10 | 10 | 10 | 0.200 | 8 | 0 |
| B0 | clutter | 5 | 5 | 5 | 0.800 | 1 | 0 |
| B0 | multiple-ducks | 5 | 10 | 5 | 0.500 | 5 | 0 |
| B0 | negative | 10 | 0 | 10 | n/a | 0 | 3 |

## Box placement and misses

A missed annotation is classed as poor placement when an unmatched prediction overlaps it at IoU 0.10 to below 0.50. Other misses have no such overlap. These are observations against the current labels, not established causes.

- B0: 0 missed instances with a poorly placed box; 31 missed instances without an overlapping prediction at this threshold.

## Annotation and grouping limits

Amos confirmed checking all 80 annotations on 16 November 2026. The draft notes are historical; independent review is still pending.

- Ten recorded group IDs do not establish ten independent physical setups.
- Notes identify reused cafe setups, uncertain identities and one reflection exception.
- Conditions describe images, not individual ducks; categories are not isolated causes.
- Pending reviews remain pending. File validation is not human annotation approval.
- This is development data, not a sealed final test or deployment-frequency sample.

## Model and data identity

Diagnostic fingerprint: `2cc4100107f6dc62bcbc28e235743697f416e04cac874ab25688b0acf7aab7ca`

Review counts: `{"pending": 80}`

- B0 checkpoint: `bf7ded987be2ebb2c67d2276d4c103ce059d9d1944d4d63452e05bae998cbe3d`; predictions: `36e39608cd88f5127df2ef0256270324dc35f68790894ad219fca7f6b344593f`.
