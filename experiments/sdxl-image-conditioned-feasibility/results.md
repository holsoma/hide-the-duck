# SDXL plus IP-Adapter feasibility

Status: **two complete five-image retries and their manifests are present; independent review pending**. Nothing is approved for detector training.

The user reports that the SDXL outputs depict rubber-duck toys but lack backgrounds and the requested additional scene elements. The user earlier reported that outputs resembled the dark, reflective reference photograph. These remain qualitative user observations, not measured acceptance counts or two-reviewer decisions. Uploaded manifests and image files now establish the two recorded retries described below.

## Uploaded run evidence

| Directory under `outputs/generator/` | Manifest state | Candidate records | Images present |
| --- | --- | ---: | ---: |
| `sdxl-ip-adapter-feasibility` | `running` | 0 | 0 |
| `sdxl-ip-adapter-feasibility-retry1` | `generated_unreviewed` | 5 | 5 |
| `sdxl-ip-adapter-feasibility-retry2` | `generated_unreviewed` | 5 | 5 |

The original manifest is incomplete. Its saved `running` state does not show that any generation process is currently active and supplies no completed candidate evidence.

Both completed retries record:

- Base model: `stabilityai/stable-diffusion-xl-base-1.0`, revision `462165984030d82259a11f4367a4eed129e94a7b`.
- Adapter: `h94/IP-Adapter`, revision `018e402774aeeddd60609b4ecdb7e298259dc729`, weight `ip-adapter-plus_sdxl_vit-h.safetensors`.
- Resolution: 1024 × 1024; 30 inference steps; guidance 7.0; IP-Adapter scale 0.6; float16; batch size 1; MPS execution.
- Seeds: 62001 to 62005 with identical prompts and prompt-file SHA-256 `c443da3017213c6a866bf443788c456c9628d8a0a75c753f8f3c6ce090cedbed`.

The changed recorded input is the reference-image hash:

- Retry 1: `0ca7decd938acd44409e8196f7cab1028b05fb0cb0ff25ab30aa4fec65cd8605`.
- Retry 2: `7d864bfb871908d34677cd5256620510eb0bfc691c6626ba92175e8b366dada3`.

Both reuse `duck-reference-001` as the source ID. The differing content hashes distinguish the inputs. The manifests describe a changed-reference comparison, not a reduced-adapter-scale trial: the adapter scale remains 0.6 in both. The actual reference files were not validated from these candidate outputs.

All ten uploaded candidate PNGs match the SHA-256 values in their respective manifests. Candidate-generation times total 160.046 seconds for retry 1 and 160.123 seconds for retry 2. These totals omit setup, annotation and review. Memory allocated after generation is recorded, but reliable peak MPS memory is unavailable.

A spot check of `partial-occlusion` in retry 1 shows a toy on a dark reflective surface; retry 2 shows a toy against a plain grey background. Neither inspected image contains the requested mug or partial occlusion. These are observations of two specific candidates, not formal scores for either batch. A toy without the requested scene elements does not satisfy the named hard-case criterion, even when the toy is recognisable and boxable. `review.csv` still contains its header only.

## Question and screening rule

Question: can one train-split rubber-duck reference image plus five fixed text prompts yield recognisable, plausible, boxable rubber-duck hard cases on an Apple Silicon Mac?

Stop after the five fixed seeds. A pass requires both independent reviewers to accept at least four of five, including the partial-occlusion and duck-like-distractor cases. Each accepted image must depict a recognisable rubber duck, allow a visible-extent box, look plausible and contain its named hard case. Otherwise stop this method and continue collecting real images. This threshold is a screening rule, not a detector gain claim. Even if it passes, candidates need a separate rights and curation decision before training use.

If it passes, plan a later matched detector comparison: real-only continuation versus the same starting checkpoint and optimiser schedule with reviewed synthetic images added. Match steps, effective batch size, resolution, validation set and evaluation code. Do not use hold-out test images or results to choose prompts or candidates. No detector training is part of this trial.

Two reviewers independently enter one row per candidate in `review.csv`, with one decision (`accept` or `reject`) and exactly one primary rejection reason for each rejection. Record recognisability, boxability, plausibility and hard-case presence separately. Adjudicate disagreements after both entries are locked. Suggested reasons: `not a rubber duck`, `not recognisable`, `not boxable`, `implausible`, `hard case absent`, `multiple/ambiguous target`, `generation defect`.

Include the batch in each candidate identity, for example `retry2:partial-occlusion`, because the retries share candidate IDs and seeds. Apply the five-candidate screening rule separately to each batch. Do not combine the ten images to hide a failed batch or infer a pass from their presence.

## Publication and next action

The public gallery may show these raw candidates with their original prompts and sanitised metadata. Original manifests, private reference-image files and machine paths are excluded. See the [generator evidence guide](../../docs/generator-evidence.md) for the shared publication limits.

Pause further SDXL tuning until the real-image baseline and local detector demonstration work. Complete the independent reviews using the uploaded evidence. This fixed-prompt feasibility trial has no recorded duck-detector selection step or detector-training result; no improvement claim follows from image generation alone.
