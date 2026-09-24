# LlamaGen stage-two 512 px Mac trial

This is a separate follow-up feasibility trial. It does not replace or revise the failed 256 px
stage-one trial in `experiments/week1-llamagen-feasibility/`. The 512 px run tests whether the
official stage-two checkpoint can produce plausible, recognisable and boxable rubber ducks for
named detector hard cases. Higher resolution is a hypothesis, not an expected improvement.

## Upstream configuration check

FoundationVision's official `autoregressive/sample/sample_t2i.py` uses
`latent_size = image_size // downsample_size`, `block_size = latent_size ** 2`, generates
`latent_size ** 2` image tokens, and decodes with `[batch, codebook_embed_dim, latent_size,
latent_size]`. The official README specifically pairs `t2i_XL_stage2_512.pt` with
`--gpt-model GPT-XL --image-size 512`. With the official VQ-16 tokenizer and downsample factor 16,
the runner therefore sets image size 512, latent size 32, GPT block size 1,024, generated token
count 1,024, and decoder shape `[1, 8, 32, 32]` for each one-image prompt. The earlier repository
runner hard-coded 16 × 16 latents, 256 tokens and 256 px output; it is not used by this trial.

Official sources checked on 24 September 2026:

- [LlamaGen README and documented stage-two sampling command](https://github.com/FoundationVision/LlamaGen)
- [Official text-to-image sampler](https://github.com/FoundationVision/LlamaGen/blob/main/autoregressive/sample/sample_t2i.py)
- [Official GPT model implementation](https://github.com/FoundationVision/LlamaGen/blob/main/autoregressive/models/gpt.py)
- [Official LlamaGen code licence](https://github.com/FoundationVision/LlamaGen/blob/main/LICENSE)
- [Official Hugging Face checkpoint repository](https://huggingface.co/peizesun/llamagen_t2i)
- [Google Flan-T5-XL model card](https://huggingface.co/google/flan-t5-xl)

The LlamaGen main `LICENSE` is MIT and its README says most of the project is MIT-licensed, with
some portions under separate licences. The checkpoint repository lists MIT. Flan-T5-XL lists
Apache 2.0. These are the published declarations, not project legal clearance. The checkpoint card
does not separately explain rights or restrictions for the stage-two model's reported internal
training data. Third-party code portions and generated output rights have not been individually
cleared here. Record a project-owner licence decision before using any output in a dataset. No trial
output is approved training data by default. The runner records SHA-256 hashes of the GPT and VQ
checkpoint files so the downloaded file contents can be identified exactly.

## Mac setup

Run from the repository root on an Apple Silicon Mac with Git and Python 3.11 installed. Setup
creates a separate upstream checkout at `~/.cache/hide-the-duck/LlamaGen-512`, a venv within it,
and these downloads outside the repository:

- `t2i_XL_stage2_512.pt` from `peizesun/llamagen_t2i` (about 3.1 GB)
- `vq_ds16_t2i.pt` from `peizesun/llamagen_t2i` (about 288 MB)
- `google/flan-t5-xl` weights and tokenizer files (several GB)
- Upstream LlamaGen source from `FoundationVision/LlamaGen`

The total download is several GB. Setup does not download weights into the repository. It installs
PyTorch and the Python packages used by the official sampler. The actual versions are written into
the run manifest. The upstream code revision is captured in the manifest; to repeat against that
same source revision, set `LLAMAGEN_REVISION` to the recorded commit before setup. Setup defaults to
the upstream branch head at the time it is run.

```bash
python3.11 --version
bash scripts/setup_llamagen_512_mac.sh
```

To set up a previously recorded code revision instead of the current branch head:

```bash
LLAMAGEN_REVISION=<40-character-commit-from-prior-manifest> bash scripts/setup_llamagen_512_mac.sh
```

## Validate settings and run

This configuration check reads the prompt JSON and prints the resolved dimensions without loading
PyTorch, downloading files or generating images:

```bash
LLAMAGEN_DIR="$HOME/.cache/hide-the-duck/LlamaGen-512"
"$LLAMAGEN_DIR/.venv/bin/python" scripts/llamagen_512_mac_runner.py \
  --check-config \
  --llamagen-dir "$LLAMAGEN_DIR" \
  --vq-ckpt "$LLAMAGEN_DIR/pretrained_models/vq_ds16_t2i.pt" \
  --gpt-ckpt "$LLAMAGEN_DIR/pretrained_models/t2i_XL_stage2_512.pt" \
  --t5-path "$LLAMAGEN_DIR/pretrained_models" \
  --output-dir outputs/generator/llamagen-xl-stage2-512
```

Run on MPS when available, otherwise CPU is selected:

```bash
bash scripts/run_llamagen_512_mac.sh
```

Force MPS or CPU explicitly:

```bash
LLAMAGEN_DEVICE=mps bash scripts/run_llamagen_512_mac.sh
LLAMAGEN_DEVICE=cpu bash scripts/run_llamagen_512_mac.sh
```

For a prompt revision or repeat, choose an unused output directory. The runner refuses a non-empty
directory so that a later run cannot overwrite earlier candidates or its manifest:

```bash
OUTPUT_DIR=outputs/generator/llamagen-xl-stage2-512-prompt-v2 bash scripts/run_llamagen_512_mac.sh
```

The wrapper sets `PYTORCH_ENABLE_MPS_FALLBACK=1` by default and prints the value. This lets
unsupported operations fall back to CPU, which may slow the run. The manifest records both the
selected device and fallback setting. Set `PYTORCH_ENABLE_MPS_FALLBACK=0` to disable fallback if
you want an MPS-only attempt. Check the `device_used` field in the manifest; `auto` can select CPU
if MPS is unavailable. A successful command is still required to establish that the selected Mac
can load and run this 775M-parameter stage-two model.

## Outputs and manifest

Raw PNG candidates and an incrementally written `manifest.json` go to
`outputs/generator/llamagen-xl-stage2-512/`. The output directory is ignored by Git. Prompts and
seeds are fixed in `experiments/llamagen-512-feasibility/prompts.json`: partial occlusion, a small
duck in clutter, a distant small duck, an unusual viewpoint, and a duck-like distractor. No test
image or test-derived information is used. The separate 256 px output directory and feasibility
record are untouched. The runner refuses a non-empty output directory, so choose a fresh directory
for every repeat. Prompt revision 1 is preserved in `experiments/llamagen-512-feasibility/prompts-v1.json`;
the active `prompts.json` contains revision 2, which emphasises an inanimate molded bath toy. For example:

```bash
OUTPUT_DIR=outputs/generator/llamagen-xl-stage2-512-rerun1 bash scripts/run_llamagen_512_mac.sh
```

The manifest records each prompt and seed, model sources and paths, upstream code commit and dirty
state, sampler settings, prompt-file SHA-256, actual device, MPS fallback environment, Python and
library versions, output path, UTC start and end times, and per-image elapsed time. It does not
measure peak MPS unified memory: PyTorch does not expose a reliable process peak measurement for
that in this runner, so the field remains `null` with an explanation. CUDA peak memory is not
applicable to this Mac workflow.

The runner uses float16 for model weights on MPS and float32 on CPU. This is recorded in the
manifest. The official sampler defaults to bfloat16; verify MPS support and successful loading on
the target Mac before treating the run as complete.

For an external Mac-side memory observation, open Activity Monitor before starting the run. In
Memory, record the memory pressure colour and the Python process's Memory value at the beginning,
then note the highest visible value and pressure colour during the five-image run. Add the values,
Mac model, installed memory and observation method to a copy of the trial results. This is a sampled
process-memory observation, not a peak MPS allocation measurement. For a timestamped pressure
trace in Terminal, run this in a second window while generation is active:

```bash
while pgrep -f '[l]lamagen_512_mac_runner.py' >/dev/null; do
  date '+%Y-%m-%dT%H:%M:%S%z'
  memory_pressure
  sleep 10
done | tee llamagen-512-memory-pressure.txt
```

Keep this trace beside the local run record; do not put machine-specific memory data into the old
256 px manifest.

## Two-reviewer decision record

Two people review every raw candidate independently, at native resolution, and each adds one row
to `experiments/llamagen-512-feasibility/review.csv`. Record reviewer name and date, `accept` or
`reject`, whether a rubber duck is recognisable, whether a tight visible-extent box is possible,
whether the image is plausible, whether the named hard case is actually present, and one primary
rejection reason. Suggested primary reasons are `not a rubber duck`, `not recognisable`, `not
boxable`, `implausible`, `hard case absent`, `multiple/ambiguous target`, or `generation defect`.
Reviewers must not see each other's decision before submitting their own. Discuss disagreements and
record an adjudicated outcome separately. Summarise the counts and any unresolved issue in
`experiments/llamagen-512-feasibility/results.md`. Do not copy images into training data unless the
review and project licence decision explicitly approve them.

## Mac checks still required

This repository change does not verify Mac hardware compatibility. On the target Mac, check that
all HF downloads complete, inspect and save the actual LlamaGen commit in the manifest, run the
configuration check, run the five prompts using MPS or explicit CPU, confirm five 512 × 512 files
and five manifest records, inspect the images, capture memory pressure, and complete both reviewer
logs. Record any load failure, operator fallback, missing library or incomplete output. Do not infer
that higher resolution improved candidate quality until reviewers score the results.
