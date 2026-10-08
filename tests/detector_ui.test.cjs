"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const core = require("../app/site/detector-core.js");
const site = path.resolve(__dirname, "../app/site");
const html = fs.readFileSync(path.join(site, "detector.html"), "utf8");
const script = fs.readFileSync(path.join(site, "detector.js"), "utf8");
const settle = () => new Promise(resolve => setImmediate(resolve));
const version = `sha256:${"a".repeat(64)}`;
const png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a5wAAAABJRU5ErkJggg==";

class Element {
  constructor(tag = "div") {
    this.tagName = tag.toUpperCase(); this.children = []; this.listeners = new Map();
    this.attributes = {}; this.dataset = {}; this.textContent = "";
    this.disabled = false; this.hidden = false; this.value = "";
  }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  removeAttribute(name) { delete this.attributes[name]; delete this[name]; }
  addEventListener(name, callback) {
    if (!this.listeners.has(name)) this.listeners.set(name, []);
    this.listeners.get(name).push(callback);
  }
  async emit(name) {
    for (const callback of this.listeners.get(name) || []) await callback({target: this, preventDefault() {}});
    await settle();
  }
  remove() {}
}
class File extends Blob {
  constructor(parts, name, options) { super(parts, options); this.name = name; }
}
const photo = name => new File(["photograph bytes"], name, {type: "image/jpeg"});
const loaded = () => ({
  server_available: true, checkpoint_loaded: true, configured: true,
  state: "checkpoint_loaded", live_inference: true, backend: "local", model: "best.pt", version,
  device: "cpu", confidence: 0.25, iou: 0.7, image_size: 640,
});
const unloaded = () => ({
  server_available: true, checkpoint_loaded: false, configured: false,
  state: "not_connected", live_inference: false, backend: "local",
});
const result = () => ({
  prediction: {
    checkpoint: "best.pt", version, image_width: 100, image_height: 80, device: "cpu",
    boxes: [{x_min: 10, y_min: 10, x_max: 40, y_max: 50, confidence: 0.9, label: "duck"}],
    timing: {preprocessing_ms: 1, inference_ms: 5, postprocessing_ms: 2},
    server_timing: {prediction_ms: 8, rendering_ms: 3, total_ms: 12},
    settings: {confidence: 0.25, iou: 0.7, image_size: 640},
  },
  annotated_png: png,
});
const response = value => ({ok: true, status: 200, json: async () => structuredClone(value)});
const deferred = () => {
  let resolve, reject;
  const promise = new Promise((done, fail) => { resolve = done; reject = fail; });
  return {promise, resolve, reject};
};
const preset = (id, overrides = {}) => ({id, condition: "Unobscured", description: `Training photograph ${id}.`,
  image: `assets/gallery/${id}.jpg`, split: "train", reviewStatus: "approved", ...overrides});
const defaultPresets = () => [preset("real-01"), preset("real-02"), preset("real-03"), preset("validation", {split: "val"})];
const shownPresetId = app => {
  const label = app.get("detector-preset-id");
  return label.hidden || label.textContent.trim() === "No preset selected" ? "" : label.textContent.trim();
};

// Execute the production page handlers with controllable HTTP responses and image events.
async function detector(options = {}) {
  const elements = new Map(), requests = [], objectUrls = new Map(), revoked = [], downloads = [];
  const local = new Map(), session = new Map(); let nextUrl = 0, status = options.status || loaded();
  let payload = options.payload || result();
  for (const match of html.matchAll(/<([a-z][\w-]*)\b[^>]*\bid="([^"]+)"[^>]*>/g)) {
    const element = new Element(match[1]);
    element.hidden = /\bhidden\b/.test(match[0]); element.disabled = /\bdisabled\b/.test(match[0]);
    const value = /\bvalue="([^"]*)"/.exec(match[0]); if (value) element.value = value[1];
    element.textContent = /^[^<]*/.exec(html.slice(match.index + match[0].length))[0]
      .replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").trim();
    elements.set(match[2], element);
  }
  const get = id => { assert.ok(elements.has(id), `Missing page element: ${id}`); return elements.get(id); };
  const document = {
    documentElement: {dataset: {siteMode: "static", theme: "dark"}}, hidden: false,
    getElementById: get, addEventListener() {}, body: new Element("body"),
    querySelector: selector => {
      assert.equal(selector, 'meta[name="theme-color"]'); return {content: ""};
    },
    querySelectorAll: selector => { assert.equal(selector, "[data-preset]"); return []; },
    createElement(tag) {
      const element = new Element(tag);
      if (tag === "a") element.click = () => downloads.push({name: element.download, blob: objectUrls.get(element.href)});
      return element;
    },
  };
  class BrowserURL extends URL {
    static createObjectURL(blob) { const url = `blob:test-${++nextUrl}`; objectUrls.set(url, blob); return url; }
    static revokeObjectURL(url) { revoked.push(url); }
  }
  const pendingImages = [];
  class Image {
    constructor() { this.naturalWidth = 100; this.naturalHeight = 80; }
    set src(url) {
      const blob = objectUrls.get(url), finish = () => {
        if (options.failResultDecode && blob?.type === "image/png") this.onerror?.();
        else if (options.failInputDecode?.(blob)) this.onerror?.(new Error("Image decoding failed"));
        else this.onload?.();
      };
      if (options.deferImageDecode?.(blob)) pendingImages.push({url, file: blob, finish});
      else queueMicrotask(finish);
    }
  }
  const collection = {gallery: options.presets ?? defaultPresets()};
  const randomValues = options.randomValues || [0]; let randomIndex = 0;
  const controlledMath = Object.create(Math);
  controlledMath.random = () => randomValues[randomIndex++ % randomValues.length];
  const storage = map => ({getItem: key => map.get(key) || null, setItem: (key, value) => map.set(key, value)});
  const sandbox = {
    DuckDetectorCore: core, document, window: {addEventListener() {}},
    location: {hostname: "holsoma.github.io", origin: "https://holsoma.github.io", href: options.href || "https://holsoma.github.io/hide-the-duck/detector.html"},
    localStorage: storage(local), sessionStorage: storage(session),
    URL: BrowserURL, Blob, File, Image, Uint8Array, AbortController, atob, Math: controlledMath,
    performance: {now: () => 10}, setTimeout: () => 1, clearTimeout() {}, setInterval() {},
    fetch: async (url, settings = {}) => {
      requests.push({url, settings});
      if (url.endsWith("/api/detector")) {
        if (options.statusRequest) return options.statusRequest(url, requests);
        return response(status);
      }
      if (url.endsWith("/api/predict")) return options.predictionRequest ? options.predictionRequest(url, settings) : response(payload);
      if (url === "assets/collection.json") return options.collectionRequest ? options.collectionRequest() : response(collection);
      if (/^assets\/gallery\/[a-z0-9_-]+\.jpg$/.test(url)) {
        if (options.presetRequest) return options.presetRequest(url);
        return {ok: true, blob: async () => photo(url.split("/").at(-1))};
      }
      if (url === "evidence/raw-image.jpg") return {ok: true, blob: async () => photo("duck-smoke.jpg")};
      assert.fail(`Unexpected HTTP request: ${url}`);
    },
  };
  vm.runInNewContext(script, sandbox, {filename: "detector.js"});
  await settle();
  return {
    get, requests, revoked, downloads, session, objectUrls, pendingImages,
    setStatus: value => { status = value; }, setPayload: value => { payload = value; },
    click: id => get(id).emit("click"), check: () => get("detector-connect").emit("submit"),
    async endpoint(value) { get("detector-endpoint").value = value; await get("detector-endpoint").emit("input"); },
    async upload(file) { get("detector-upload").files = [file]; await get("detector-upload").emit("change"); },
  };
}

test("a reachable server requires a loaded checkpoint before an upload can run", async () => {
  const app = await detector({status: unloaded()});
  await app.upload(photo("duck.jpg"));
  assert.equal(app.get("detector-status").dataset.state, "unloaded");
  assert.match(app.get("detector-status-label").textContent, /NO CHECKPOINT/);
  assert.equal(app.get("detector-run").disabled, true);
  app.setStatus(loaded()); await app.check();
  assert.equal(app.get("detector-status").dataset.state, "connected");
  assert.equal(app.get("detector-run").disabled, false);
  await app.click("detector-run");
  const request = app.requests.find(request => request.url.endsWith("/api/predict"));
  assert.equal(request.url, "http://127.0.0.1:8000/api/predict");
  assert.equal(request.settings.method, "POST");
  assert.equal(request.settings.headers["Content-Type"], "image/jpeg");
  assert.equal(request.settings.credentials, "omit");
  assert.equal(request.settings.body.name, "duck.jpg");
  assert.equal(app.get("detector-details").hidden, false);
  assert.equal(app.get("detector-result-count").textContent, "1 duck detected");
  await app.click("detector-json");
  const record = JSON.parse(await app.downloads.at(-1).blob.text());
  assert.equal(record.version, version);
  assert.equal(record.checkpoint, "best.pt");
  assert.equal(record.timing.inference_ms, 5);
});

test("changing the local address disables prediction and updates its request and fallback page", async () => {
  const app = await detector(); await app.upload(photo("duck.jpg"));
  await app.endpoint("http://localhost:9000/");
  assert.equal(app.get("detector-run").disabled, true);
  await app.check();
  assert.equal(app.get("detector-local-page").href, "http://localhost:9000/detector.html");
  assert.equal(app.session.get("hide-duck-local-endpoint"), "http://localhost:9000");
  await app.click("detector-run");
  assert.equal(app.requests.at(-1).url, "http://localhost:9000/api/predict");
  const count = app.requests.length;
  await app.endpoint("https://example.com"); await app.check();
  assert.equal(app.requests.length, count);
  assert.match(app.get("detector-status-label").textContent, /INVALID LOCAL ADDRESS/);
  assert.equal(app.get("detector-run").disabled, true);
});

test("a random approved preset can run and an upload clears its ID and results", async () => {
  const app = await detector();
  await app.click("detector-random");
  assert.equal(app.get("detector-image-name").textContent, "real-01.jpg");
  assert.equal(shownPresetId(app), "Preset real-01");
  assert.ok(app.requests.some(request => request.url === "assets/gallery/real-01.jpg"));
  assert.equal(app.get("detector-run").disabled, false);
  await app.click("detector-run");
  const previousResult = app.get("detector-result").src;
  await app.upload(photo("next.jpg"));
  assert.equal(app.get("detector-image-name").textContent, "next.jpg");
  assert.equal(app.get("detector-result").hidden, true);
  assert.equal(app.get("detector-details").hidden, true);
  assert.equal(app.get("detector-result-count").textContent, "Awaiting prediction");
  assert.equal(shownPresetId(app), "");
  assert.ok(app.revoked.includes(previousResult));
});

test("a result image decoding failure shows an error and restores usable controls", async () => {
  const invalid = result(); invalid.annotated_png = "AAAA";
  const app = await detector({failResultDecode: true, payload: invalid}); await app.upload(photo("duck.jpg"));
  await app.click("detector-run");
  assert.match(app.get("detector-message").textContent, /invalid result image/i);
  assert.equal(app.get("detector-result").hidden, true);
  assert.equal(app.get("detector-run").disabled, false);
  app.setPayload(result());
  await app.click("detector-run");
  assert.match(app.get("detector-message").textContent, /result image could not be decoded/i);
  assert.equal(app.get("detector-result").hidden, true);
  assert.equal(app.get("detector-details").hidden, true);
  assert.equal(app.get("detector-run").disabled, false);
  assert.equal(app.get("detector-upload").disabled, false);
  await app.click("detector-json");
  assert.equal(app.downloads.length, 0);
});

test("an old connection response cannot replace a newer local address check", async () => {
  let finishOld;
  const app = await detector({statusRequest: url => url.includes("127.0.0.1")
    ? new Promise(resolve => { finishOld = resolve; }) : response(loaded())});
  await app.upload(photo("duck.jpg"));
  await app.endpoint("http://localhost:9000"); await app.check();
  assert.equal(app.get("detector-status").dataset.state, "connected");
  finishOld(response(unloaded())); await settle();
  assert.equal(app.get("detector-status").dataset.state, "connected");
  assert.equal(app.get("detector-local-page").href, "http://localhost:9000/detector.html");
  assert.equal(app.get("detector-run").disabled, false);
});

test("random selection stays disabled until the approved preset list has loaded", async () => {
  const list = deferred(), app = await detector({collectionRequest: () => list.promise});
  assert.equal(app.get("detector-random").disabled, true);
  assert.equal(shownPresetId(app), "");
  assert.equal(app.requests.filter(request => request.url.startsWith("assets/gallery/")).length, 0);
  list.resolve(response({gallery: defaultPresets()})); await settle();
  assert.equal(app.get("detector-random").disabled, false);
  assert.equal(shownPresetId(app), "", "Loading the list must not claim that a photograph is selected");
  assert.match(app.get("detector-preset-help").textContent, /preset|training|photograph/i);
});

test("cached random selection filters unapproved images and never repeats the current preset", async () => {
  const invalid = [
    {split: "val"}, {split: "test"}, {reviewStatus: "pending"}, {reviewStatus: "rejected"},
    {image: "https://example.com/photo.jpg"}, {image: "/assets/gallery/photo.jpg"},
    {image: "assets/gallery/../private.jpg"}, {image: "assets/gallery/%2e%2e/private.jpg"},
    {image: "assets\\gallery\\photo.jpg"}, {image: "assets/gallery/photo.jpg?token=secret"},
    {image: "assets/gallery/photo.svg"}, {image: "assets/gallery/photo.jpg/extra"}, {image: ""},
    {id: "real-01", image: "assets/gallery/duplicate.jpg"}, {id: ""}, {id: "../bad-id"},
  ].map((overrides, index) => preset(`invalid-${index}`, overrides));
  const app = await detector({presets: [preset("real-01"), ...invalid, preset("real-02")], randomValues: [0]});
  let previous = "";
  for (let index = 0; index < 6; index++) {
    await app.click("detector-random");
    const selected = shownPresetId(app);
    assert.ok(["Preset real-01", "Preset real-02"].includes(selected));
    assert.notEqual(selected, previous); previous = selected;
  }
  assert.equal(app.requests.filter(request => request.url === "assets/collection.json").length, 1);
  const images = app.requests.filter(request => request.url.startsWith("assets/gallery/"));
  assert.equal(images.length, 6);
  assert.ok(images.every(request => ["assets/gallery/real-01.jpg", "assets/gallery/real-02.jpg"].includes(request.url)));
});

test("an exact preset deep link selects its ID and original asset filename", async () => {
  const app = await detector({
    href: "https://holsoma.github.io/hide-the-duck/detector.html?preset=real-02",
    presets: [preset("real-01", {image: "assets/gallery/clear-view.jpg"}),
      preset("real-02", {image: "assets/gallery/partial-occlusion.jpg"})],
  });
  assert.equal(shownPresetId(app), "Preset real-02");
  assert.equal(app.get("detector-image-name").textContent, "partial-occlusion.jpg");
  assert.equal(app.get("detector-run").disabled, false);
  assert.deepEqual(app.requests.filter(request => request.url.startsWith("assets/gallery/")).map(request => request.url),
    ["assets/gallery/partial-occlusion.jpg"]);
  await app.click("detector-random");
  assert.equal(shownPresetId(app), "Preset real-01");
  assert.equal(app.get("detector-image-name").textContent, "clear-view.jpg");
});

test("unapproved or unknown deep links cannot select photographs outside the approved cache", async () => {
  for (const id of ["validation", "unknown", "https://example.com/photo.jpg"]) {
    const app = await detector({href: `https://holsoma.github.io/hide-the-duck/detector.html?preset=${encodeURIComponent(id)}`});
    assert.equal(shownPresetId(app), "");
    assert.equal(app.get("detector-run").disabled, true);
    assert.equal(app.requests.filter(request => request.url.startsWith("assets/gallery/")).length, 0);
    assert.equal(app.get("detector-random").disabled, false);
  }
});

test("unavailable and empty preset lists disable random selection and provide upload help", async () => {
  for (const options of [
    {presets: []},
    {presets: [preset("unreviewed", {reviewStatus: "pending"})]},
    {collectionRequest: () => ({ok: false, status: 503})},
  ]) {
    const app = await detector(options);
    assert.equal(app.get("detector-random").disabled, true);
    assert.match(app.get("detector-preset-help").textContent, /unavailable|upload|no photographs|no presets/i);
    assert.equal(shownPresetId(app), "");
    await app.upload(photo("own-photo.jpg"));
    assert.equal(app.get("detector-run").disabled, false);
    assert.equal(app.get("detector-image-name").textContent, "own-photo.jpg");
    await app.click("detector-run");
    assert.equal(app.get("detector-details").hidden, false);
    assert.equal(app.get("detector-random").disabled, true, "Completing an upload prediction must not enable an empty preset list");
  }
});

test("a failed preset fetch or decode keeps the last valid photograph, ID and prediction", async () => {
  for (const failure of ["fetch", "decode"]) {
    const app = await detector({
      presetRequest: url => failure === "fetch" && url.endsWith("real-02.jpg")
        ? {ok: false, status: 404} : {ok: true, blob: async () => photo(url.split("/").at(-1))},
      failInputDecode: file => failure === "decode" && file?.name === "real-02.jpg",
    });
    await app.click("detector-random"); await app.click("detector-run");
    const original = app.get("detector-original").src, resultImage = app.get("detector-result").src;
    await app.click("detector-random");
    assert.equal(shownPresetId(app), "Preset real-01");
    assert.equal(app.get("detector-image-name").textContent, "real-01.jpg");
    assert.equal(app.get("detector-original").src, original);
    assert.equal(app.get("detector-result").src, resultImage);
    assert.equal(app.get("detector-details").hidden, false);
    assert.equal(app.get("detector-run").disabled, false);
    assert.equal(app.get("detector-random").disabled, false);
    assert.match(app.get("detector-message").textContent, /unavailable|decode|image|failed/i);
  }
});

test("a successful random switch clears the previous prediction and revokes its result URL", async () => {
  const app = await detector();
  await app.click("detector-random"); await app.click("detector-run");
  const previousResult = app.get("detector-result").src;
  await app.click("detector-random");
  assert.equal(shownPresetId(app), "Preset real-02");
  assert.equal(app.get("detector-result").hidden, true);
  assert.equal(app.get("detector-details").hidden, true);
  assert.equal(app.get("detector-result-count").textContent, "Awaiting prediction");
  assert.ok(app.revoked.includes(previousResult));
  await app.click("detector-json");
  assert.equal(app.downloads.length, 0);
});

test("an invalid upload preserves the selected preset and its valid prediction", async () => {
  const app = await detector();
  await app.click("detector-random"); await app.click("detector-run");
  const original = app.get("detector-original").src;
  await app.upload(new File(["not a photograph"], "notes.txt", {type: "text/plain"}));
  assert.equal(shownPresetId(app), "Preset real-01");
  assert.equal(app.get("detector-image-name").textContent, "real-01.jpg");
  assert.equal(app.get("detector-original").src, original);
  assert.equal(app.get("detector-details").hidden, false);
  assert.equal(app.get("detector-run").disabled, false);
});

test("late preset fetching cannot replace a newer upload or apply its preset ID", async () => {
  const old = deferred(), app = await detector({presetRequest: () => old.promise});
  const choosing = app.click("detector-random"); await settle();
  assert.equal(shownPresetId(app), "", "A pending fetch must not display an unloaded preset ID");
  await app.upload(photo("newer-upload.jpg"));
  const original = app.get("detector-original").src;
  old.resolve({ok: true, blob: async () => photo("real-01.jpg")}); await choosing; await settle();
  assert.equal(app.get("detector-image-name").textContent, "newer-upload.jpg");
  assert.equal(app.get("detector-original").src, original);
  assert.equal(shownPresetId(app), "");
  await app.click("detector-run");
  assert.equal(app.requests.find(request => request.url.endsWith("/api/predict")).settings.body.name, "newer-upload.jpg");
});

test("late preset decoding cannot replace a newer upload or alter its empty preset label", async () => {
  const app = await detector({deferImageDecode: file => file?.name === "real-02.jpg"});
  await app.click("detector-random");
  const choosing = app.click("detector-random"); await settle();
  assert.equal(app.pendingImages.length, 1);
  assert.equal(shownPresetId(app), "Preset real-01", "Keep the valid ID while another image is decoding");
  await app.upload(photo("newer-upload.jpg"));
  const original = app.get("detector-original").src;
  const pending = app.pendingImages.shift(); pending.finish(); await choosing; await settle();
  assert.equal(app.get("detector-original").src, original);
  assert.equal(app.get("detector-image-name").textContent, "newer-upload.jpg");
  assert.equal(shownPresetId(app), "");
  assert.ok(app.revoked.includes(pending.url));
  assert.equal(app.get("detector-run").disabled, false);
});

test("a rapid newer random selection keeps its ID when an older preset fetch completes", async () => {
  const old = deferred(), app = await detector({
    randomValues: [0, 0, 0.99],
    presetRequest: url => url.endsWith("real-02.jpg") ? old.promise
      : {ok: true, blob: async () => photo(url.split("/").at(-1))},
  });
  await app.click("detector-random");
  const choosing = app.click("detector-random"); await settle();
  await app.click("detector-random");
  assert.equal(shownPresetId(app), "Preset real-03");
  const original = app.get("detector-original").src;
  old.resolve({ok: true, blob: async () => photo("real-02.jpg")}); await choosing; await settle();
  assert.equal(app.get("detector-image-name").textContent, "real-03.jpg");
  assert.equal(app.get("detector-original").src, original);
  assert.equal(shownPresetId(app), "Preset real-03");
  assert.equal(app.get("detector-run").disabled, false);
});

test("a late preset-list response does not override an upload with its initial deep link", async () => {
  const list = deferred(), app = await detector({
    href: "https://holsoma.github.io/hide-the-duck/detector.html?preset=real-01",
    collectionRequest: () => list.promise,
  });
  await app.upload(photo("chosen-before-list.jpg"));
  list.resolve(response({gallery: defaultPresets()})); await settle();
  assert.equal(app.get("detector-image-name").textContent, "chosen-before-list.jpg");
  assert.equal(shownPresetId(app), "");
  assert.equal(app.requests.filter(request => request.url.startsWith("assets/gallery/")).length, 0);
  assert.equal(app.get("detector-random").disabled, false);
});

test("inference disables random selection and restores it after a successful result", async () => {
  const pending = deferred(), app = await detector({predictionRequest: () => pending.promise});
  await app.click("detector-random");
  const running = app.click("detector-run"); await settle();
  assert.equal(app.get("detector-random").disabled, true);
  assert.equal(app.get("detector-upload").disabled, true);
  const requestsBefore = app.requests.length;
  await app.click("detector-random");
  assert.equal(app.requests.length, requestsBefore);
  assert.equal(shownPresetId(app), "Preset real-01");
  pending.resolve(response(result())); await running;
  assert.equal(app.get("detector-random").disabled, false);
  assert.equal(app.get("detector-upload").disabled, false);
  assert.equal(app.get("detector-details").hidden, false);
});
