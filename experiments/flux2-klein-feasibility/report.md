# FLUX.2 Klein 4B Mac setup verification

Date: 2026-10-06. This is a setup and single-case generation check, not a completed
five-condition feasibility study or a detector evaluation.

## Verified

- Local branch: `feat/flux2-klein-feasibility`, based on SDXL branch commit `5404013`.
- Dedicated `.venv-flux`, installed through `scripts/setup_flux2_mac.sh` with the
  checked-in dependency lock. Python 3.11.16, macOS 26.6.2, M4, 16 GB unified RAM.
- `pip check`: no broken requirements. MLX Metal GPU available.
- All 26 repository tests pass in the new environment, including 20 new validation,
  command-construction, dry-run and stubbed success/failure manifest tests.
- The original six tests also pass in `.venv-sdxl`; that environment was not modified.
- Runner lint, formatting, shell syntax and `git diff --check` pass.
- Public 4-bit weights downloaded successfully without login, approximately 4.6 GB.

## Real generation check

Model: `black-forest-labs/FLUX.2-klein-4B` distilled, community quantization
`mlx-community/flux2-klein-4b-4bit`, pinned revision
`860e87183ceb29e39627c0612ebd66d8ea66e68c`.

Input: the existing parent-directory `ref_duck.jpg`, source id `duck_ref_01`, SHA-256
`e3293fccfae58ac19c865266cd07d201c3cc4897871ac9eec8347fbbd819cb01`.
The supplied source id does not independently establish split membership or ownership.

Case: `small-clutter`, seed 63002, prompt exactly as recorded in `prompts.json`.
Output: 768 x 768, 4 steps, guidance 1.0, low-RAM mode, 1 GB MLX cache limit.
The MFLUX sidecar confirms quantization 4 and bfloat16 compute.

- End-to-end time after download: **107.77 seconds**.
- Denoising time in sidecar: **104.14 seconds**.
- CLI-reported peak MLX allocation: **5.84 GB**. This is not total process or system RAM.
- PNG SHA-256: `5cde27b3cc22ae2ee1c7a33749430eba62a9199f351ebb449d2120899bc7fe59`.

Local evidence, excluded from Git:
`outputs/generator/flux2-klein-4b/verified-small-clutter-v2/` contains the PNG,
metadata sidecar and run manifest. A failed first CLI attempt is retained separately
under `verified-small-clutter/`: the pinned MFLUX version takes a local path through
`--model PATH --base-model flux2-klein-4b`, not `--model-path`. The runner was corrected
before the successful test.

## Visual inspection and limits

The inspected image shows one yellow rubber duck with orange bill and black eyes on
a wooden desk, surrounded by notebooks, pens, laptop, cables and a cup, with windows
and chairs behind it. The white product backdrop is replaced with a detailed room.
The duck is smaller than one fifth of the picture width and has a boxable outline.

This demonstrates that this prompt/reference combination produces a detailed scene.
It does not prove causal superiority to SDXL: the edit prompt and model architecture
are different, and there is no controlled multi-seed comparison. Shape/identity fidelity
is not pixel-exact. The image remains `unreviewed` in the manifest because formal human
dataset acceptance and bounding-box annotation have not happened.

The other four cases, larger resolutions, full batch runtime and detector training
have **not** been hardware-tested in this setup check. Run and inspect those candidates
before selecting this as the project's generator. No improvement in detector performance
is claimed. About 20 GiB of disk space remained after environment and model installation.
