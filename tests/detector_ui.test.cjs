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

// Execute the production page handlers with controllable HTTP responses and image events.
async function detector(options = {}) {
  const elements = new Map(), requests = [], objectUrls = new Map(), revoked = [], downloads = [];
  const local = new Map(), session = new Map(); let nextUrl = 0, status = options.status || loaded();
  let payload = options.payload || result();
  for (const match of html.matchAll(/<([a-z][\w-]*)\b[^>]*\bid="([^"]+)"[^>]*>/g)) {
    const element = new Element(match[1]);
    element.hidden = /\bhidden\b/.test(match[0]); element.disabled = /\bdisabled\b/.test(match[0]);
    const value = /\bvalue="([^"]*)"/.exec(match[0]); if (value) element.value = value[1];
    elements.set(match[2], element);
  }
  const get = id => { assert.ok(elements.has(id), `Missing page element: ${id}`); return elements.get(id); };
  const presets = () => get("detector-presets").children.filter(element => element.dataset.preset);
  const document = {
    documentElement: {dataset: {siteMode: "static", theme: "dark"}}, hidden: false,
    getElementById: get, addEventListener() {}, body: new Element("body"),
    querySelector: selector => {
      assert.equal(selector, 'meta[name="theme-color"]'); return {content: ""};
    },
    querySelectorAll: selector => { assert.equal(selector, "[data-preset]"); return presets(); },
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
  class Image {
    constructor() { this.naturalWidth = 100; this.naturalHeight = 80; }
    set src(url) {
      queueMicrotask(() => {
        if (options.failResultDecode && objectUrls.get(url)?.type === "image/png") this.onerror?.();
        else this.onload?.();
      });
    }
  }
  const collection = {gallery: [
    {id: "clear", condition: "Unobscured", description: "A clear duck.", image: "assets/gallery/clear.jpg", split: "train", reviewStatus: "approved"},
    {id: "validation", condition: "Unobscured", description: "A validation duck.", image: "assets/gallery/validation.jpg", split: "val", reviewStatus: "approved"},
  ]};
  const storage = map => ({getItem: key => map.get(key) || null, setItem: (key, value) => map.set(key, value)});
  const sandbox = {
    DuckDetectorCore: core, document, window: {addEventListener() {}},
    location: {hostname: "holsoma.github.io", origin: "https://holsoma.github.io", href: "https://holsoma.github.io/hide-the-duck/detector.html"},
    localStorage: storage(local), sessionStorage: storage(session),
    URL: BrowserURL, Blob, File, Image, Uint8Array, AbortController, atob,
    performance: {now: () => 10}, setTimeout: () => 1, clearTimeout() {}, setInterval() {},
    fetch: async (url, settings = {}) => {
      requests.push({url, settings});
      if (url.endsWith("/api/detector")) {
        if (options.statusRequest) return options.statusRequest(url, requests);
        return response(status);
      }
      if (url.endsWith("/api/predict")) return response(payload);
      if (url === "assets/collection.json") return response(collection);
      if (url === "assets/gallery/clear.jpg") return {ok: true, blob: async () => photo("clear.jpg")};
      assert.fail(`Unexpected HTTP request: ${url}`);
    },
  };
  vm.runInNewContext(script, sandbox, {filename: "detector.js"});
  await settle();
  return {
    get, requests, presets, revoked, downloads, session,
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

test("an approved training preset can run and choosing another image clears its results", async () => {
  const app = await detector();
  assert.equal(app.presets().length, 1);
  await app.presets()[0].emit("click");
  assert.equal(app.get("detector-image-name").textContent, "clear.jpg");
  assert.equal(app.presets()[0].attributes["aria-pressed"], "true");
  assert.ok(app.requests.some(request => request.url === "assets/gallery/clear.jpg"));
  assert.equal(app.get("detector-run").disabled, false);
  await app.click("detector-run");
  const previousResult = app.get("detector-result").src;
  await app.upload(photo("next.jpg"));
  assert.equal(app.get("detector-image-name").textContent, "next.jpg");
  assert.equal(app.get("detector-result").hidden, true);
  assert.equal(app.get("detector-details").hidden, true);
  assert.equal(app.get("detector-result-count").textContent, "Awaiting prediction");
  assert.equal(app.presets()[0].attributes["aria-pressed"], "false");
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
