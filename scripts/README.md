# Scripts

Keep thin command-line wrappers here. Reusable logic belongs in `src/hide_duck/`.
Scripts that require project environment settings must load `.env` explicitly
through `hide_duck.config.load_environment` or `load_config`.

`generate_occlusion_batch.py` prepares three candidate stages and delegates image
generation to the existing pinned FLUX.2 Mac runner:

- `--stage pilot`: 30 candidates, also the default stage.
- `--stage main`: 53 more candidates, bringing the first budget to 83 for 55 approvals.
- `--stage extension`: 67 more candidates after reviewing the first collection, bringing the total to 150 for 100 approvals.

Without `--run`, the wrapper only prints the plan. It does not write generation
outputs, download weights or generate images. Generation with `--run` requires
an Apple Silicon Mac. Public model weights do not require `.env` credentials.
See [the Mac instructions](../docs/flux2-klein-mac.md#generate-the-occlusion-experiment-collection).

The planned comparison is B0 against SF55 and SF100. Both fine-tuning
runs start independently from `checkpoints/baseline-20261006.pt`, use synthetic
training images only and retain the fixed 55-image collection inside the
100-image collection. New real photographs supply validation and sealed test
only. Use [the synthetic fine-tuning guide](../docs/synthetic-finetuning.md) for
the dedicated `hide_duck.detection.finetune plan` and `train` commands after
dataset preparation and independent review. The generation wrapper does not
train the detector, and available training commands do not establish a result.

