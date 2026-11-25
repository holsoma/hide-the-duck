(function () {
  "use strict";
  const $ = id => document.getElementById(id), core = DuckDetectorCore;
  const loopback = ["localhost", "127.0.0.1", "[::1]"];
  const isLocalPage = document.documentElement.dataset.siteMode !== "static" && loopback.includes(location.hostname);
  let endpoint = isLocalPage ? location.origin : "http://127.0.0.1:8000";
  let connected = false, serverStatus = null, connectionVersion = 0;
  let file = null, imageUrl = null, resultUrl = null, prediction = null, resultBlob = null;
  let busy = false, loading = false, selection = 0, checking = false;
  let presets = [], selectedPresetId = null;
  const message = text => { $("detector-message").textContent = text; };
  function updateRunButton() {
    $("detector-run").disabled = !connected || !file || busy || loading || checking;
    $("detector-random").disabled = !presets.length || busy || loading;
  }
  function connection(state, label, text) {
    $("detector-status").dataset.state = state; $("detector-status-label").textContent = label;
    $("detector-setup").textContent = text;
  }
  try {
    const saved = sessionStorage.getItem("hide-duck-local-endpoint");
    if (saved) endpoint = core.localEndpoint(saved);
  } catch { /* Keep the default if storage is unavailable or invalid. */ }
  $("detector-endpoint").value = endpoint;

  function clearResult() {
    prediction = null; resultBlob = null;
    if (resultUrl) URL.revokeObjectURL(resultUrl);
    resultUrl = null; $("detector-result").removeAttribute("src"); $("detector-result").hidden = true;
    $("detector-result-empty").hidden = false; $("detector-details").hidden = true;
    $("detector-result-count").textContent = "Awaiting prediction";
  }
  async function chooseImage(candidate, token = ++selection, presetId = null) {
    if (!candidate || busy || token !== selection) return;
    if (!["image/jpeg", "image/png"].includes(candidate.type) || !candidate.size || candidate.size > 16 * 1024 * 1024) {
      loading = false; updateRunButton(); message("Choose a JPEG or PNG image no larger than 16 MB. The previous image was kept."); return false;
    }
    const url = URL.createObjectURL(candidate), image = new Image();
    loading = true; updateRunButton(); message("Reading the selected photograph…");
    try {
      await new Promise((resolve, reject) => { image.onload = resolve; image.onerror = reject; image.src = url; });
      if (token !== selection) { URL.revokeObjectURL(url); return false; }
      if (image.naturalWidth * image.naturalHeight > 24000000) throw new Error("Choose an image no larger than 24 million pixels.");
      if (imageUrl) URL.revokeObjectURL(imageUrl);
      imageUrl = url; file = candidate; clearResult();
      selectedPresetId = presetId;
      $("detector-preset-id").textContent = presetId ? `Preset ${presetId}` : "No preset selected";
      $("detector-original").src = url; $("detector-original").hidden = false; $("detector-original-empty").hidden = true;
      $("detector-image-name").textContent = candidate.name;
      message(connected ? "Photograph ready. Select Run detector." : "Photograph ready. Start a duck checkpoint and check the connection to enable prediction.");
      return true;
    } catch (error) {
      URL.revokeObjectURL(url);
      if (token === selection) message(error.message || "The image could not be decoded. Choose another JPEG or PNG.");
      return false;
    } finally { if (token === selection) { loading = false; updateRunButton(); } }
  }
  $("detector-upload").addEventListener("change", event => {
    const candidate = event.target.files[0]; event.target.value = "";
    if (candidate && !busy) chooseImage(candidate);
  });
  async function choosePreset(entry) {
    if (busy) return;
    const token = ++selection;
    loading = true; updateRunButton(); message(`Loading preset ${entry.id}…`);
    try {
      const response = await fetch(entry.image);
      if (!response.ok) throw new Error("This photograph is unavailable. Try another random sample or upload your own image.");
      const blob = await response.blob();
      if (token !== selection) return;
      await chooseImage(new File([blob], entry.image.split("/").pop(), {type: "image/jpeg"}), token, entry.id);
    } catch (error) { if (token === selection) message(error.message); }
    finally { if (token === selection) { loading = false; updateRunButton(); } }
  }
  $("detector-random").addEventListener("click", () => {
    if (busy || !presets.length) return;
    const choices = presets.length > 1 ? presets.filter(entry => entry.id !== selectedPresetId) : presets;
    choosePreset(choices[Math.floor(Math.random() * choices.length)]);
  });
  async function loadPresets() {
    try {
      const response = await fetch("assets/collection.json", {cache: "no-cache"});
      if (!response.ok) throw new Error("Preset photographs are unavailable. Upload your own image instead.");
      const collection = await response.json();
      const requestedPreset = new URL(location.href).searchParams.get("preset");
      const ids = new Set();
      for (const entry of Array.isArray(collection.gallery) ? collection.gallery : []) {
        if (!entry || typeof entry.id !== "string" || !/^[a-z0-9_-]+$/.test(entry.id) || ids.has(entry.id)
            || !entry.image || entry.split !== "train" || entry.reviewStatus !== "approved"
            || !/^assets\/gallery\/[a-z0-9_-]+\.jpg$/.test(entry.image)) continue;
        ids.add(entry.id); presets.push(entry);
      }
      if (!presets.length) throw new Error("Preset photographs are unavailable. Upload your own image instead.");
      const initialPreset = presets.find(entry => entry.id === requestedPreset);
      if (initialPreset && selection === 0) choosePreset(initialPreset);
    } catch (error) { $("detector-preset-help").textContent = error.message; message(error.message); }
    finally { updateRunButton(); }
  }
  function setFacts(value) {
    const facts = $("detector-facts"); facts.replaceChildren();
    const ms = value => Number.isFinite(value) ? `${value.toFixed(1)} ms` : "Unavailable";
    const rows = [
      ["Checkpoint", value.checkpoint], ["Checkpoint SHA-256", value.version],
      ["Image dimensions", `${value.image_width} × ${value.image_height}`], ["Device", value.device],
      ["Preprocessing", ms(value.timing.preprocessing_ms)], ["Model inference", ms(value.timing.inference_ms)],
      ["Postprocessing", ms(value.timing.postprocessing_ms)], ["Server prediction", ms(value.server_timing?.prediction_ms)],
      ["PNG rendering", ms(value.server_timing?.rendering_ms)], ["Total server request", ms(value.server_timing?.total_ms)],
      ["Browser request", ms(value.browser_request_ms)],
      ["Prediction settings", `confidence ${value.settings.confidence} · overlap threshold ${value.settings.iou} · ${value.settings.image_size} px`],
    ];
    rows.forEach(([label, text]) => {
      const row = document.createElement("div"), term = document.createElement("dt"), description = document.createElement("dd");
      term.textContent = label; description.textContent = text; row.append(term, description); facts.append(row);
    });
    const body = $("detector-boxes"); body.replaceChildren();
    value.boxes.forEach((box, index) => {
      const row = document.createElement("tr");
      [index + 1, `${(box.confidence * 100).toFixed(1)}%`, box.x_min.toFixed(1), box.y_min.toFixed(1), box.x_max.toFixed(1), box.y_max.toFixed(1)].forEach(text => {
        const cell = document.createElement("td"); cell.textContent = text; row.append(cell);
      }); body.append(row);
    });
    if (!value.boxes.length) {
      const row = document.createElement("tr"), cell = document.createElement("td"); cell.colSpan = 6;
      cell.textContent = "No ducks detected at the configured confidence threshold."; row.append(cell); body.append(row);
    }
  }
  function setBusy(value) {
    busy = value; updateRunButton();
    ["detector-upload", "detector-endpoint", "detector-check"].forEach(id => { $(id).disabled = value; });
    $("detector-run").textContent = value ? "Running detector…" : "Run detector ↗";
  }
  async function checkConnection() {
    if (busy) return;
    const version = ++connectionVersion;
    connected = false; serverStatus = null; checking = true; updateRunButton();
    $("detector-check").disabled = true;
    try {
      endpoint = core.localEndpoint($("detector-endpoint").value.trim());
      $("detector-local-page").href = `${endpoint}/detector.html`;
      try { sessionStorage.setItem("hide-duck-local-endpoint", endpoint); } catch { /* Optional preference. */ }
    } catch (error) {
      checking = false; $("detector-check").disabled = false;
      connection("offline", "INVALID LOCAL ADDRESS", error.message); updateRunButton(); return;
    }
    connection("checking", "CHECKING LOCAL MODEL", `Checking ${endpoint}…`);
    const controller = new AbortController(), timeout = setTimeout(() => controller.abort(), 5000);
    try {
      const response = await fetch(`${endpoint}/api/detector`, {cache: "no-store", credentials: "omit", signal: controller.signal});
      if (!response.ok) throw new Error(`Local server returned HTTP ${response.status}. Check its version and allowed origin.`);
      const status = await response.json();
      if (version !== connectionVersion) return;
      serverStatus = status;
      connected = status.configured === true && status.live_inference === true && status.state === "checkpoint_loaded"
        && typeof status.model === "string" && typeof status.version === "string";
      const modelLabel = status.version === "sha256:00d06d2ed754f1ab1230cd199baf7b3dca2d3b40fb78a58e174fcaacca5ad48b"
        ? "ORIGINAL B1 LOADED" : "DUCK CHECKPOINT LOADED";
      connection(connected ? "connected" : "unloaded", connected ? modelLabel : "SERVER RUNNING / NO CHECKPOINT",
        connected ? `${status.model} · ${status.device} · confidence ${status.confidence} · overlap threshold ${status.iou} · ${status.image_size} px`
          : "The Python server is reachable. Start it with --checkpoint checkpoints/b1.pt to load original B1.");
    } catch (error) {
      if (version === connectionVersion) {
        connected = false; serverStatus = null;
        connection("offline", "LOCAL MODEL UNAVAILABLE", error.name === "TypeError" || error.name === "AbortError"
          ? `Cannot reach ${endpoint}. Start the server, allow local network access in your browser, then check again. You can also open the local detector page below.`
          : error.message);
      }
    } finally {
      clearTimeout(timeout);
      if (version === connectionVersion) { checking = false; $("detector-check").disabled = false; updateRunButton(); }
    }
  }
  $("detector-connect").addEventListener("submit", event => { event.preventDefault(); checkConnection(); });
  $("detector-endpoint").addEventListener("input", () => {
    ++connectionVersion; checking = false; connected = false; serverStatus = null;
    $("detector-check").disabled = false;
    connection("offline", "CONNECTION NOT CHECKED", "Select Check connection to verify this local address."); updateRunButton();
  });
  $("detector-run").addEventListener("click", async () => {
    if (!connected || !file || busy || loading || checking) return;
    const expectedVersion = serverStatus.version, address = endpoint, input = file;
    setBusy(true); clearResult(); message("Running the locally loaded duck checkpoint…");
    const controller = new AbortController(), timeout = setTimeout(() => controller.abort(), 120000), started = performance.now();
    let connectionFailed = false;
    try {
      const response = await fetch(`${address}/api/predict`, {method: "POST", headers: {"Content-Type": input.type}, body: input, credentials: "omit", signal: controller.signal});
      const payload = await response.json();
      if (!response.ok) { if ([403, 503].includes(response.status)) connectionFailed = true; throw new Error(payload.message || `Prediction failed (HTTP ${response.status}).`); }
      prediction = core.validatePrediction(payload);
      prediction.browser_request_ms = performance.now() - started;
      prediction.browser_timing_note = "Upload through complete JSON download; includes local transport, server processing and response parsing.";
      const pixels = Uint8Array.from(atob(payload.annotated_png), character => character.charCodeAt(0));
      resultBlob = new Blob([pixels], {type: "image/png"}); resultUrl = URL.createObjectURL(resultBlob);
      const resultImage = new Image();
      await new Promise((resolve, reject) => {
        resultImage.onload = resolve;
        resultImage.onerror = () => reject(new Error("The result image could not be decoded. Check the local server and try again."));
        resultImage.src = resultUrl;
      });
      $("detector-result").src = resultUrl; $("detector-result").hidden = false; $("detector-result-empty").hidden = true;
      $("detector-result-count").textContent = `${prediction.boxes.length} ${prediction.boxes.length === 1 ? "duck" : "ducks"} detected`;
      setFacts(prediction); $("detector-details").hidden = false;
      if (prediction.version !== expectedVersion) {
        message("Prediction complete. The checkpoint changed since the connection check. The result record identifies the checkpoint used."); connectionFailed = true;
      } else message(prediction.boxes.length ? "Prediction complete. Check the boxes against the photograph." : "Prediction complete. No ducks detected at this threshold. This does not confirm that the photograph contains no duck.");
    } catch (error) {
      clearResult();
      connectionFailed ||= error.name === "TypeError" || error.name === "AbortError";
      message(error.name === "AbortError" ? "Prediction took more than two minutes. Check the local server before trying again." : error.message);
    } finally {
      clearTimeout(timeout); setBusy(false);
      if (connectionFailed) checkConnection();
    }
  });
  function download(blob, name) {
    const url = URL.createObjectURL(blob), anchor = document.createElement("a"); anchor.href = url; anchor.download = name;
    document.body.append(anchor); anchor.click(); anchor.remove(); setTimeout(() => URL.revokeObjectURL(url), 60000);
  }
  $("detector-json").addEventListener("click", () => { if (prediction) download(new Blob([JSON.stringify(prediction, null, 2) + "\n"], {type: "application/json"}), "duck-prediction.json"); });
  $("detector-png").addEventListener("click", () => { if (resultBlob) download(resultBlob, "duck-prediction.png"); });
  window.addEventListener("pagehide", () => { if (imageUrl) URL.revokeObjectURL(imageUrl); if (resultUrl) URL.revokeObjectURL(resultUrl); });
  window.addEventListener("focus", () => { if (!checking && !busy) checkConnection(); });
  document.addEventListener("visibilitychange", () => { if (!document.hidden && !checking && !busy) checkConnection(); });
  setInterval(() => { if (!document.hidden && !checking && !busy) checkConnection(); }, 30000);
  checkConnection(); loadPresets();
})();
