# Presenting the live MLOps workflow

On the Windows presentation laptop, open the [published demo](https://holsoma.github.io/hide-the-duck/demo/) in Edge or Chrome. The duck icon beside **User guide** also opens it. The presentation uses saved evidence and local browser interactions. The published page needs no Python installation or model download.

For a local rehearsal or an offline backup, serve the files from the project checkout and open [the local demo](http://127.0.0.1:8000/demo/).

```powershell
py -3 app/serve.py
```

The embedded CoreWeave report and the external DVC example need network access. The project photographs, graphs and review controls are part of the site.

The eight stages use saved evidence. The box edits and reviewer decisions belong to the classroom session. The short progress bars are simulated and can be skipped. Refreshing the tab restores the session. Restart clears its decisions.

1. Browse the ten capture groups, then open the original B1 report. The group gallery contains all 80 diagnostic photos. The report gives counts by condition and a filterable list of individual predictions.
2. Compare photographs and Grad-CAM, then inspect the masking controls. Give the distinction between a localisation heatmap and evidence from changing a specific part of the image.
3. Replay the FLUX job. Accept or withhold each of the eight prepared replacement images. For a shortened presentation, use the recorded selection to retain 014 and withhold the other seven.
4. Replay B1 pre-labelling. Inspect the boxes on every accepted image. On 014, B1 proposed two overlapping boxes for one duck. Remove the duplicate, adjust the visible extent and confirm the annotation. The saved human box is available as an explicit option.
5. Submit under the presenter’s name. Pass the device to someone else to check the boxes. They can request corrections, withhold the batch, or approve the handoff under a different name. This is a local classroom signature.
6. Approval replays the measured training and scoring sequence. The approved selection and coordinates are checked against the historical batch. A different selection has no measured score. Compare B1 with and without additional training on the 40 synthetic images. There were 16 versus 12 false boxes and 71 of 75 ducks found on the diagnostic set. Validation is 40 of 44 with six false boxes for both models.
7. Discuss what a larger audit would need and open the public DVC experiment report. The fixed diagnostic images stand in for recently arrived photos. The real training, image generation and original independent-review status are distinct from the actions performed in the presentation.

## Existing registered scoring API

The separate `--demo-config /path/to/local-run.json` option supports read-only batch scoring through `/api/demo`, `/api/demo/diagnostic` and `/api/demo/validation`.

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
