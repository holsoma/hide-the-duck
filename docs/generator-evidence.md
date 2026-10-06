# Generator evidence

The gallery shows recorded generator outputs, prompts and run settings. It documents why the project moved from autoregressive generation towards SDXL and why the next priority is a detector trained on real photographs. It does not establish that the candidates are suitable for training or that synthetic data improves detection.

## Available batches

The uploaded evidence contains 25 images across five completed image batches. One additional SDXL directory contains only an incomplete manifest.

| Batch directory | Images | Resolution | Recorded comparison | Review state |
| --- | ---: | --- | --- | --- |
| `llamagen-xl-256` | 5 | 256 × 256 | Initial autoregressive feasibility trial | Earlier trial recorded as failed; see its separate results |
| `llamagen-xl-stage2-512` | 5 | 512 × 512 | Stage-two checkpoint with prompt revision 1 | Independent review pending |
| `llamagen-xl-stage2-512-prompt-v2` | 5 | 512 × 512 | Same stage-two checkpoint and seeds; more explicit toy-description prompts | Independent review pending |
| `sdxl-ip-adapter-feasibility` | 0 | 1024 × 1024 requested | Original manifest retains `running` and an empty `records` array | No completed candidate evidence in this directory |
| `sdxl-ip-adapter-feasibility-retry1` | 5 | 1024 × 1024 | SDXL plus IP-Adapter, reference hash beginning `0ca7decd` | Independent review pending |
| `sdxl-ip-adapter-feasibility-retry2` | 5 | 1024 × 1024 | Same prompts, seeds and settings; reference hash beginning `7d864bfb` | Independent review pending |

Each directory is under `outputs/generator/`. These uploaded files are ignored local evidence, rather than automatically committed dataset assets. The original SDXL status is a value saved in a manifest; it does not show that a generation process is currently active.

The gallery also retains the five committed copies of the initial 256 px trial. Do not add the uploaded copies as five more distinct candidates.

## What changed between trials

Both LlamaGen 512 px batches record `t2i_XL_stage2_512.pt`, seeds 51201 to 51205, guidance 7.5, temperature 1.0, top-k 1000 and top-p 1.0. The prompt hashes match the preserved revision 1 and revision 2 prompt files. The checkpoint identity and sampling settings are recorded by the manifests; the actual weights were not revalidated here.

Both completed SDXL retries record the same base-model and adapter revisions, five prompts, seeds 62001 to 62005, 30 inference steps, guidance 7.0 and IP-Adapter scale 0.6. Their prompt-file hash is identical. Their reference-image hashes differ:

- Retry 1: `0ca7decd938acd44409e8196f7cab1028b05fb0cb0ff25ab30aa4fec65cd8605`
- Retry 2: `7d864bfb871908d34677cd5256620510eb0bfc691c6626ba92175e8b366dada3`

This is a comparison with a changed reference image. The uploaded manifests do not support a claim that retry 2 reduced the adapter scale. Both retain the source ID `duck-reference-001`, so the content hashes, rather than that reused name, distinguish the reference inputs. The original reference files themselves are not established by the candidate outputs and are not included in the public gallery.

The ten uploaded SDXL candidate files match their manifest SHA-256 values. Both 512 px batches contain the five expected image files, but those manifests do not provide per-image hashes. File availability and manifest consistency are not a substitute for training-data review.

## Initial inspection and limits

A spot check of the partial-occlusion candidate from each new batch found:

- LlamaGen 512 revision 1 depicts a bird-like duck with visible feather texture in a cup.
- LlamaGen 512 revision 2 depicts an extreme toy-like close-up; the requested foreground mug is not identifiable.
- SDXL retry 1 shows a recognisable toy on a dark reflective surface, without the requested mug or partial occlusion.
- SDXL retry 2 shows a toy against a plain grey background, without the requested mug or partial occlusion.

These are observations of four specific images, not batch acceptance scores. They are consistent with the reported problems of target identity and missing scene elements, but they do not establish that every candidate has the same defect. Neither new experiment's `review.csv` contains completed review rows.

The saved generation durations describe the candidate-generation calls. They omit collection, setup and manual review work and should not be treated as the full cost of obtaining usable training data. MPS peak memory is not measured by these runners; allocated memory after a generation call is not a peak measurement.

## Gallery metadata

Each available candidate should show its batch, intended condition, original prompt, seed, resolution, generator/checkpoint identity and recorded generation time. The five intended conditions are partial occlusion, a small target in clutter, a distant small target, an unusual viewpoint and a duck-like distractor. A condition name describes the request; it does not prove that the output contains that condition.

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
4. Train the real baseline and use its validation errors to justify further synthetic work.
5. Measure matched real-only, random-valid-synthetic and detector-selected-synthetic continuations before claiming a benefit.

The current generation trials use fixed prompts. They do not demonstrate a trained duck detector changing generation or selecting hard candidates yet.
