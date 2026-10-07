(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  let connected = false, file = null, imageUrl = null, resultUrl = null, prediction = null, resultBlob = null, busy = false, loading = false, selection = 0;
  const message = text => { $("detector-message").textContent = text; };
  function clearResult() {
    prediction = null; resultBlob = null;
    if (resultUrl) URL.revokeObjectURL(resultUrl);
    resultUrl = null; $("detector-result").removeAttribute("src"); $("detector-result").hidden = true;
    $("detector-result-empty").hidden = false; $("detector-details").hidden = true; $("detector-result-count").textContent = "Awaiting prediction";
  }
  async function chooseImage(candidate) {
    if (!candidate || busy) return;
    if (!["image/jpeg", "image/png"].includes(candidate.type) || !candidate.size || candidate.size > 16 * 1024 * 1024) {
      message("Choose a JPEG or PNG image no larger than 16 MB. The previous image was kept."); return;
    }
    const token = ++selection, url = URL.createObjectURL(candidate), image = new Image();
    loading = true; $("detector-run").disabled = true; $("detector-sample").disabled = true;
    message("Reading the selected photograph…");
    try {
      await new Promise((resolve, reject) => { image.onload = resolve; image.onerror = reject; image.src = url; });
      if (token !== selection) { URL.revokeObjectURL(url); return; }
      if (image.naturalWidth * image.naturalHeight > 24000000) throw new Error("Choose an image no larger than 24 million pixels.");
      if (imageUrl) URL.revokeObjectURL(imageUrl);
      imageUrl = url; file = candidate; clearResult();
      $("detector-original").src = url; $("detector-original").hidden = false; $("detector-original-empty").hidden = true;
      $("detector-image-name").textContent = candidate.name; $("detector-run").disabled = !connected;
      message(connected ? "Photograph ready. Select Run detector." : "Photograph ready. Connect a duck checkpoint to enable prediction.");
    } catch (error) { URL.revokeObjectURL(url); if (token === selection) message(error.message || "The image could not be decoded. Choose another JPEG or PNG."); }
    finally { if (token === selection) { loading = false; $("detector-run").disabled = !connected || !file || busy; $("detector-sample").disabled = busy; } }
  }
  $("detector-upload").addEventListener("change", event => { const candidate = event.target.files[0]; event.target.value = ""; chooseImage(candidate); });
  $("detector-sample").addEventListener("click", async () => {
    try {
      const response = await fetch("evidence/raw-image.jpg");
      if (!response.ok) throw new Error("The project sample is unavailable in this checkout. Choose your own photograph.");
      await chooseImage(new File([await response.blob()], "duck-smoke.jpg", {type: "image/jpeg"}));
    } catch (error) { message(error.message); }
  });
  function setFacts(value) {
    const facts = $("detector-facts"); facts.replaceChildren();
    const rows = [
      ["Checkpoint", value.checkpoint], ["Checkpoint SHA-256", value.version],
      ["Image dimensions", `${value.image_width} × ${value.image_height}`], ["Backend", "Local Python server"],
      ["Preprocessing", `${value.timing.preprocessing_ms.toFixed(1)} ms`],
      ["Inference", `${value.timing.inference_ms.toFixed(1)} ms`],
      ["Postprocessing", `${value.timing.postprocessing_ms.toFixed(1)} ms`],
      ["Prediction settings", `confidence ${value.settings.confidence} · IoU ${value.settings.iou} · ${value.settings.image_size} px · ${value.device}`],
    ];
    rows.forEach(([label, text]) => { const row = document.createElement("div"), term = document.createElement("dt"), description = document.createElement("dd"); term.textContent = label; description.textContent = text; row.append(term, description); facts.append(row); });
    const body = $("detector-boxes"); body.replaceChildren();
    value.boxes.forEach((box, index) => {
      const row = document.createElement("tr");
      [index + 1, `${(box.confidence * 100).toFixed(1)}%`, box.x_min.toFixed(1), box.y_min.toFixed(1), box.x_max.toFixed(1), box.y_max.toFixed(1)].forEach(text => { const cell = document.createElement("td"); cell.textContent = text; row.append(cell); }); body.append(row);
    });
    if (!value.boxes.length) { const row = document.createElement("tr"), cell = document.createElement("td"); cell.colSpan = 6; cell.textContent = "No ducks detected at the configured confidence threshold."; row.append(cell); body.append(row); }
  }
  $("detector-run").addEventListener("click", async () => {
    if (!connected || !file || busy || loading) return;
    busy = true; $("detector-run").disabled = true; $("detector-upload").disabled = true; $("detector-sample").disabled = true;
    clearResult(); message("Running the loaded duck checkpoint…");
    const controller = new AbortController(), timeout = setTimeout(() => controller.abort(), 120000);
    try {
      const response = await fetch("api/predict", {method: "POST", headers: {"Content-Type": file.type}, body: file, signal: controller.signal});
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.message || "Prediction failed.");
      prediction = payload.prediction;
      const pixels = Uint8Array.from(atob(payload.annotated_png), character => character.charCodeAt(0));
      resultBlob = new Blob([pixels], {type: "image/png"}); resultUrl = URL.createObjectURL(resultBlob);
      $("detector-result").src = resultUrl; $("detector-result").hidden = false; $("detector-result-empty").hidden = true;
      $("detector-result-count").textContent = `${prediction.boxes.length} ducks detected`; setFacts(prediction); $("detector-details").hidden = false;
      message(prediction.boxes.length ? "Prediction complete. Check the boxes against the photograph." : "Prediction complete. No ducks detected at the configured threshold. This does not confirm that the image contains no duck.");
    } catch (error) { clearResult(); message(error.name === "AbortError" ? "Prediction took more than two minutes. Check the local server before trying again." : error.message); }
    finally { clearTimeout(timeout); busy = false; $("detector-run").disabled = !connected || !file; $("detector-upload").disabled = false; $("detector-sample").disabled = false; }
  });
  function download(blob, name) { const url = URL.createObjectURL(blob), anchor = document.createElement("a"); anchor.href = url; anchor.download = name; document.body.append(anchor); anchor.click(); anchor.remove(); setTimeout(() => URL.revokeObjectURL(url), 60000); }
  $("detector-json").addEventListener("click", () => { if (prediction) download(new Blob([JSON.stringify(prediction, null, 2) + "\n"], {type: "application/json"}), "duck-prediction.json"); });
  $("detector-png").addEventListener("click", () => { if (resultBlob) download(resultBlob, "duck-prediction.png"); });
  async function initialise() {
    if (document.documentElement.dataset.siteMode === "static" || !["localhost", "127.0.0.1", "[::1]"].includes(location.hostname)) {
      $("detector-guide").href = "source-docs/baseline.md.txt";
      $("detector-local-link").hidden = false;
      $("detector-status").textContent = "LOCAL SERVER REQUIRED"; $("detector-setup").textContent = "Training results work on this site. To predict on a photograph, start the server on your Mac and open the local detector."; return;
    }
    try {
      const response = await fetch("api/detector");
      if (!response.ok) throw new Error("Detector status is unavailable. Restart the local server from the baseline branch.");
      const status = await response.json(); connected = status.configured && status.live_inference;
      $("detector-status").textContent = connected ? "DUCK CHECKPOINT CONNECTED" : "NO CHECKPOINT CONNECTED";
      $("detector-setup").textContent = connected ? `${status.model} · ${status.device} · confidence ${status.confidence} · IoU ${status.iou} · image size ${status.image_size}` : "Train the baseline, then start this server with --checkpoint pointing to best.pt.";
      $("detector-run").disabled = !connected || !file || loading;
    } catch (error) { $("detector-status").textContent = "LOCAL SERVER REQUIRED"; $("detector-setup").textContent = error.message; $("detector-guide").href = "source-docs/baseline.md.txt"; }
  }
  initialise();
})();
