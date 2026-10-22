# Saved baseline checkpoint

`baseline-20261006.pt` is an unchanged copy of the validation-selected `best.pt`
from the completed real-image baseline run:

- Source: `outputs/baseline/baseline-real-20261006T193453Z-5bf46642/train/weights/best.pt`
- SHA-256: `bf7ded987be2ebb2c67d2276d4c103ce059d9d1944d4d63452e05bae998cbe3d`
- Size: 5,456,346 bytes
- Model: YOLO11n detection, one class (`0: duck`)
- Training: 27 completed epochs, 45 training and 10 validation photographs
- Run: [W&B y9c7q3bn](https://wandb.ai/monkeyyey-singapore-institute-of-technology/hide-the-duck/runs/y9c7q3bn)

The checksum matches the run's `validation.json` and the website's saved training
summary. This checkpoint and this README are the only files tracked in this
directory. The checkpoint is excluded from the static website export.

After installing the [baseline dependencies](../docs/baseline.md#install-on-the-mac),
run from the repository root:

```bash
python app/serve.py --checkpoint checkpoints/baseline-20261006.pt --device auto
```

Open [the local detector](http://127.0.0.1:8000/detector.html).
