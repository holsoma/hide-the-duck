"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {localEndpoint, validatePrediction} = require("../app/site/detector-core.js");
const png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aP1sAAAAASUVORK5CYII=";
function result() {
  return {annotated_png: png, prediction: {checkpoint: "best.pt", version: `sha256:${"a".repeat(64)}`, device: "cpu",
    image_width: 100, image_height: 80, boxes: [{x_min: 10, y_min: 20, x_max: 50, y_max: 70, confidence: 0.9}],
    settings: {confidence: 0.25, iou: 0.7, image_size: 640},
    timing: {preprocessing_ms: 1, inference_ms: 10, postprocessing_ms: 2}}};
}
test("only loopback HTTP endpoints are accepted and normalised", () => {
  assert.equal(localEndpoint("http://localhost:9000"), "http://localhost:9000");
  assert.equal(localEndpoint("http://127.0.0.1:8000/"), "http://127.0.0.1:8000");
  assert.equal(localEndpoint("http://[::1]:8000"), "http://[::1]:8000");
  for (const address of ["https://example.com", "http://192.168.1.2:8000", "http://127.0.0.1.evil.test", "http://user:pass@localhost:8000", "http://localhost:8000/api", "http://localhost:8000?token=secret", "http://localhost:8000#x", "bad"]) {
    assert.throws(() => localEndpoint(address), /local|localhost/);
  }
});
test("valid single-duck and empty predictions are accepted", () => {
  const payload = result(); assert.equal(validatePrediction(payload), payload.prediction);
  payload.prediction.boxes = []; assert.equal(validatePrediction(payload).boxes.length, 0);
});
test("invalid checkpoint identity and settings cannot be reported as success", () => {
  for (const mutation of [p => {p.checkpoint = "";}, p => {p.version = "";}, p => {p.settings = {};}, p => {p.settings.confidence = 2;}, p => {p.settings.iou = -1;}, p => {p.settings.image_size = 0;}, p => {p.timing.inference_ms = NaN;}]) {
    const payload = result(); mutation(payload.prediction); assert.throws(() => validatePrediction(payload), /invalid prediction/);
  }
});
test("invalid result bytes and out-of-image boxes are rejected", () => {
  for (const data of ["AAAA", "not a png", "", null]) {
    const payload = result(); payload.annotated_png = data; assert.throws(() => validatePrediction(payload), /invalid result image/);
  }
  for (const mutation of [b => {b.x_max = 200;}, b => {b.x_min = -2;}, b => {b.y_max = b.y_min;}, b => {b.confidence = 1.1;}]) {
    const payload = result(); mutation(payload.prediction.boxes[0]); assert.throws(() => validatePrediction(payload), /invalid prediction/);
  }
});
