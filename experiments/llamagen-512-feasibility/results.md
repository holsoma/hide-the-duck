# LlamaGen 512 px stage-two feasibility trial

Status: **two prompt batches reported complete; LlamaGen work halted pending formal review**.
This record is separate from `week1-llamagen-feasibility`; that trial's results and stop decision
are unchanged.

Checkpoint: `t2i_XL_stage2_512.pt`\
Resolution: 512 × 512\
Prompts: five fixed prompts in `prompts.json`\
Seeds: 51201–51205\
Output directory: `outputs/generator/llamagen-xl-stage2-512/`

The user reports that the first 512 px batch produced good-quality images, but the ducks look like
live birds rather than rubber duck toys. The first prompt batch is preserved in `prompts-v1.json`
with SHA-256 `0368998ea9a71b5d1d3a8df42549699a659f97380a409ab00f86d854b8169331`. The active
`prompts.json` now uses prompt revision 2, which repeats the inanimate bath-toy identity and visible
material and feature cues. The actual image files and run manifest are not present in this checkout,
so no independent image or manifest inspection has been done here.

The user then ran prompt revision 2 and reports that its results are even worse. No numerical
acceptance count or per-candidate decision has been supplied for either 512 px batch. The new
prompts remain a separate follow-up trial, not a replacement for the first run's recorded prompts.
Generated files remain raw candidates and are not approved training data. Two independent reviews
are still pending.

| Candidate | Reviewer 1 | Reviewer 2 | Adjudication |
| --- | --- | --- | --- |
| partial-occlusion | Pending | Pending | Pending |
| small-clutter | Pending | Pending | Pending |
| distant-target | Pending | Pending | Pending |
| unusual-viewpoint | Pending | Pending | Pending |
| duck-like-distractor | Pending | Pending | Pending |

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
The 256 px trial decision remains unchanged.

Sources: [official text-to-image sampler](https://github.com/FoundationVision/LlamaGen/blob/main/autoregressive/sample/sample_t2i.py),
[official training requirements](https://github.com/FoundationVision/LlamaGen/blob/main/GETTING_STARTED.md).
