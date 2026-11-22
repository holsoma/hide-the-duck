# Presenter dashboard

The public dashboard at `demo/` can replay one completed B1 pass. Its unlisted URL is public. The optional Python service scores only locally registered models and datasets. Start a service from the branch checkout using the project's baseline environment.

```shell
python app/serve.py --demo-config /path/to/local-run.json --device auto
```

Open `http://127.0.0.1:8000/demo/` and select **Connect**. The hosted project origin can also connect to the loopback service. For a static preview served from another local port, pass its exact origin with `--allowed-origin`. The local service needs the project installed from this checkout. The Pages export needs only the Python standard library.

## Register a run locally

Store the following JSON outside the public site. Paths resolve relative to the registration file. Fill the values from a real run. Missing files disable the affected stage. Use the prepared diagnostic data and the real B1 train/validation or validation-only YAML. All 50 validation images must have reviews. The diagnostic review status can be provisional. The fingerprint comes from the corresponding prepared dataset manifest. The checkpoint hashes identify the exact saved weights. The approved batch hash identifies the reviewed training batch used by the candidate.

```json
{
  "run_id": "<completed-pass-id>",
  "confidence": 0.25,
  "target_category": "head-occluded",
  "diagnostic": {"data": "diagnostic/data.yaml", "fingerprint": "<sha256>"},
  "validation": {"data": "b1/data.yaml", "fingerprint": "<sha256>"},
  "B1": {"checkpoint": "weights/b1.pt", "sha256": "<sha256>"},
  "candidate": {"checkpoint": "weights/candidate.pt", "sha256": "<sha256>"},
  "approved_batch_sha256": "<sha256>"
}
```

A diagnostic job scores B1 on 80 photos. A validation job scores both models on the same 50 photos. The service checks data and weight identities before inference, uses the diagnostic runner’s preprocessing and matching rules, and reports misses by condition and affected capture group. A failed verification stops the job. The current job and result are kept in memory until the next job or server restart. Use the experiment record to retain release evidence.

## Publish a recorded pass

Fill `app/site/assets/demo-run.json` from a completed experiment. Each stage can remain null until evidence is available. Use the same run ID, dataset identities, batch identity and weight hashes as the scoring registration. Manually verify all links against the saved run. Only include public-safe assets and aggregate results. Local filesystem paths and raw private inputs belong in the local registration.

| Stage | Recorded fields |
| --- | --- |
| diagnostic | condition, reason, dataset_fingerprint, b1_sha256, confidence |
| generation | image_id, prompt, seed, source_reference, image |
| review | image_id, decision, correction, review_image, approved_batch_sha256 |
| training | b1_sha256, approved_batch_sha256, image_count, candidate_sha256 |
| evaluation | dataset_fingerprint, confidence, candidate_sha256, results, decision, reason |

Image paths are relative to the site and start with `assets/`. Supply a reviewed overlay for `review_image`. The evaluation results object has one entry per model. Each entry contains numeric `target_misses`, `ordinary_detected`, `ordinary_objects` and `false_boxes_on_negatives`. A release decision records the team's choice. Scoring the demo never changes a deployed model.

## Update public evidence

Keep dated report links in `app/site/assets/reports.json`. The detector embeds the most recent published entry. The diagnostic exporter updates the matching published report receipt and regenerates evidence without rewriting the gallery interface.

For edited Remotion clips, place the public MP4 and English WebVTT file in the site assets. The four chapter figures in `app/site/index.html` each have empty `data-workflow-clip` and `data-captions` attributes. Set both to site-relative paths for that chapter. Its still preview becomes a user-controlled video with English captions. The written steps stay below the player.
