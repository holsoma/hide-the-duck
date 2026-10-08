(function () {
  "use strict";
  const coreweaveReportPath = /^\/wandb\/monkeyyey-singapore-institute-of-technology\/hide-the-duck\/reports\/[A-Za-z0-9_-]+\/?$/;
  function trainingUrl(value, report = false) {
    const url = new URL(value);
    const allowedHost = url.hostname === "wandb.ai" && (!report || url.pathname.includes("/reports/"));
    const coreweaveReport = report && url.hostname === "forge.coreweave.com" && coreweaveReportPath.test(url.pathname);
    if (url.protocol !== "https:" || (!allowedHost && !coreweaveReport) || url.port || url.username || url.password || /\s/.test(value)) {
      throw new Error("Use an HTTPS report URL on wandb.ai or a CoreWeave report for this Hide the Duck project. Do not paste iframe HTML or an API key.");
    }
    return url.href;
  }
  if (typeof module === "object" && module.exports) {
    module.exports = {trainingUrl};
    return;
  }
  const $ = id => document.getElementById(id);
  let previewSelected = false;
  function showReport(value) {
    const url = trainingUrl(value, true);
    $("training-frame").src = url; $("training-report-link").href = url;
    $("training-report").hidden = false;
  }
  function fact(label, value) {
    const row = document.createElement("div"), term = document.createElement("dt"), description = document.createElement("dd");
    term.textContent = label; description.textContent = value; row.append(term, description); $("training-metrics").append(row);
  }
  $("training-report-form").addEventListener("submit", event => {
    event.preventDefault();
    try {
      showReport($("training-report-url").value.trim()); previewSelected = true;
      $("training-report-message").textContent = "Report preview opened. This changes this tab only.";
    }
    catch (error) { $("training-report-message").textContent = error.message; }
  });
  async function initialise() {
    try {
      const response = await fetch("assets/training/summary.json", {cache: "no-cache"});
      if (!response.ok) throw new Error("Saved training results are unavailable. You can still preview a W&B report below.");
      const record = await response.json();
      if (record.schema_version !== 1) throw new Error("This training export version is unsupported.");
      if (record.status !== "complete") {
        $("training-status").textContent = "CoreWeave run y9c7q3bn: the embedded report below contains the training curves, completed settings and selected-checkpoint results.";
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
      if (record.run_url) { $("training-run").href = trainingUrl(record.run_url); $("training-run").hidden = false; }
      if (record.report_embed_url && !previewSelected) showReport(record.report_embed_url);
    } catch (error) { $("training-status").textContent = error.message; }
  }
  initialise();
})();
