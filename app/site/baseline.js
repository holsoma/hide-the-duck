(function () {
  "use strict";
  async function loadBaseline() {
    try {
      const response = await fetch("assets/training/baseline.json", {cache: "no-cache"});
      if (!response.ok) return;
      const record = await response.json();
      if (record.schema_version !== 1) return;
      const data = record.dataset;
      const rows = [
        ["Dataset", `${data.images} reviewed real photographs`],
        ["Annotation imports", `${data.annotation_imports} exports: ${data.source_import_images.join(" + ")}`],
        ["Split", `${data.counts.train.images} training / ${data.counts.val.images} validation`],
        ["Duck boxes", `${data.counts.train.objects} training / ${data.counts.val.objects} validation`],
        ["No-duck photographs", `${data.counts.train.negatives} training / ${data.counts.val.negatives} validation`],
      ];
      document.querySelectorAll("[data-baseline-facts]").forEach(facts => {
        facts.replaceChildren();
        rows.forEach(([label, value]) => {
          const row = document.createElement("div"), term = document.createElement("dt"), description = document.createElement("dd");
          term.textContent = label; description.textContent = value;
          row.append(term, description); facts.append(row);
        });
      });
    } catch { /* The verified pilot details remain readable without the metadata file. */ }
  }
  loadBaseline();
})();
