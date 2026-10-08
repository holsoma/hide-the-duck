(function (root) {
  "use strict";
  function localEndpoint(value) {
    let url;
    try { url = new URL(value); } catch { throw new Error("Enter a local address such as http://127.0.0.1:8000."); }
    if (url.protocol !== "http:" || !["127.0.0.1", "localhost", "[::1]"].includes(url.hostname)
        || url.username || url.password || url.search || url.hash || url.pathname !== "/") {
      throw new Error("Use an HTTP localhost address with a port, without a path or credentials.");
    }
    return url.origin;
  }
  function validatePrediction(payload) {
    const p = payload?.prediction;
    const number = value => typeof value === "number" && Number.isFinite(value) && value >= 0;
    if (!p || !Array.isArray(p.boxes) || !number(p.image_width) || !number(p.image_height)
        || p.image_width === 0 || p.image_height === 0 || !p.timing || !p.settings
        || typeof p.checkpoint !== "string" || !p.checkpoint.trim()
        || typeof p.version !== "string" || !/^(?:sha256:)?[a-f0-9]{64}$/.test(p.version)
        || !number(p.settings.confidence) || p.settings.confidence > 1
        || !number(p.settings.iou) || p.settings.iou > 1
        || !Number.isInteger(p.settings.image_size) || p.settings.image_size <= 0
        || typeof p.device !== "string" || !p.device
        || !["preprocessing_ms", "inference_ms", "postprocessing_ms"].every(key => number(p.timing[key]))
        || !p.boxes.every(box => ["x_min", "y_min", "x_max", "y_max", "confidence"].every(key => number(box[key]))
          && box.confidence <= 1 && box.x_max > box.x_min && box.y_max > box.y_min
          && box.x_max <= p.image_width && box.y_max <= p.image_height)) {
      throw new Error("The local server returned an invalid prediction. Check its version and try again.");
    }
    let pixels;
    try { pixels = atob(payload.annotated_png); } catch { pixels = ""; }
    if (pixels.length < 24 || ![137, 80, 78, 71, 13, 10, 26, 10].every((value, index) => pixels.charCodeAt(index) === value)) {
      throw new Error("The local server returned an invalid result image. Check its version and try again.");
    }
    return p;
  }
  const api = {localEndpoint, validatePrediction};
  root.DuckDetectorCore = api;
  if (typeof module === "object" && module.exports) module.exports = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
