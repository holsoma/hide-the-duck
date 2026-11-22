# Diagnostic v2 with blue ducks in Library 1

Seven Library 1 photographs contain digitally recoloured ducks. Shot 8 is the original duck-free control. The other nine capture groups contain the same 72 photographs as v1. All 80 annotation files retain their original bytes. The manifest identifies each edited image, its v1 parent and the original capture. Independent annotation review is pending.

On 23 November 2026 B0 detected 41 of 75 labelled ducks at confidence 0.25 and matching IoU 0.50. It missed 34 and produced five false boxes, including false detections on three of ten negative images. Precision was 89.1%, recall was 54.7%, AP50 was 80.6% and AP50–95 was 56.3%.

B0 detected three of seven blue ducks in Library 1. On v1 it detected six of seven yellow ducks. The additional misses were shots 3 (low light), 4 (head hidden) and 6 (small target). B0 missed shot 5 and made one extra prediction on shot 2 in both runs. All predictions on the 73 identical images matched between runs. These observations cover one edited group.

Extract the dataset ZIP into `data/diagnostic` and use `v2/data.yaml`. The report ZIP contains an HTML report, 80 overlays, predictions and per-image results. The dataset fingerprint is `00c966c23261a676ed29be078ca08cfa6e93f696b3f6e8f8f03fcb5e98308d4c`.

[Diagnostic gallery](https://holsoma.github.io/hide-the-duck/diagnostic.html) · [CoreWeave report](https://wandb.ai/monkeyyey-singapore-institute-of-technology/hide-the-duck/reports/Hide-the-Duck:-B0-and-B1-diagnostic-failures--VmlldzoxODMxNjczNA==) · [Original v1 release](https://github.com/holsoma/hide-the-duck/releases/tag/diagnostic-80-v1)
