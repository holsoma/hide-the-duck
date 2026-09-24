# LlamaGen 512 px stage-two feasibility trial

Status: **not run**. This record is separate from `week1-llamagen-feasibility`; that trial's
results and stop decision are unchanged.

Checkpoint: `t2i_XL_stage2_512.pt`\
Resolution: 512 × 512\
Prompts: five fixed prompts in `prompts.json`\
Seeds: 51201–51205\
Output directory: `outputs/generator/llamagen-xl-stage2-512/`

No quality, speed, memory or feasibility outcome is claimed until the Mac run and two independent
reviews are complete. Generated files are raw candidates and are not approved training data.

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
