# SDXL image-conditioned Mac feasibility trial

Status: workflow prepared; no SDXL generation performed. Run from the repository root on an Apple Silicon Mac with arm64 Python 3.11. Use one real rubber-duck image from the **training** split, with team ownership or documented permission. Do not use validation or test images, test-derived prompts or test results. Record its stable source ID. The reference is passed as `ip_adapter_image`; this is text-to-image with image conditioning. An optional image-to-image starting scene would be a *different* `image` input and is not used in this trial.

The [Diffusers IP-Adapter guide](https://huggingface.co/docs/diffusers/using-diffusers/ip_adapter) documents SDXL plus `ip-adapter-plus_sdxl_vit-h.safetensors`, `load_ip_adapter`, `set_ip_adapter_scale` and `ip_adapter_image`. The [Apple Silicon guide](https://huggingface.co/docs/diffusers/optimization/mps) requires arm64 Python and advises one image at a time. Its general advice to use attention slicing under memory pressure does not apply here: [Diffusers issue 7263](https://github.com/huggingface/diffusers/issues/7263) records that enabling attention slicing after loading IP-Adapter replaces its attention processor and causes the `tuple`/`shape` error. The runner therefore leaves attention slicing disabled. The [SDXL base model card](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0) lists OpenRAIL++ terms; the [IP-Adapter model card](https://huggingface.co/h94/IP-Adapter) lists Apache 2.0. Read their full licence terms before any distribution or training use. Source-image ownership, consent, permitted derivative use, and restrictions from any other dataset licence remain to be checked by the project owner. The model cards' licence labels alone do not clear those questions.

SDXL and the adapter plus image encoder require several GB of download and substantial unified memory at 1024 px. No minimum Mac memory or speed is guaranteed. Watch Activity Monitor memory pressure. Record any sampled process memory separately as an observation, not a peak MPS allocation. The manifest reports MPS peak memory as unavailable. If MPS fails or swaps, try explicit CPU in a fresh output directory; expect it to be slow. Do not enable an unrecorded fallback.

## Exact Mac commands

The first block installs Python packages but does not download model weights. Put the private reference outside Git, for example under `data/`, and substitute its real source ID. The runner refuses an existing output directory.

```bash
python3.11 -m venv .venv-sdxl
source .venv-sdxl/bin/activate
python -m pip install --upgrade pip
python -m pip install 'torch>=2.2,<3' 'diffusers>=0.35,<1' 'transformers>=4.40,<6' 'accelerate>=0.30,<2' 'huggingface-hub>=0.30,<2' 'Pillow>=10,<13' safetensors
export HF_HOME="$HOME/.cache/huggingface"
export DUCK_REFERENCE='data/train/<permitted-rubber-duck-image>.jpg'
export DUCK_SOURCE_ID='<stable-train-image-id>'
export SDXL_REVISION="$(python -c 'from huggingface_hub import HfApi; print(HfApi().model_info("stabilityai/stable-diffusion-xl-base-1.0").sha)')"
export ADAPTER_REVISION="$(python -c 'from huggingface_hub import HfApi; print(HfApi().model_info("h94/IP-Adapter").sha)')"
python scripts/sdxl_ip_adapter_mac.py --reference "$DUCK_REFERENCE" --source-id "$DUCK_SOURCE_ID" --model-revision "$SDXL_REVISION" --adapter-revision "$ADAPTER_REVISION"
```

Inspect the printed revisions and licences, then run the fixed five-image batch. The first run downloads pinned model snapshots to `HF_HOME`, not to Git. Keep these revision values to repeat the run. Record the shell output and any load failure.

```bash
python scripts/sdxl_ip_adapter_mac.py --reference "$DUCK_REFERENCE" --source-id "$DUCK_SOURCE_ID" --model-revision "$SDXL_REVISION" --adapter-revision "$ADAPTER_REVISION" --device mps --run
```

Explicit CPU alternative, using a new directory:

```bash
python scripts/sdxl_ip_adapter_mac.py --reference "$DUCK_REFERENCE" --source-id "$DUCK_SOURCE_ID" --model-revision "$SDXL_REVISION" --adapter-revision "$ADAPTER_REVISION" --device cpu --output-dir outputs/generator/sdxl-ip-adapter-feasibility-cpu --run
```

Raw PNGs and `manifest.json` are under `outputs/generator/sdxl-ip-adapter-feasibility/`, which Git ignores. The manifest records source ID and SHA-256, prompt-file SHA-256, exact model and adapter commits, adapter weight SHA-256, seeds, settings, file hashes, sizes, timings, actual device and software versions. Paths to the private reference and home directory are omitted. Check that the model snapshot and image encoder loaded at the recorded adapter revision on the Mac. Confirm five 1024 × 1024 PNGs and two independent reviews. Keep raw files out of Git. Do not treat a `generated_unreviewed` manifest as an acceptance decision.

If a run fails after creating its output directory, preserve that directory and its partial manifest. Retry with `--output-dir outputs/generator/sdxl-ip-adapter-feasibility-retry1` (or another unused name). Do not delete or overwrite failed-run evidence. A code change or new output directory means the retry is a distinct run.

## If the reference scene dominates

### Run just one desk-clutter image

The runner also accepts `--case small-clutter`. Add `--prompt "..."` to override
that case's text for a separately recorded exploratory run; its seed remains 62002.
The prompt JSON and previous runs are not modified. The dry run prints the selected
prompt, and the generation manifest records the actual prompt and its override source.

Activate the existing `.venv-sdxl`, not `.venv-flux`. For example:

```bash
python scripts/sdxl_ip_adapter_mac.py \
  --reference ../ref_duck.jpg \
  --source-id duck_ref_01 \
  --model-revision 462165984030d82259a11f4367a4eed129e94a7b \
  --adapter-revision 018e402774aeeddd60609b4ecdb7e298259dc729 \
  --case small-clutter \
  --prompt "A realistic wide photograph of a cluttered student desk in a furnished room, with notebooks, pens, a laptop, cables and a cup. Exactly one small yellow plastic rubber duck with an orange bill and black eyes among the stationery, under one fifth of the image width. Detailed room background." \
  --device mps \
  --ip-adapter-scale 0.35 \
  --output-dir "outputs/generator/sdxl-small-clutter-$(date +%Y%m%d-%H%M%S)" \
  --run
```

This single-image command is dry-run tested. It uses a new prompt and lower adapter
scale than the original batch, so it does not isolate the effect of either change.
There is no promise that SDXL will obey the scene or scale instruction. Remove `--run`
to inspect the selected prompt without generating or downloading weights.

The `ip_adapter_image` conditions on the entire photo. A black backdrop and reflection can therefore recur in all candidates. Prepare a separate reference that tightly frames the rubber-duck toy, excludes its reflection, and uses a plain, non-reflective background. A transparent PNG is not required. This runner converts the supplied reference to RGB, so do not rely on transparency to remove the background; flatten any transparent image onto a neutral background before use. Keep the original reference and record the new file's source ID and hash through the manifest.

For one exploratory follow-up, use the same five prompts and seeds with the cleaned reference and a lower image-conditioning scale. Diffusers documents that reducing IP-Adapter scale allows text to influence the result more. Changing both the reference and scale together will not isolate which change helped. This is a new run, not a replacement for the first batch:

```bash
export DUCK_REFERENCE='data/train/<cleaned-permitted-rubber-duck-reference>.jpg'
export DUCK_SOURCE_ID='<stable-source-id-for-cleaned-reference>'
python scripts/sdxl_ip_adapter_mac.py --reference "$DUCK_REFERENCE" --source-id "$DUCK_SOURCE_ID" --model-revision "$SDXL_REVISION" --adapter-revision "$ADAPTER_REVISION" --device mps --ip-adapter-scale 0.35 --output-dir outputs/generator/sdxl-ip-adapter-feasibility-clean-reference --run
```

Check whether the named surroundings and hard cases appear. If the toy identity disappears, record the failure instead of tuning against test data. Revise prompts only as a separately recorded follow-up. No model fine-tuning is needed for this diagnostic.

If the outputs show a duck but omit the requested scene, count the named hard case as absent in the review. Repeated prompt changes do not establish that text-to-image can place the toy reliably. The [Diffusers IP-Adapter guide](https://huggingface.co/docs/diffusers/using-diffusers/ip_adapter) also documents image-to-image, where `image` is a starting scene and `ip_adapter_image` is the separate toy reference. A later scene-conditioned or inpainting trial would need permitted **training-split** scenes, separate manifests, and its own decision rule. It must not replace or overwrite this text-to-image trial.
