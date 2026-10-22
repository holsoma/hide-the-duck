# Scripts

Keep thin command-line wrappers here. Reusable logic belongs in `src/hide_duck/`.
Scripts that require project environment settings must load `.env` explicitly
through `hide_duck.config.load_environment` or `load_config`.

`generate_occlusion_batch.py` prepares the 30-candidate pilot or the remaining
270-candidate main batch and delegates image generation to the existing FLUX.2
Mac runner. Its default is a dry run. It uses public model weights and does not
require `.env` credentials. See [the Mac instructions](../docs/flux2-klein-mac.md#generate-the-occlusion-experiment-collection).

