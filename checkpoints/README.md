# Duck detector checkpoints

## Original B1

The local detector uses [b1.pt](b1.pt), the original B1 trained on 125 real photos. The project retained this model after synthetic fine-tuning produced fewer diagnostic false boxes but recovered neither of the two targeted hidden ducks. [Comparison results](../app/site/assets/demo-run.json)

The SHA-256 of the original B1 weights is `00d06d2ed754f1ab1230cd199baf7b3dca2d3b40fb78a58e174fcaacca5ad48b`. On Windows, follow the [local model setup](https://holsoma.github.io/hide-the-duck/guide/#local-setup). To use B1 in an existing Python environment with the project’s baseline dependencies, run this command in the repository root.

```shell
python app/serve.py --checkpoint checkpoints/b1.pt --device auto
```

Open [the local detector](http://127.0.0.1:8000/detector.html) and select **Check connection**.

## October pilot

`baseline-20261006.pt` is an unchanged copy of the validation-selected `best.pt`
from the completed real-image baseline run:

- Source: `outputs/baseline/baseline-real-20261006T193453Z-5bf46642/train/weights/best.pt`
- SHA-256: `bf7ded987be2ebb2c67d2276d4c103ce059d9d1944d4d63452e05bae998cbe3d`
- Size: 5,456,346 bytes
- Model: YOLO11n detection, one class (`0: duck`)
- Training: 27 completed epochs, 45 training and 10 validation photographs
- Run: [W&B y9c7q3bn](https://wandb.ai/monkeyyey-singapore-institute-of-technology/hide-the-duck/runs/y9c7q3bn)

The checksum matches the pilot run's `validation.json` and saved training summary. Both checkpoint files stay in the repository. GitHub Pages serves the detector interface and local Python loads the weights for inference.
