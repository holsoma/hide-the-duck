# ComfyUI blue-duck reference edit

**Run date** 22 October 2026 · **Status** Two generation runs completed

We tested whether FLUX.2 Klein could turn the body of the yellow toy duck blue
while keeping its pose, orange beak, eyes, printed markings and surroundings
recognisable. We then increased the reference resolution to see whether the
edit held up better on visual inspection.

## Reproduce the edit

1. Install [ComfyUI](https://docs.comfy.org/installation/manual_install).
   The runs used ComfyUI Desktop 1.1.7 and Python 3.12.11 on an Apple M4
   with 16 GB unified memory. The recorded core was
   [ComfyUI 0.42.0 at `1a82e6d`](https://github.com/Comfy-Org/ComfyUI/tree/1a82e6d01f395b43275c77acd289af1eb7090bb9).
   Allow about 5.44 GB for the three weights, plus runtime and swap space.
2. Install [ComfyUI-GGUF at `6ea2651`](https://github.com/city96/ComfyUI-GGUF/tree/6ea2651e7df66d7585f6ffee804b20e92fb38b8a)
   under `custom_nodes/ComfyUI-GGUF`. In a manual installation, run
   `python -m pip install -r custom_nodes/ComfyUI-GGUF/requirements.txt`
   from the ComfyUI root with the Python environment that runs ComfyUI.
3. Place the model files below in the listed folders under the ComfyUI
   workspace. Restart ComfyUI so the loaders can discover them.
4. Open [the 768 × 1024 workflow](workflows/blue-duck-768x1024.json) in
   ComfyUI. In **Load Image**, upload the repository's
   [yellow reference](../../app/site/assets/gallery/clear-view.jpg).
   Its saved input name is `hide-duck-training-reference.jpg`.
   Select the uploaded file in the node if the name differs.
5. Click **Run**. The higher-resolution workflow uses a batch size of 1 and
   saves to `output/hide-duck/colour-blue-higher-res_*.png`. To reproduce
   the first run, open [the 480 × 640 workflow](workflows/blue-duck-480x640.json)
   with the same reference and model files.

| Workspace path | Exact download | SHA-256 |
| --- | --- | --- |
| `models/unet/flux-2-klein-4b-Q4_K_M.gguf` | [FLUX.2 Klein 4B Q4_K_M](https://huggingface.co/unsloth/FLUX.2-klein-4B-GGUF/resolve/0084d1df98e2e2137fe776d55170bc4792ec1d66/flux-2-klein-4b-Q4_K_M.gguf) | `0b25d143c8469b342bc5af3bce92b783bf6b0636d285f7b2f75e38af63af9a15` |
| `models/text_encoders/Qwen3-4B-Q4_K_M.gguf` | [Qwen3 4B Q4_K_M](https://huggingface.co/unsloth/Qwen3-4B-GGUF/resolve/22c9fc8a8c7700b76a1789366280a6a5a1ad1120/Qwen3-4B-Q4_K_M.gguf) | `f6f851777709861056efcdad3af01da38b31223a3ba26e61a4f8bf3a2195813a` |
| `models/vae/flux2-vae.safetensors` | [FLUX.2 Klein VAE](https://huggingface.co/Comfy-Org/Flux-2-Klein-4B/resolve/5f526678002e43af5551dadb73ce2e8c91b43afe/split_files/vae/flux2-vae.safetensors) | `868fe7b343cc8f3a19dbcfcafbc3d5f888802be3f89bd81b65b3621a066ce8f3` |

The graph adapts the [official FLUX.2 Klein 4B distilled image-edit workflow](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_flux2_klein_image_edit_4b_distilled.json)
with GGUF loaders. The 900 × 1200 training reference has SHA-256
`46222490f8c817ead8654205208a53249ac1ce766415d02c988715bb08dfb12b`.
ComfyUI derives the output dimensions from the resized reference through
`GetImageSize`. Both workflows use the `flux2` text encoder type,
Lanczos resizing, four Euler steps, CFG 1.0 and fixed seed `62001`.
The [Mac batch runner](../../docs/flux2-klein-mac.md) is also available for
offline generation and uses a different quantization and runtime.

## Results

| Run | Reference resize | Actual output | Wall time |
| --- | ---: | ---: | ---: |
| First pass | 0.30 MP | 480 × 640 | 6 min 50 s |
| Higher resolution | 0.75 MP | 768 × 1024 | 9 min 48 s |

Both runs produced one blue duck with a recognisable pose, orange beak, dark
eyes and the same overall setting. The higher-resolution result looked smoother
on the body and the printed lettering appeared sharper on visual inspection.
The source photo also contains visible texture. This was a single-reference
comparison with a fixed seed and no quantitative noise measurement.

The run outputs are recorded here by filename and SHA-256 for matching future
artefacts.

| Saved output | SHA-256 |
| --- | --- |
| `colour-blue_00001_.png` | `82dce9d5571a11a0baeb393c9a67d5a49df69a70891e6857be6064d578d3301e` |
| `colour-blue-higher-res_00001_.png` | `68732b9de39009649d8da0ec54ca95907e838b5f681d2cb94ff5add834653c73` |

## B1 follow-up

This is exploratory generator evidence. Both outputs are pending dataset
acceptance and the run measured no detector effect. After B1 is scored,
use the [diagnostic workflow](../../docs/diagnostic-workflow.md) to identify
recurring failures across real development groups. Check the existing reviewed
pool first and generate only missing cases with a recorded
[rationale](../../docs/generation-rationale.md). Use training-eligible source
photos and record the reference, workflow, prompt, seed, candidate IDs and
review decision. Review the actual condition and boxes before including any
accepted synthetic image in a versioned training batch. Keep the sealed
final test isolated from generation and candidate selection.
