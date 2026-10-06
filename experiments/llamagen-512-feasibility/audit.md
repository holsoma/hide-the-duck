# LlamaGen evidence audit

Status: **open: uploaded image and manifest availability confirmed; independent review and remaining provenance checks pending**. This audit does not alter either trial decision.

## 256 px stage one

The committed manifest lists five CPU generations at 256 px with seeds 11 to 15, settings, timings and five candidate paths. Five PNGs are present in `candidates/`. The recorded review accepts 2 of 5, but the overall decision is **FAILED** and no candidate is approved for detector training. Individual reviewer names, dates, primary rejection reasons, checkpoint hashes and upstream LlamaGen commit cannot be verified from the committed record. The manifest contains personal absolute paths; avoid copying them into further committed summaries.

## 512 px stage two

| Run | Prompt file | Reported observation | Manifest | Images | Review |
| --- | --- | --- | --- | --- | --- |
| v1 | `prompts-v1.json` | User reports live ducks | Present | 5 present | No rows |
| v2 | `prompts.json` | User reports worse results | Present | 5 present | No rows |

Both batches are now present in their separate directories under `outputs/generator/`. Each manifest lists five candidates with seeds 51201 to 51205, and all ten PNGs have 512 × 512 dimensions. The prompt hashes match their corresponding preserved prompt files. The uploaded records include checkpoint and tokenizer hashes, sampler settings, MPS execution and per-image timings. Both record upstream commit `ce98ec41803a74a90ce68c40ababa9eaeffeb4ec` with a dirty working tree, so the exact local source modifications remain unresolved. The recorded checkpoint hashes have not been checked against the original weights in this checkout.

The user observations are not measured acceptance counts. A spot check of the partial-occlusion image in each batch is documented in [the results](results.md), but the review CSV still contains only a header. Neither manifest supplies per-image SHA-256 values, and the runners explicitly did not measure reliable peak MPS memory. Keep both sets of raw files separately and preserve their decisions.

The original transfer commands below are retained for any additional source-machine evidence. Re-exporting the already uploaded images and manifests is no longer a prerequisite for their review. Keep raw archives outside Git and do not publish private machine paths. Add any contemporaneous memory logs to the matching output directory before an additional export.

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

Remaining provenance work is to retain image checksums, verify the original checkpoint files against their recorded hashes and preserve the dirty source-tree changes if available. Mark absent fields as unavailable. Do not interpret a null memory field as a measured zero. Two independent reviewers complete `review.csv`, one row each per candidate and run. Use `candidate_id` in the form `v1/partial-occlusion` or `v2/partial-occlusion`. Each row requires reviewer name, date, `accept` or `reject`, four yes/no criteria, and exactly one primary rejection reason for a reject. Keep reviewer entries private until both have submitted; adjudicate disagreement separately.

The authorised public gallery can display these raw candidates with sanitised metadata. Original manifests containing private paths are excluded. See the [generator evidence guide](../../docs/generator-evidence.md) for publication limits and the distinction between an available image and an accepted training example.
