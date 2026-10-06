# LlamaGen 512 px stage-two feasibility trial

Status: **two complete five-image prompt batches and manifests are present; LlamaGen work halted pending formal review**.
This record is separate from `week1-llamagen-feasibility`; that trial's results and stop decision
are unchanged.

Checkpoint: `t2i_XL_stage2_512.pt`\
Resolution: 512 × 512\
Prompts: five fixed prompts in `prompts.json`\
Seeds: 51201–51205\
Output directories: `outputs/generator/llamagen-xl-stage2-512/` and `outputs/generator/llamagen-xl-stage2-512-prompt-v2/`

The user reports that the first 512 px batch produced good-quality images, but the ducks look like
live birds rather than rubber duck toys. The first prompt batch is preserved in `prompts-v1.json`
with SHA-256 `0368998ea9a71b5d1d3a8df42549699a659f97380a409ab00f86d854b8169331`. The active
`prompts.json` now uses prompt revision 2, which repeats the inanimate bath-toy identity and visible
material and feature cues. Both five-image batches and their manifests have now been uploaded.
The manifest prompt hashes match `prompts-v1.json` and the active revision 2 `prompts.json`.
Both manifests record the same checkpoint identity, seeds and sampling settings. This establishes
the recorded prompt comparison; it does not verify the model weights or supply a formal review.

The user then ran prompt revision 2 and reports that its results are even worse. No numerical
acceptance count or per-candidate decision has been supplied for either 512 px batch. The new
prompts remain a separate follow-up trial, not a replacement for the first run's recorded prompts.
A spot check of `partial-occlusion` in revision 1 shows a bird-like duck with visible feather
texture in a cup. The revision 2 example is an extreme toy-like close-up without an identifiable
foreground mug. These observations concern those two candidates only, not all ten images.
Generated files remain raw candidates and are not approved training data. Two independent reviews
are still pending; `review.csv` contains its header only.

| Batch | Images present | Prompt SHA-256 | Formal review |
| --- | ---: | --- | --- |
| Revision 1 | 5 | `0368998ea9a71b5d1d3a8df42549699a659f97380a409ab00f86d854b8169331` | Pending |
| Revision 2 | 5 | `dd1e582bcf266f8f907a9dd5eafb581d3f224f1a62350788e5f77ec19173c730` | Pending |

Both record 512 × 512 images, guidance 7.5, temperature 1.0, top-k 1000, top-p 1.0 and MPS
execution. Their candidate-generation times total 92.983 and 91.276 seconds respectively. These
totals exclude setup and review; they do not measure the cost of a usable training example.

| Candidate | Reviewer 1 | Reviewer 2 | Adjudication |
| --- | --- | --- | --- |
| partial-occlusion | Pending | Pending | Pending |
| small-clutter | Pending | Pending | Pending |
| distant-target | Pending | Pending | Pending |
| unusual-viewpoint | Pending | Pending | Pending |
| duck-like-distractor | Pending | Pending | Pending |

The pending candidate table applies separately to both batches. Identify each review by batch
and candidate, such as `revision-2:partial-occlusion`, so reused IDs do not merge different images.
Each reviewer adds one row per candidate to `review.csv`. Use `accept` or `reject`; score the four
boolean criteria as `yes` or `no`. Rejected candidates need one primary reason such as
`not a rubber duck`, `not recognisable`, `not boxable`, `implausible`, `hard case absent`,
`multiple/ambiguous target`, or `generation defect`. Record names and dates. Resolve disagreements
in a separate adjudication note before any candidate is considered for later use.

## Decision

Stop further LlamaGen prompt iterations for now. The repeated reported failure is target identity:
images depict live ducks rather than rubber duck toys. Do not fine-tune the 512 px generator on a
small set of real photos as the next step. The official LlamaGen text-to-image sampler has no
reference-image plus text input, and its published training instructions target Linux and A100
GPUs. Collect and label real rubber duck images for the detector, covering the named hard cases.
If synthetic augmentation remains necessary after the real-image baseline, assess a separate
image-conditioned model in a new, licence-reviewed feasibility trial using train-split reference
images only.

This is a provisional project decision based on the user's observations. It is not a formal
two-reviewer score or a claim that the checkpoint cannot produce a rubber duck under any setting.
The 256 px trial decision remains unchanged. The uploaded files now support direct inspection,
but no numerical acceptance rate or detector-training result is claimed for these two batches.

The public documentation gallery may display the raw images with prompts and sanitised run
metadata. Original manifests containing private machine paths are not public assets. See the
[generator evidence guide](../../docs/generator-evidence.md) for batch provenance and publication limits.

Sources: [official text-to-image sampler](https://github.com/FoundationVision/LlamaGen/blob/main/autoregressive/sample/sample_t2i.py),
[official training requirements](https://github.com/FoundationVision/LlamaGen/blob/main/GETTING_STARTED.md).
