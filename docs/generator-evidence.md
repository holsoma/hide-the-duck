# Generator evidence

The gallery shows generator outputs, recorded prompts and run settings, including five supplied FLUX.2 Klein JPEGs generated from a shared reference image. It documents the move from autoregressive generation towards reference-image generation with SDXL and FLUX.2 Klein. It does not establish that the candidates are suitable for training or that synthetic data improves detection.

## Available batches

The available generator evidence contains 30 distinct images: 25 images across five earlier completed image batches, plus five supplied FLUX.2 Klein outputs. One additional SDXL directory contains only an incomplete manifest.

| Batch directory | Images | Resolution | Recorded comparison | Review state |
| --- | ---: | --- | --- | --- |
| `llamagen-xl-256` | 5 | 256 × 256 | Initial autoregressive feasibility trial | Earlier trial recorded as failed; see its separate results |
| `llamagen-xl-stage2-512` | 5 | 512 × 512 | Stage-two checkpoint with prompt revision 1 | Independent review pending |
| `llamagen-xl-stage2-512-prompt-v2` | 5 | 512 × 512 | Same stage-two checkpoint and seeds; more explicit toy-description prompts | Independent review pending |
| `sdxl-ip-adapter-feasibility` | 0 | 1024 × 1024 requested | Original manifest retains `running` and an empty `records` array | No completed candidate evidence in this directory |
| `sdxl-ip-adapter-feasibility-retry1` | 5 | 1024 × 1024 | SDXL plus IP-Adapter, reference hash beginning `0ca7decd` | Independent review pending |
| `sdxl-ip-adapter-feasibility-retry2` | 5 | 1024 × 1024 | Same prompts, seeds and settings; reference hash beginning `7d864bfb` | Independent review pending |
| `app/site/assets/flux2-klein` | 5 | 768 × 768 JPEGs | Five scenes generated from the same reference duck image | Independent review and annotation pending |

The original earlier batch directories are under `outputs/generator/` and remain ignored local run files. Public image copies and sanitised records are tracked under `app/site/evidence/generation/`, so the Pages workflow can reproduce the galleries from a clean checkout. These copies are experiment evidence and are not approved training data. The five FLUX.2 Klein attachments are copied unchanged into the website's assets and have a separate sanitised evidence record. The original SDXL status is a value saved in a manifest; it does not show that a generation process is currently active.

The gallery also retains the five committed copies of the initial 256 px trial. Do not add the uploaded copies as five more distinct candidates.

## What changed between trials

Both LlamaGen 512 px batches record `t2i_XL_stage2_512.pt`, seeds 51201 to 51205, guidance 7.5, temperature 1.0, top-k 1000 and top-p 1.0. The prompt hashes match the preserved revision 1 and revision 2 prompt files. The checkpoint identity and sampling settings are recorded by the manifests; the actual weights were not revalidated here.

Both completed SDXL retries record the same base-model and adapter revisions, five prompts, seeds 62001 to 62005, 30 inference steps, guidance 7.0 and IP-Adapter scale 0.6. Their prompt-file hash is identical. Their reference-image hashes differ:

- Retry 1: `0ca7decd938acd44409e8196f7cab1028b05fb0cb0ff25ab30aa4fec65cd8605`
- Retry 2: `7d864bfb871908d34677cd5256620510eb0bfc691c6626ba92175e8b366dada3`

This is a comparison with a changed reference image. The uploaded manifests do not support a claim that retry 2 reduced the adapter scale. Both retain the source ID `duck-reference-001`, so the content hashes, rather than that reused name, distinguish the reference inputs. The original reference files themselves are not established by the candidate outputs and are not included in the public gallery.

The ten uploaded SDXL candidate files match their manifest SHA-256 values. Both 512 px batches contain the five expected image files, but those manifests do not provide per-image hashes. File availability and manifest consistency are not a substitute for training-data review.

## FLUX.2 Klein outputs

The user supplied five 768 × 768 JPEG outputs on 8 October 2026 and confirmed that the same reference image was used for all five. The gallery shows each scene with a short description and the corresponding branch prompt.

The source is [`feat/flux2-klein-feasibility` at commit `9f821e0`](https://github.com/holsoma/hide-the-duck/tree/9f821e0450c25ca868db914c035370ef9cfdf3c7). Its [prompt file](https://github.com/holsoma/hide-the-duck/blob/9f821e0450c25ca868db914c035370ef9cfdf3c7/experiments/flux2-klein-feasibility/prompts.json) defines five cases, and its [Mac guide](https://github.com/holsoma/hide-the-duck/blob/9f821e0450c25ca868db914c035370ef9cfdf3c7/docs/flux2-klein-mac.md) documents the generation setup.

Visible observations of the supplied images are:

- Partial occlusion: the mug covers the duck's body, but the duck appears inside the mug rather than on the table partly behind it. The close composition differs from the requested small target in a wider scene.
- Desk clutter: one small duck sits among notebooks, pens, cables, a cup and a laptop.
- Distant target: one small duck sits on a coffee table in a furnished living room.
- Unusual viewpoint: one duck is shown from a low rear three-quarter angle on bathroom tiles, with part of the bill visible.
- Duck-like distractor: two rubber duck toys and a duck drawing appear in an art studio. There is no visible lemon. This does not meet the prompt's request for exactly one toy, a lemon and a drawing.

These observations do not constitute formal dataset acceptance. All five remain unreviewed and unannotated. No detector result is attached to this gallery.

## Initial inspection and limits

A spot check of the partial-occlusion candidate from each new batch found:

- LlamaGen 512 revision 1 depicts a bird-like duck with visible feather texture in a cup.
- LlamaGen 512 revision 2 depicts an extreme toy-like close-up; the requested foreground mug is not identifiable.
- SDXL retry 1 shows a recognisable toy on a dark reflective surface, without the requested mug or partial occlusion.
- SDXL retry 2 shows a toy against a plain grey background, without the requested mug or partial occlusion.

These are observations of four specific images, not batch acceptance scores. They are consistent with the reported problems of target identity and missing scene elements, but they do not establish that every candidate has the same defect. Neither new experiment's `review.csv` contains completed review rows.

The saved generation durations describe the candidate-generation calls. They omit collection, setup and manual review work and should not be treated as the full cost of obtaining usable training data. MPS peak memory is not measured by these runners; allocated memory after a generation call is not a peak measurement.

## Gallery metadata

Each available candidate should show its batch, intended condition, resolution and any recorded prompt, seed, generator/checkpoint identity and generation time. The five intended conditions are partial occlusion, a small target in clutter, a distant small target, an unusual viewpoint and a duck-like distractor. A condition name describes the request; it does not prove that the output contains that condition. For the FLUX.2 gallery, show the shared reference, scene description and branch prompt. Add further run details when they are available and useful; omit empty fields.

Keep the original prompt text intact. Gallery labels and source records must distinguish recorded facts, user observations and pending decisions. Do not display confidence, bounding boxes, acceptance counts or detector gains unless an actual annotation, prediction or review supplies them.

Record review with the batch and candidate identity together because both retries reuse candidate IDs and seeds. For example, `sdxl-ip-adapter-feasibility-retry2:partial-occlusion` identifies a different image from retry 1.

## Public publication

The authorised public export includes the generator images and sanitised metadata needed to understand them. It excludes raw manifests containing home-directory paths, model weights, private reference-image files, full real datasets and the internal completion timetable. The exporter serves an allowlisted set of assets and documents, rather than exposing `outputs/` as a directory.

The local site and static snapshot can show pending review clearly. Publication does not approve a candidate for training. No duck-model accuracy or synthetic-data improvement is claimed by the gallery.

For local routes and the export command, see the [app README](https://github.com/holsoma/hide-the-duck/blob/feat/local-project-site/app/README.md). For trial-specific decisions, see the [256 px results](../experiments/week1-llamagen-feasibility/results.md), [512 px results](../experiments/llamagen-512-feasibility/results.md) and [SDXL results](../experiments/sdxl-image-conditioned-feasibility/results.md).

## Next evidence to add

1. Have two reviewers score rubber-duck recognisability, visible-extent annotation feasibility, plausibility and presence of the intended condition.
2. Record one primary rejection reason for each rejected image and adjudicate disagreements.
3. Confirm generation input provenance and eligibility before using any accepted candidate for training.
4. Select candidates using the predeclared condition quotas, validity criteria and fixed selection order, without viewing detector scores. Use baseline-assisted annotation only after selection; detector confidence and missed detections must not decide membership in SF55 or SF100.
5. Freeze 55 approved, annotated synthetic images for SF55. Retain those same 55 images as the fixed subset of the planned 100-image collection and train SF100 independently from B0. Add no real training images; both runs share 50 approved synthetic validation images, and new real photographs supply the sealed final test only. Compare both fine-tuned checkpoints with B0 before claiming a benefit.

The current generation trials use fixed prompts. They do not demonstrate a trained duck detector changing generation or selecting hard candidates yet.

The [current collection plan](flux2-klein-mac.md#generate-the-occlusion-experiment-collection)
uses one 150-candidate pool with varied occlusion, body parts, poses, scenes,
clutter, distractors, central and border placements, and five target sizes.
Select and freeze 55 images, labels and groups, then add 45 from the same pool
to reach 100. Candidate counts do not guarantee approvals. Historical gallery
images remain evidence of the earlier
trials; they do not automatically count towards either approved collection.
The separate [synthetic fine-tuning commands](synthetic-finetuning.md) support
SF55 and SF100 after generation, selection, annotation and independent review.
No detector improvement is claimed by these generation records.
