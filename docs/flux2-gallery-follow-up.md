# FLUX.2 gallery follow-up

## Website presentation

Keep the experiment panels in chronological order: LlamaGen 256 px, LlamaGen 512 px, then FLUX.2 Klein. Keep FLUX.2 expanded by default and start both LlamaGen panels collapsed. Describe the shared reference and visible scenes without repeated warnings about missing run records or empty metadata fields.

This maintenance note is for repository work. It is not included in the website's public document list.

## Records to add in the next iteration

The five JPEGs supplied on 8 October 2026 use the same reference image, as confirmed by the user. Original run manifests and metadata sidecars were not supplied. Preserve the unknown values in `app/site/assets/flux2-klein/evidence.json` until the corresponding records are available.

- Obtain the original generated images and their run manifests or metadata sidecars.
- Match each displayed image to its exact executed prompt, seed, generation time and output checksum.
- Record the reference image checksum and verify that it matches the shared input used for all five outputs.
- Record the executed model revision, quantisation, runtime version, steps, guidance, dimensions and other generation settings.
- Record the hardware and any measured memory use with the run to which they belong.
- Update the evidence record and any useful website run details from those records. Show supplied values; omit empty fields and missing-record warnings from the gallery.

The documented branch configuration and its separate single-case setup run are not measurements for all five uploaded JPEGs. Do not fill their unknown values from branch defaults or copy that separate run's timing and memory measurements to the gallery images.

## Existing source records

The source branch is `feat/flux2-klein-feasibility`, commit `9f821e0450c25ca868db914c035370ef9cfdf3c7`. The current evidence JSON retains the branch prompts, documented configuration, separate setup measurements and provenance fields for later reconciliation. Gallery scene assignments are based on the visible images. Formal image review and bounding-box annotation remain separate work.
