# LlamaGen evidence audit

Status: **open**. This audit does not alter either trial decision.

## 256 px stage one

The committed manifest lists five CPU generations at 256 px with seeds 11 to 15, settings, timings and five candidate paths. Five PNGs are present in `candidates/`. The recorded review accepts 2 of 5, but the overall decision is **FAILED** and no candidate is approved for detector training. Individual reviewer names, dates, primary rejection reasons, checkpoint hashes and upstream LlamaGen commit cannot be verified from the committed record. The manifest contains personal absolute paths; avoid copying them into further committed summaries.

## 512 px stage two

| Run | Prompt file | Reported observation | Manifest | Images | Review |
| --- | --- | --- | --- | --- | --- |
| v1 | `prompts-v1.json` | User reports live ducks | Missing | Missing | No rows |
| v2 | `prompts.json` | User reports worse results | Missing | Missing | No rows |

These observations are user reports, not measured acceptance counts. The checkout search found no accessible copies of either run in `outputs/`, `experiments/`, or other repository files. The CSV contains only a header. Each run's prompt hash, five seeds and files, 512 px dimensions, model and code revisions, sampler settings, device, timings and memory observations remain unverified. Keep both sets of raw files separately. Do not overwrite either decision.

On the Mac, run these commands from the repository root, then transfer the two resulting archives by an approved private route. They include only files that exist and print a missing-file warning. Keep archives outside Git. Add any memory logs to the matching output directory before export.

```bash
mkdir -p "$HOME/llamagen-evidence-export"
for run in llamagen-xl-stage2-512 llamagen-xl-stage2-512-prompt-v2; do
  dir="outputs/generator/$run"
  if [ ! -f "$dir/manifest.json" ]; then echo "MISSING $dir/manifest.json"; continue; fi
  find "$dir" -maxdepth 1 -type f \( -name 'candidate-*.png' -o -name 'manifest.json' -o -iname '*memory*' \) -print
  tar -czf "$HOME/llamagen-evidence-export/$run.tar.gz" -C outputs/generator "$run"
  shasum -a 256 "$HOME/llamagen-evidence-export/$run.tar.gz"
done
shasum -a 256 experiments/llamagen-512-feasibility/prompts-v1.json experiments/llamagen-512-feasibility/prompts.json
```

After receipt, compare each manifest's `prompt_file_sha256` with its corresponding prompt file. Confirm exact IDs, seeds 51201 to 51205, candidate count, PNG SHA-256 and 512 × 512 dimensions. Inspect model/checkpoint hashes and source commit, settings, actual device, per-image timings and any contemporaneous memory log. Mark absent fields as unavailable. Do not interpret `peak_gpu_memory_mb: null` as a measured zero. Two independent reviewers complete `review.csv`, one row each per candidate and run. Use `candidate_id` in the form `v1/partial-occlusion` or `v2/partial-occlusion`. Each row requires reviewer name, date, `accept` or `reject`, four yes/no criteria, and exactly one primary rejection reason for a reject. Keep reviewer entries private until both have submitted; adjudicate disagreement separately.
