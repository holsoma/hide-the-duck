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
      metricRow("Ducks with hidden heads found", original.head_occluded_found + "/10", revised.head_occluded_found + "/10"),
      metricRow("Validation ducks found", counts(original, "validation"), counts(revised, "validation")),
      metricRow("Validation false boxes", original.validation.fp, revised.validation.fp)
    );
    section.querySelector(".outcome-reading").hidden = true;
  }

  function results(section) {
    section.innerHTML = `<div class="outcome-pair">${photo("sticker-original.jpg", "Original B1", "Duck and sticker detected", "A green box marks the hidden blue duck. An orange box marks a sticker on a binder.")}
        ${photo("sticker-revised.jpg", "B1 + synthetic images", "Only the duck detected", "The same shelf and crop. The duck still has a green box. The orange sticker has no box.")}</div>
      <p class="outcome-credit">Same shelf photo and crop. The duck was digitally recoloured blue in diagnostic v2.</p>
      <div class="outcome-grid"><div class="outcome-table-wrap"><table><caption>Recorded model comparison</caption>
        <thead><tr><th scope="col">Measure</th><th scope="col">B1 without further training</th><th scope="col">B1 fine-tuned on 40 synthetic images</th></tr></thead>
        <tbody></tbody></table><p class="outcome-reading" role="status">Loading recorded counts…</p>
        <a class="outcome-link" href="${receiptURL.href}" target="_blank" rel="noopener">Open the saved results</a></div>
      <aside class="outcome-decision"><h2>Release decision</h2>
        <p><strong>Keep original B1.</strong> The candidate drew four fewer false boxes, but still missed both target fragments. The release rule required it to recover at least one.</p>
        <h3>Did weighting small boxes help?</h3>
        <p>In three follow-up pairs, both methods found the labelled bicycle fragment and missed the poles fragment. Weighting added validation false boxes in every pair.</p></aside></div>`;
    return fetch(receiptURL).then(response => {
      if (!response.ok) throw Error("Missing recorded comparison");
      return response.json();
    }).then(receipt => comparison(section, receipt)).catch(() => {
      section.querySelector(".outcome-reading").textContent = "The saved counts could not be loaded. Reopen this stage to retry.";
    });
  }

  window.DemoOutcomes = {
    mount(container) {
      const section = document.createElement("section");
      section.className = "demo-outcomes";
      section.setAttribute("aria-label", "Recorded comparison and release decision");
      container.replaceChildren(section);
      return results(section);
    }
  };
})();
