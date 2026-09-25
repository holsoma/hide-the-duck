# SDXL plus IP-Adapter feasibility

Status: **not run**. No candidates, measurements or reviewer decisions exist. Nothing is approved for detector training.

Question: can one train-split rubber-duck reference image plus five fixed text prompts yield recognisable, plausible, boxable rubber-duck hard cases on an Apple Silicon Mac?

Stop after the five fixed seeds. A pass requires both independent reviewers to accept at least four of five, including the partial-occlusion and duck-like-distractor cases. Each accepted image must depict a recognisable rubber duck, allow a visible-extent box, look plausible and contain its named hard case. Otherwise stop this method and continue collecting real images. This threshold is a screening rule, not a detector gain claim. Even if it passes, candidates need a separate rights and curation decision before training use.

If it passes, plan a later matched detector comparison: real-only continuation versus the same starting checkpoint and optimiser schedule with reviewed synthetic images added. Match steps, effective batch size, resolution, validation set and evaluation code. Do not use hold-out test images or results to choose prompts or candidates. No detector training is part of this trial.

Two reviewers independently enter one row per candidate in `review.csv`, with one decision (`accept` or `reject`) and exactly one primary rejection reason for each rejection. Record recognisability, boxability, plausibility and hard-case presence separately. Adjudicate disagreements after both entries are locked. Suggested reasons: `not a rubber duck`, `not recognisable`, `not boxable`, `implausible`, `hard case absent`, `multiple/ambiguous target`, `generation defect`.
