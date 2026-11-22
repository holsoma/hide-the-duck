# B0 and B1: diagnostic failures

**Provisional annotation evidence.**

80 images, 75 labelled instances, ten negative images and ten recorded groups. The sealed final test has not been used. B1 results appear only after training and evaluation have completed.

Existing detector default 0.25; not selected on diagnostic data. Provisional until a shared operating threshold is selected on real validation.

AP uses confidence 0.001 and a confidence sweep. Fixed counts use confidence 0.25, one-to-one matching at IoU 0.50, NMS IoU 0.70 and image size 640.

| Model | AP50 | AP50-95 | Precision | Recall | Missed ducks | False boxes | Negative images with false boxes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| B0 | 0.806 | 0.563 | 0.891 | 0.547 | 34 | 5 | 3/10 |

## Library 1 blue ducks

Seven Library 1 photographs contain digitally recoloured ducks. Shot 8 is the original empty shelf. The other nine groups contain 72 original images. All 80 labels come from v1. Independent annotation review is pending.

B0 detected 3 of the 7 labelled blue ducks at confidence 0.25. It missed 4 and produced 1 false box across the eight Library 1 images.

In production, teams update the diagnostic set frequently as requirements change or new cases appear in use. Library 1 illustrates a requirement to detect rubber ducks across colours. The blue duck belongs to the existing duck class and introduces a colour variation that B0 was not explicitly trained to recognise. Keeping each diagnostic version allows the team to compare successive detectors on the same images.

## Failure points by primary category

Each image has one primary category. Additional conditions can overlap. These differences do not isolate lighting, scale or occlusion as causes.

| Model | Category | Images | Objects | Recorded groups | Recall | Missed | False boxes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| B0 | ordinary | 20 | 20 | 10 | 0.950 | 1 | 2 |
| B0 | low-light | 10 | 10 | 10 | 0.600 | 4 | 0 |
| B0 | head-occluded | 10 | 10 | 10 | 0.200 | 8 | 0 |
| B0 | body-occluded | 10 | 10 | 10 | 0.400 | 6 | 0 |
| B0 | small-target | 10 | 10 | 10 | 0.100 | 9 | 0 |
| B0 | clutter | 5 | 5 | 5 | 0.800 | 1 | 0 |
| B0 | multiple-ducks | 5 | 10 | 5 | 0.500 | 5 | 0 |
| B0 | negative | 10 | 0 | 10 | n/a | 0 | 3 |

## Box placement and misses

A missed annotation is classed as poor placement when an unmatched prediction overlaps it at IoU 0.10 to below 0.50. Other misses have no such overlap. These are observations against the current labels, not established causes.

- B0: 0 missed instances with a poorly placed box; 34 missed instances without an overlapping prediction at this threshold.

## Annotation and grouping limits

- Ten recorded group IDs do not establish ten independent physical setups.
- Notes identify reused cafe setups, uncertain identities and one reflection exception.
- Conditions describe images, not individual ducks; categories are not isolated causes.
- Pending reviews remain pending. File validation is not human annotation approval.
- This is development data, not a sealed final test or deployment-frequency sample.

## Model and data identity

Diagnostic fingerprint: `00c966c23261a676ed29be078ca08cfa6e93f696b3f6e8f8f03fcb5e98308d4c`

Review counts: `{"pending": 80}`

- B0 checkpoint: `bf7ded987be2ebb2c67d2276d4c103ce059d9d1944d4d63452e05bae998cbe3d`; predictions: `c319b354d9b8f0af374945cb60e78f5bb21ded8c3d777b5e93c1501891893fb1`.
