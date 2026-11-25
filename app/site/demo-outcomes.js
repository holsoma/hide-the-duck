/* Recorded evidence only. The decisions made during a replay never change a checkpoint. */
(() => {
  "use strict";
  const assetRoot = new URL("assets/", document.currentScript.src);
  const receiptURL = new URL("demo-run.json", assetRoot);

  function photo(filename, model, caption, alt) {
    const url = new URL("demo-outcomes/" + filename, assetRoot).href;
    return `<figure><figcaption><strong>${model}</strong><span>${caption}</span></figcaption>
      <a class="outcome-photo-link" href="${url}" target="_blank" rel="noopener" aria-label="Enlarge the ${model} prediction in a new tab">
      <img src="${url}" width="596" height="438" alt="${alt}"></a></figure>`;
  }

  function metricRow(name, before, after) {
    const row = document.createElement("tr");
    const heading = document.createElement("th");
    heading.scope = "row";
    heading.textContent = name;
    row.append(heading);
    for (const value of [before, after]) {
      const cell = row.insertCell();
      cell.textContent = value;
    }
    return row;
  }

  function comparison(section, receipt) {
    const original = receipt.models.B1;
    const revised = receipt.models["revised-40"];
    const rows = section.querySelector("tbody");
    const counts = (model, set) => model[set].tp + "/" + model[set].objects;
    rows.replaceChildren(
      metricRow("Diagnostic false boxes", original.diagnostic.fp, revised.diagnostic.fp),
      metricRow("Diagnostic ducks found", counts(original, "diagnostic"), counts(revised, "diagnostic")),
      metricRow("Hidden heads found", original.head_occluded_found + "/10", revised.head_occluded_found + "/10"),
      metricRow("Empty diagnostic photos with a false alarm", original.diagnostic.false_positive_negative_images + "/10", revised.diagnostic.false_positive_negative_images + "/10"),
      metricRow("Validation ducks found", counts(original, "validation"), counts(revised, "validation")),
      metricRow("Validation false boxes", original.validation.fp, revised.validation.fp)
    );
    const text = section.querySelector(".outcome-reading");
    text.textContent = "Four diagnostic photos each lost one false box. The bicycle cover and the poles still hid the two ducks B1 had missed. Both models triggered on three of the ten duck-free photos.";
  }

  function results(section) {
    section.innerHTML = `<div class="outcome-pair">${photo("sticker-original.jpg", "Original B1", "Duck and sticker detected", "A green box marks the hidden blue duck. An orange box marks a sticker on a binder.")}
        ${photo("sticker-revised.jpg", "B1 + synthetic images", "Only the duck detected", "The same shelf and crop. The duck still has a green box. The orange sticker has no box.")}</div>
      <p class="outcome-credit">Same shelf, same crop. The blue duck was digitally recoloured for diagnostic v2. Select a photo to enlarge it.</p>
      <div class="outcome-grid"><div class="outcome-table-wrap"><table><caption>Recorded model comparison</caption>
        <thead><tr><th scope="col">Measure</th><th scope="col">B1 without further training</th><th scope="col">B1 fine-tuned on 40 synthetic images</th></tr></thead>
        <tbody></tbody></table><p class="outcome-reading" role="status">Loading recorded counts…</p>
        <a class="outcome-link" href="${receiptURL.href}" target="_blank" rel="noopener">Open the saved results</a></div>
      <aside class="outcome-decision"><h4>Decision on the synthetic batch</h4>
        <p>The 40 synthetic images reduced false boxes on these photos. The release rule required the model to recover at least one hidden duck. It missed both, so we kept B1 as the reference for the next training experiment.</p>
        <p>A separate rehearsal with the same box produced 13 false boxes. Independent capture setups would help establish how often the reduction holds.</p></aside></div>
      <section class="fragment-evidence" aria-label="Model development experiment"></section>`;
    window.FragmentEvidence.mount(section.querySelector(".fragment-evidence"));
    fetch(receiptURL).then(response => {
      if (!response.ok) throw Error("Missing recorded comparison");
      return response.json();
    }).then(receipt => comparison(section, receipt)).catch(() => {
      section.querySelector(".outcome-reading").textContent = "The saved counts could not be loaded. Reopen this stage to retry.";
    });
  }

  function scale(section) {
    section.innerHTML = `<section class="pool-workflow" aria-labelledby="pool-workflow-heading">
        <h2 id="pool-workflow-heading" class="outcome-title">A public MLOps workflow on GitHub</h2>
        <p class="outcome-intro">DVC’s example trains a model to trace swimming pools in satellite images. GitHub Actions starts the cloud worker. DVC records the data, model and evaluation outputs.</p>
        <figure class="pool-pipeline">
          <figcaption>From a GitHub job to a model evaluation</figcaption>
          <ol class="pool-stages">
            <li><span>GitHub Actions</span><strong>Launch worker</strong><p>A manual run or Studio request starts a CML runner in the cloud.</p></li>
            <li><span>DVC · data_split</span><strong>Split the tiles</strong><p>Prepare separate training and test sets from the pool dataset.</p></li>
            <li><span>DVC · train</span><strong>Train the model</strong><p>Use the training set to fit the model and save its weights.</p></li>
            <li><span>DVC · evaluate</span><strong>Check the masks</strong><p>Read the saved model and test set. Write evaluation metrics and plots.</p></li>
          </ol>
        </figure>
        <div class="pool-evidence">
          <figure class="pool-masks">
            <img src="${new URL("demo-outcomes/pool-mask-example.svg", assetRoot).href}" alt="Illustrated aerial view of a pool beside its labelled and predicted boundaries. The boundaries overlap across most of the pool." width="624" height="210">
            <figcaption><span>Illustrated input tile</span><span>Solid label, dashed prediction</span></figcaption>
          </figure>
          <div class="pool-run">
            <span>Recorded experiment · step 8</span>
            <strong>0.913153 <small>Dice</small></strong>
            <p>Dice measures overlap between predicted and labelled regions. The report records a DynamicUnet model and a batch size of 16.</p>
            <a class="outcome-link" target="_blank" rel="noopener" href="https://github.com/treeverse/example-get-started-experiments/commit/5e9a93fdd75c56788d60fd3bab97b882bf816142#commitcomment-100126189">Open the recorded model report ↗</a>
          </div>
        </div>
        <div class="outcome-external-links">
          <a class="outcome-link" target="_blank" rel="noopener" href="https://github.com/treeverse/example-get-started-experiments/blob/main/.github/workflows/dvc-studio.yml">Inspect the GitHub Actions jobs ↗</a>
          <a class="outcome-link" target="_blank" rel="noopener" href="https://github.com/treeverse/example-get-started-experiments/blob/main/dvc.yaml">Read the DVC pipeline ↗</a>
        </div>
      </section>
      <h3 class="outcome-title">Would the gain hold in the field?</h3>
      <p class="outcome-intro">Here the 80 diagnostic photos stand in for a new delivery of field data. They were collected beforehand and helped shape the generation brief. They show what changed on familiar setups.</p>
      <ol class="outcome-scale-list">
        <li><strong>Collect independent scenes</strong><p>Version incoming photos by capture setup. Have a second reviewer check ambiguous fragments. Reserve newly collected scenes for a final comparison after choosing the candidate.</p></li>
        <li><strong>Run matched batches in parallel</strong><p>A larger trial could generate hundreds or thousands of images, record their references and seeds, and queue several batches. Human reviewers can reject seams, correct uncertain boxes and audit a sample of routine labels.</p></li>
        <li><strong>Test one change at a time</strong><p>For an automated ablation, replace the occluded examples with the same number of ordinary duck images. Keep B1, the training budget and evaluation photos fixed. Repeat each batch across seeds and inspect paired changes across capture setups before promotion.</p></li>
      </ol>`;
  }

  window.DemoOutcomes = {
    mount(container, stage, matchesRecorded) {
      const section = document.createElement("section");
      section.className = "demo-outcomes";
      section.setAttribute("aria-label", stage === "results" ? "Recorded comparison and release decision" : "Production workflow");
      container.replaceChildren(section);
      if (stage === "results") results(section);
      else if (stage === "scale") scale(section);
    }
  };
})();
