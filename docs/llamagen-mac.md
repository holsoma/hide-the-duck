# LlamaGen on an Apple Silicon Mac

This is the reproducible Week 1 generator path. It keeps the upstream FoundationVision LlamaGen
checkout and model weights outside this repository. The runner selects CUDA, MPS or CPU
automatically. On Apple Silicon, PyTorch uses MPS and may fall back to CPU for unsupported operations.

## Setup

From the project root on macOS:

```bash
chmod +x scripts/setup_llamagen_mac.sh scripts/run_llamagen_mac.sh
./scripts/setup_llamagen_mac.sh
```

The script requires `python3.11`. Check it before starting:

```bash
python3.11 --version
```

The setup clones the LlamaGen code from GitHub, then downloads the VQ tokenizer and 256px
`t2i_XL_stage1_256.pt` weights from the `peizesun/llamagen_t2i` Hugging Face model repository,
alongside the local Flan-T5-XL text encoder.

## Generate the fixed feasibility batch

```bash
./scripts/run_llamagen_mac.sh
```

The runner selects MPS automatically on Apple Silicon. If MPS crashes, use the working CPU path
explicitly:

```bash
LLAMAGEN_DEVICE=cpu ./scripts/run_llamagen_mac.sh
```

Outputs go to `outputs/generator/llamagen-xl-256/`. The folder contains five candidate PNGs and a
manifest with prompts, seeds, device, generation time and CUDA memory when available. On MPS,
`peak_gpu_memory_mb` is `null`; record the Mac's memory pressure or process peak from Activity Monitor.

The manifest also records the checkpoint and tokenizer paths, software versions, prompt-file hash,
sampling settings, left-padding status and whether MPS fallback was enabled.

The images are raw candidates. Do not train on them until two reviewers record validity, annotation
feasibility, plausibility, hard-example relevance, diversity and an accept or reject decision.

This is a feasibility runner, not a training script. It does not fine-tune LlamaGen, use test images
or alter the upstream checkout.
