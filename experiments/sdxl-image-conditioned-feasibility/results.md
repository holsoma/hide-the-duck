# SDXL plus IP-Adapter feasibility

Status: **Mac run reported; evidence and independent review pending**. No candidate images or manifest from the Mac are available in this checkout. Nothing is approved for detector training.

The user reports that the SDXL outputs depict valid rubber-duck toys but lack backgrounds and the requested additional scene elements. The user earlier reported that outputs resembled the dark, reflective reference photograph. These are qualitative user observations, not measured candidate counts or two-reviewer decisions. The run identity, reference hash, scale, candidate files and manifest have not been checked here. A toy on an empty background does not satisfy the named hard-case requirement, even when the toy itself is recognisable and boxable. Preserve the raw Mac output and record per-candidate reviews before applying the stop rule.

Question: can one train-split rubber-duck reference image plus five fixed text prompts yield recognisable, plausible, boxable rubber-duck hard cases on an Apple Silicon Mac?

Stop after the five fixed seeds. A pass requires both independent reviewers to accept at least four of five, including the partial-occlusion and duck-like-distractor cases. Each accepted image must depict a recognisable rubber duck, allow a visible-extent box, look plausible and contain its named hard case. Otherwise stop this method and continue collecting real images. This threshold is a screening rule, not a detector gain claim. Even if it passes, candidates need a separate rights and curation decision before training use.

If it passes, plan a later matched detector comparison: real-only continuation versus the same starting checkpoint and optimiser schedule with reviewed synthetic images added. Match steps, effective batch size, resolution, validation set and evaluation code. Do not use hold-out test images or results to choose prompts or candidates. No detector training is part of this trial.

Two reviewers independently enter one row per candidate in `review.csv`, with one decision (`accept` or `reject`) and exactly one primary rejection reason for each rejection. Record recognisability, boxability, plausibility and hard-case presence separately. Adjudicate disagreements after both entries are locked. Suggested reasons: `not a rubber duck`, `not recognisable`, `not boxable`, `implausible`, `hard case absent`, `multiple/ambiguous target`, `generation defect`.
