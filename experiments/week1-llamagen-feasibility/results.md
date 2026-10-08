# LlamaGen feasibility spike

Status: FAILED

Generator: FoundationVision LlamaGen
Checkpoint: t2i_XL_stage1_256.pt
Input mode: text-to-image
Resolution: 256x256
Device: CPU or MPS
Seeds: 11, 12, 13, 14, 15

## Decision

The spike failed because the generated images did not consistently contain
recognisable, plausible and annotation-feasible rubber ducks.

## Review summary

| Candidate | Recognisable duck | Boxable | Plausible | Hard-example value | Decision |
|---|---:|---:|---:|---:|---|
| candidate-00 | No | No | No | No | Reject |
| candidate-01 | Yes | Yes | Yes | No | Reject |
| candidate-02 | Yes | Yes | Yes | Yes | Accept |
| candidate-03 | Yes | Yes | Yes | Yes | Accept |
| candidate-04 | No | No | No | No | Reject |

## Action

Do not use these candidates for detector training. Stop the LlamaGen
synthetic branch and continue with the real-only detector baseline.