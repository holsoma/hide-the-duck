(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  function wandbUrl(value, report = false) {
    const url = new URL(value);
    if (url.protocol !== "https:" || url.hostname !== "wandb.ai" || url.port || url.username || url.password || (report && !url.pathname.includes("/reports/"))) {
      throw new Error("Use an HTTPS W&B report embed URL on wandb.ai, copied from Share. Do not paste iframe HTML or an API key.");
    }
    return url.href;
  }
  function showReport(value) {
    const url = wandbUrl(value, true);
    $("training-frame").src = url; $("training-report-link").href = url;
    $("training-report").hidden = false;
    $("training-report-placeholder").hidden = true;
  }
  function fact(label, value) {
    const row = document.createElement("div"), term = document.createElement("dt"), description = document.createElement("dd");
    term.textContent = label; description.textContent = value; row.append(term, description); $("training-metrics").append(row);
  }
  $("training-report-form").addEventListener("submit", event => {
    event.preventDefault();
    try { showReport($("training-report-url").value.trim()); $("training-report-message").textContent = "Report preview opened. This changes this tab only."; }
    catch (error) { $("training-report-message").textContent = error.message; }
  });
  async function initialise() {
    try {
      const response = await fetch("assets/training/summary.json", {cache: "no-cache"});
      if (!response.ok) throw new Error("Saved training results are unavailable. You can still preview a W&B report below.");
      const record = await response.json();
      if (record.schema_version !== 1) throw new Error("This training export version is unsupported.");
      if (record.status !== "complete") {
        $("training-status").textContent = "CoreWeave run y9c7q3bn: measured results and completed settings await export. The dataset counts above are verified; accuracy values will appear after the run is exported.";
      } else {
        $("training-status").textContent = `${record.title} · ${record.epochs_completed} epochs completed · ${record.counts.train.images} training images / ${record.counts.val.images} validation images`;
        for (const [key, label] of [["precision", "Precision"], ["recall", "Recall"], ["map50", "mAP50"], ["map50_95", "mAP50–95"]]) {
          const value = record.metrics[key];
          if (typeof value !== "number" || !Number.isFinite(value) || value < 0 || value > 1) throw new Error("The exported metrics are invalid.");
          fact(label, `${(value * 100).toFixed(1)}%`);
        }
        $("training-metrics").hidden = false; $("training-metric-note").hidden = false;
        for (const plot of record.plots || []) {
          if (!["results.png", "confusion_matrix.png", "BoxPR_curve.png"].includes(plot.filename)) continue;
          const figure = document.createElement("figure"), image = document.createElement("img"), caption = document.createElement("figcaption");
          image.src = `assets/training/${plot.filename}`; image.alt = plot.caption; image.loading = "lazy";
          caption.textContent = plot.caption; figure.append(image, caption); $("training-plots").append(figure);
        }
      }
      if (record.run_url) { $("training-run").href = wandbUrl(record.run_url); $("training-run").hidden = false; }
      if (record.report_embed_url) showReport(record.report_embed_url);
    } catch (error) { $("training-status").textContent = error.message; }
  }
  initialise();
})();
