# LlamaGen 512 px stage-two feasibility trial

Status: **initial generation reported complete; independent review pending**. This record is
separate from `week1-llamagen-feasibility`; that trial's results and stop decision are unchanged.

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

The new prompts are a follow-up prompt trial, not a replacement for the first run's recorded
prompts. Use a fresh output directory for a revision 2 run. Generated files remain raw candidates
and are not approved training data. Two independent reviews are still pending.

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

Pending generation, licence review and two-person review. The result does not change the prior
256 px trial decision.
