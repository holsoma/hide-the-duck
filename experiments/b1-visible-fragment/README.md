# Can a change to the classification loss recover two missed ducks?

Original B1 placed a box over the labelled fragment under the bicycle cover and the one between the poles. The boxes overlapped their labels by 0.83 and 0.72 IoU respectively, above the required 0.50. Their confidence scores of 0.133 and 0.114 fell below the operating threshold of 0.25. Would giving small, correctly assigned duck examples more weight help either detection cross 0.25?

## Measured outcome and decision

All six fine-tuned models detected the labelled bicycle fragment, missed the labelled fragment between the poles and lost a previously correct detection behind a library shelf. This differs from the original synthetic-only run, which continued to miss both targets. Standard mixed training was already sufficient for the bicycle result. Doubling the loss lifted its score on every seed and introduced additional validation false boxes on every seed.

| Model | Seed | Bicycle score | Poles score | Original hidden-head hits kept | Diagnostic ducks / false boxes | Validation ducks / false boxes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| B1 | | 0.133 | 0.114 | 8/8 | 71/75 · 16 | 40/44 · 6 |
| Standard | 17 | 0.345 | 0.098 | 7/8 | 72/75 · 14 | 40/44 · 5 |
| Weighted | 17 | 0.392 | 0.112 | 6/8 | 71/75 · 17 | 40/44 · 8 |
| Standard | 42 | 0.368 | 0.108 | 7/8 | 72/75 · 10 | 40/44 · 5 |
| Weighted | 42 | 0.418 | 0.121 | 7/8 | 72/75 · 12 | 40/44 · 7 |
| Standard | 83 | 0.392 | 0.121 | 6/8 | 70/75 · 14 | 40/44 · 7 |
| Weighted | 83 | 0.439 | 0.134 | 6/8 | 71/75 · 18 | 40/44 · 10 |

Standard training at seed 42 looks attractive on aggregate. It found one more diagnostic duck, drew six fewer diagnostic false boxes and drew one fewer validation false box than B1. It still lost a previously detected hidden-head duck. The same loss appeared across all six runs. That is why the retained-detection check matters.

**What happened at the shelf?** The diagnostic photograph digitally recoloured a yellow duck blue. After scoring all six runs, we compared it with the original photograph using the same label. B1 scored the yellow and blue versions at 0.986 and 0.494. The six fine-tuned models still found the yellow original at 0.950 to 0.961. On the blue edit their scores fell to 0.120 to 0.210, below the 0.25 threshold, although their boxes still overlapped the duck at IoU 0.880 or higher. This comparison isolates a change within one photograph. Testing more colours and independent scenes would establish how often it repeats. [Individual measurements](shelf-colour.json) · [Case comparison](../../app/site/assets/fragment-cases.jpg)

Keep B1 in use and set the extra loss weighting aside. Have a second reviewer check both provisional target labels against the other shots in their capture groups. The bicycle label marks a narrow yellow strip and the poles label marks a blurred fragment. Any corrections belong in a new version of the diagnostic set. Then compare two 40-image synthetic batches with the standard loss. Keep 32 images in common. For the other eight, build a yellow and a blue version of the same partly hidden duck in each training scene. Include the sizes seen behind the poles and on the shelf. Match position, occluder, background, real training photos, seeds and update count across batches. Test whether the bicycle and shelf detections coexist and whether the result repeats on new capture groups.

## Training comparison

The earlier experiment compared original B1 with B1 fine-tuned on 40 synthetic images. It reduced diagnostic false boxes from 16 to 12 and recovered neither hidden duck. This follow-up asks a different question. Both training arms see the same 125 real training photos and the same revised 40 synthetic images. Only the classification loss differs within each pair.

| Component | Standard | Small-box weighted |
| --- | --- | --- |
| YOLO11n and initial weights | Released B1 | Released B1 |
| Classification loss for a matched positive with a small visible label | Standard binary cross-entropy with the detector's soft target | Twice that same loss term |
| Other classification terms, box losses, assignment and normalisation | Standard | Standard |
| Training budget per run | 2 epochs, 330 image presentations, 42 optimiser steps | Same |
| Seeds | 17, 42, 83 | 17, 42, 83, paired with the control |

At a 640 by 640 input, a box qualifies when its area after resizing and augmentation is at most 2,304 square pixels. The cutoff covers both diagnostic misses, about 50 by 24 pixels and 34 by 66 pixels. Small size is a proxy. A small fully visible duck can qualify and a large obscured duck can fall outside the cutoff.

Before random augmentation, 40 of the 117 labelled ducks in the real training photos met the cutoff. Only one of 21 labelled ducks in the revised synthetic batch met it. To reproduce the counts, take each training box's width times height in the dataset manifest and multiply by `(640 / max(image_width, image_height)) ** 2` before comparing with 2,304. The retained synthetic replacement reused part of a real training photo. It adds a different background around familiar foreground pixels.

The runner records the control's shuffled and augmented input batches and feeds those exact pixels, labels and sample order to its paired candidate. It checks their digests, starting weights and optimiser step counts. CPU regression tests compare the implementation with the pinned Ultralytics loss and check which gradients change. The final checkpoint after epoch two is scored for every run.

## How the decision is made

A run must recover the bicycle duck or the poles duck, retain the eight hidden-head ducks B1 already detected, reach at least 72 of 75 diagnostic ducks with at most 16 false boxes, and find at least 40 of 44 validation ducks with at most six false boxes. A recipe must pass on all three seeds to advance to a test on independent scenes. The model stays on B1 pending that test. If both recipes qualify, the standard loss takes priority unless the weighted loss recovers more target ducks in at least two pairs.

The 80 diagnostic images include seven digitally recoloured photos. The 50 real validation photos were previously used to select B1. The two misses informed the intervention and the cutoff. Three seeds check sensitivity to training randomness on fixed photos. They cannot tell us how often either failure occurs in new scenes. Comparing this follow-up directly with the synthetic-only run cannot isolate the effect of adding real photos because the training budget also changed.

[Fixed protocol](protocol.json) · [Training and evaluation](run.py) · [Loss implementation](fragment_loss.py) · [Regression tests](test_fragment_loss.py) · [Public results](../../app/site/assets/fragment-loss.json)

## Reproduce the comparison

From the repository root, use Python 3.11 or newer with the project's pinned baseline dependencies and a suitable PyTorch installation. This run used CUDA. An authenticated GitHub CLI with access to the project can fetch the three dataset releases. The two download commands below assume a fresh checkout. Skip them if the named real and diagnostic datasets are already installed.

```powershell
python -m pip install -e ".[baseline]"
python scripts/download_diagnostic.py --b1
python scripts/download_diagnostic.py
gh release download b1-targeted-40-annotated-v1 --repo holsoma/hide-the-duck --pattern b1-targeted-40-annotated.zip --dir outputs/b1-targeted-40-annotated
python experiments/b1-visible-fragment/prepare_revised.py
python experiments/b1-visible-fragment/run.py
python experiments/b1-visible-fragment/summarise.py --output outputs/b1-visible-fragment-paired/summary.json
```

The preparation script reconstructs the exact revised batch from the annotated release and the retained replacement in the repository. The runner verifies all three dataset fingerprints and the B1 checkpoint before training. Its default output directory is `outputs/b1-visible-fragment-paired`. The comparison, per-image matches, final checkpoints and paired input tensors are available there after a run.

To reproduce the explanatory figure, run `python experiments/b1-visible-fragment/case_figure.py`. For the separate shelf-colour check, run `python experiments/b1-visible-fragment/shelf_colour.py PATH_TO_ORIGINAL_CAMERA_JPEG --output outputs/b1-visible-fragment-paired/shelf-colour.json` and pass that JSON to the summary command using `--colour-check`. The script checks the camera file and diagnostic edit against their recorded SHA-256 digests. The registered release decision uses only the original diagnostic v2 and validation results.
