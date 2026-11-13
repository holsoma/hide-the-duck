"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { webcrypto } = require("node:crypto");
const core = require("../app/site/annotation-core.js");
const detectorCore = require("../app/site/detector-core.js");
const site = path.resolve(__dirname, "../app/site");
const html = fs.readFileSync(path.join(site, "annotator.html"), "utf8");
const script = fs.readFileSync(path.join(site, "annotation.js"), "utf8");
const settle = () => new Promise(resolve => setImmediate(resolve));

// A minimal browser surface runs the production event handlers and storage code.
class Element {
  constructor(tag = "div") {
    this.tagName = tag.toUpperCase(); this.children = []; this.listeners = new Map();
    this.attributes = {}; this.style = {}; this.dataset = {}; this._value = "";
    this.textContent = ""; this.disabled = false; this.clientWidth = 800; this.clientHeight = 440;
    this.classList = {remove() {}, toggle() {}};
  }
  get options() { return this.children.filter(child => child.tagName === "OPTION"); }
  get value() { return this._value; }
  set value(value) {
    const string = String(value);
    this._value = this.tagName === "SELECT" && !this.options.some(option => option.value === string) ? "" : string;
  }
  append(...children) {
    const wasEmpty = !this.children.length;
    this.children.push(...children);
    if (this.tagName === "SELECT" && wasEmpty && this.options.length) this._value = this.options[0].value;
  }
  replaceChildren(...children) { this.children = []; this._value = this.tagName === "SELECT" ? "" : this._value; this.append(...children); }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  removeAttribute(name) { delete this.attributes[name]; }
  addEventListener(name, callback) {
    if (!this.listeners.has(name)) this.listeners.set(name, []);
    this.listeners.get(name).push(callback);
  }
  async emit(name) {
    for (const callback of this.listeners.get(name) || []) await callback({target: this, preventDefault() {}, stopPropagation() {}});
    await settle();
  }
  hasPointerCapture() { return false; }
  remove() {}
}
class Option extends Element {
  constructor(text, value = text) { super("option"); this.textContent = text; this.value = value; }
}
function image(id, changes = {}) {
  return {id: id.repeat(64), originalName: `photo-${id}.jpg`, mime: "image/jpeg", width: 1000, height: 500,
    boxes: [[250, 150, 750, 350]], annotationStatus: "labelled", captureGroup: "scene-1", split: "train",
    condition: "unobscured", tags: [], annotator: "Amos", notes: "Keep this note", blob: new Blob([id]), ...changes};
}
function copy(record) { return {...record, boxes: record.boxes.map(box => box.slice()), tags: record.tags.slice()}; }
function photo(name, bytes) { return Object.assign(new Blob([bytes], {type: "image/jpeg"}), {name}); }

async function workspace(stored = [], localValues = {}, options = {}) {
  const elements = new Map();
  for (const match of html.matchAll(/<([a-z][\w-]*)\b[^>]*\bid="([^"]+)"[^>]*>/g)) elements.set(match[2], new Element(match[1]));
  elements.get("batch-model-confidence").value = "0.10";
  elements.get("batch-model-endpoint").value = "http://127.0.0.1:8000";
  for (const match of html.matchAll(/<select\b[^>]*\bid="([^"]+)"[^>]*>([\s\S]*?)<\/select>/g)) {
    const element = elements.get(match[1]);
    for (const option of match[2].matchAll(/<option([^>]*)>([^<]*)<\/option>/g)) {
      const value = /\bvalue="([^"]*)"/.exec(option[1]); element.append(new Option(option[2], value ? value[1] : option[2]));
    }
  }
  const tags = ["clutter", "small-target", "unusual-viewpoint", "distractors"].map(value => Object.assign(new Element("input"), {value}));
  const state = new Map(stored.map(record => [record.id, copy(record)])), local = new Map(Object.entries(localValues));
  const request = result => {
    const value = {result}; queueMicrotask(() => value.onsuccess?.()); return value;
  };
  const database = {
    transaction() {
      const transaction = {objectStore: () => ({
        getAll: () => request([...state.values()].map(copy)),
        put: record => state.set(record.id, copy(record)), clear: () => state.clear(),
      })};
      queueMicrotask(() => transaction.oncomplete?.()); return transaction;
    },
  };
  const downloads = [], urls = new Map(); let urlCount = 0;
  const document = {
    getElementById(id) { assert.ok(elements.has(id), `Missing HTML element: ${id}`); return elements.get(id); },
    createElement(tag) {
      const element = new Element(tag);
      if (tag === "a") element.click = () => downloads.push({name: element.download, blob: urls.get(element.href)});
      return element;
    },
    querySelectorAll(selector) { return selector.endsWith(":checked") ? tags.filter(tag => tag.checked) : tags; },
    body: new Element("body"),
  };
  const pendingDecodes = [];
  class Image {
    constructor() { this.naturalWidth = 1000; this.naturalHeight = 500; }
    set src(value) {
      if (options.deferDecode) pendingDecodes.push(() => this.onload?.());
      else queueMicrotask(() => this.onload?.());
    }
  }
  const sandbox = {
    window: {DuckAnnotation: core, DuckDetectorCore: detectorCore, addEventListener() {}, confirm: () => true}, document,
    localStorage: {getItem: key => local.get(key) || null, setItem: (key, value) => local.set(key, value), removeItem: key => local.delete(key)},
    indexedDB: {open: () => request(database)}, Blob, Image, Option, TextEncoder, Uint8Array, crypto: webcrypto,
    ResizeObserver: class {observe() {}},
    URL: {createObjectURL: blob => {const url = `blob:${++urlCount}`; urls.set(url, blob); return url;}, revokeObjectURL() {}},
    setTimeout() {}, clearTimeout() {}, AbortController,
    fetch: options.fetch || (async () => { throw new TypeError("Not connected"); }),
  };
  vm.runInNewContext(script, sandbox, {filename: "annotation.js"});
  await settle();
  const get = id => document.getElementById(id);
  return {
    get, state, local, pendingDecodes,
    async change(id, value) { get(id).value = value; await get(id).emit("change"); },
    async click(id) { await get(id).emit("click"); },
    async import(...files) { get("batch-upload").files = files; await get("batch-upload").emit("change"); },
    async restore(project) {
      get("batch-restore").files = [new Blob([JSON.stringify(project)], {type: "application/json"})];
      await get("batch-restore").emit("change");
    },
    async backup() {
      await get("batch-backup").emit("click");
      return JSON.parse(await downloads.at(-1).blob.text());
    },
  };
}

test("category and shot controls persist, filters select only visible photos, and counts ignore drafts", async () => {
  const app = await workspace([image("1", {split: "diagnostic"}), image("2", {split: "diagnostic"})]);
  await app.change("batch-plan", "first-cycle-real");
  await app.change("batch-category", "low-light");
  await app.change("batch-shot", "3");
  assert.match(app.get("batch-coverage-total").textContent, /1 \/ 80 finished/); // Other finished, uncategorised photo.
  await app.click("batch-finish");
  const saved = (await app.backup()).records;
  assert.equal(saved[0].primaryCategory, "low-light");
  assert.equal(saved[0].shotNumber, 3);
  assert.deepEqual(saved.map(record => record.collectionPlan), ["first-cycle-real", "first-cycle-real"]);
  await app.change("batch-filter-category", "low-light");
  assert.equal(app.get("batch-queue-list").children.length, 1);
  await app.click("batch-select-all");
  assert.match(app.get("batch-selection-count").textContent, /^1 photographs/);
  assert.equal((await app.backup()).records.length, 2);
  await app.change("batch-filter-category", "ordinary");
  assert.equal(app.get("batch-queue-list").children.length, 0);
  assert.match(app.get("batch-filter-count").textContent, /current photo is outside/);
  const reload = await workspace([...app.state.values()]);
  assert.equal(reload.get("batch-category").value, "low-light");
  assert.equal(reload.get("batch-shot").value, "3");
  const legacy = core.project(saved);
  legacy.records.forEach(record => { delete record.primaryCategory; delete record.shotNumber; delete record.collectionPlan; });
  await reload.restore(legacy);
  assert.equal(reload.get("batch-category").value, "unassigned");
  assert.equal(reload.get("batch-shot").value, "");
  assert.equal(reload.get("batch-plan").value, "none");
});

test("completion rejects contradictory categories and no-duck confirmation sets Negative", async () => {
  const app = await workspace([image("1")]);
  await app.change("batch-category", "head-occluded");
  await app.click("batch-finish");
  assert.match(app.get("batch-message").textContent, /partial or heavy/);
  assert.equal((await app.backup()).records[0].annotationStatus, "unlabelled");
  await app.change("batch-condition", "partial-occlusion");
  await app.click("batch-finish");
  assert.equal((await app.backup()).records[0].annotationStatus, "labelled");
  await app.click("batch-delete-box");
  await app.click("batch-negative");
  assert.equal((await app.backup()).records[0].primaryCategory, "negative");
  assert.equal(app.get("batch-category").value, "negative");
});

test("new imports inherit a tracked group's plan", async () => {
  const app = await workspace([image("1", {collectionPlan: "first-cycle-real"})]);
  await app.change("batch-import-group", "scene-1");
  await app.import(photo("extra.jpg", "another photo"));
  assert.deepEqual((await app.backup()).records.map(record => record.collectionPlan), ["first-cycle-real", "first-cycle-real"]);
});

test("browser reload preserves boxes, metadata, saved splits and migrated automatic IDs", async () => {
  const records = [image("1", {captureGroup: ""}), image("2", {captureGroup: "", split: "val"})];
  const first = await workspace(records);
  const saved = (await first.backup()).records;
  assert.deepEqual(saved.map(record => record.split), ["train", "val"]);
  assert.notEqual(saved[0].captureGroup, saved[1].captureGroup);
  assert.match(saved[0].captureGroup, /^capture-/);
  assert.deepEqual(saved[0].boxes, records[0].boxes);
  assert.equal(saved[0].notes, records[0].notes);
  const reloaded = await workspace([...first.state.values()], Object.fromEntries(first.local));
  assert.deepEqual((await reloaded.backup()).records, saved);
  assert.equal(reloaded.get("batch-annotator").value, "Amos");
  assert.equal(reloaded.get("batch-split").value, "train");
});

test("diagnostic assignment applies to the whole group and survives browser storage", async () => {
  const first = await workspace([image("1", {tags: ["low-light", "head-occluded"]}), image("2")]);
  await first.change("batch-split", "diagnostic");
  const saved = (await first.backup()).records;
  assert.deepEqual(saved.map(record => record.split), ["diagnostic", "diagnostic"]);
  assert.deepEqual(saved[0].tags, ["low-light", "head-occluded"]);
  const reloaded = await workspace([...first.state.values()], Object.fromEntries(first.local));
  assert.equal(reloaded.get("batch-split").value, "diagnostic");
  assert.deepEqual((await reloaded.backup()).records, saved);
});

test("typing an annotator once carries the name across imports and image navigation", async () => {
  const app = await workspace();
  app.get("batch-annotator").value = "AL"; await app.get("batch-annotator").emit("input");
  await app.import(photo("one.jpg", "first"), photo("two.jpg", "second"));
  let saved = (await app.backup()).records;
  assert.equal(saved.length, 2);
  assert.deepEqual(saved.map(record => record.annotator), ["AL", "AL"]);
  assert.equal(saved[0].captureGroup, saved[1].captureGroup);
  await app.click("batch-next");
  assert.equal(app.get("batch-annotator").value, "AL");
  await app.import(photo("three.jpg", "third"));
  saved = (await app.backup()).records;
  assert.equal(saved[2].annotator, "AL");
  assert.notEqual(saved[2].captureGroup, saved[0].captureGroup);
  app.get("batch-annotator").value = "New annotator"; await app.get("batch-annotator").emit("input");
  assert.deepEqual((await app.backup()).records.map(record => record.annotator), Array(3).fill("New annotator"));
});

test("restoring project annotators updates the shared name for future imports without rewriting mixed names", async () => {
  const records = [image("1", {annotator: ""}), image("2", {annotator: "", captureGroup: "validation", split: "val"})];
  const app = await workspace(records);
  await app.restore(core.project(records.map(record => ({...record, annotator: "Restored name"}))));
  assert.equal(app.get("batch-annotator").value, "Restored name");
  assert.equal(app.local.get("hide-duck-annotator"), "Restored name");
  await app.import(photo("next.jpg", "after restoration"));
  assert.equal((await app.backup()).records[2].annotator, "Restored name");
  await app.restore(core.project(records.map((record, index) => ({...record, annotator: index ? "Second" : "First"}))));
  assert.deepEqual((await app.backup()).records.slice(0, 2).map(record => record.annotator), ["First", "Second"]);
});

test("a legacy group called new remains selectable for imports and inherits its existing split", async () => {
  const app = await workspace([image("1", {captureGroup: "new", split: "val"})]);
  assert.equal(app.get("batch-import-group").options[0].value, "");
  await app.change("batch-import-group", "new");
  await app.import(photo("extra.jpg", "additional same scene"));
  const saved = (await app.backup()).records;
  assert.deepEqual(saved.map(record => record.captureGroup), ["new", "new"]);
  assert.deepEqual(saved.map(record => record.split), ["val", "val"]);
});

test("photo and bulk group controls refresh the current split and retain valid groups on reload", async () => {
  const app = await workspace([image("1"), image("2", {captureGroup: "validation", split: "val"})]);
  await app.change("batch-group", "validation");
  assert.equal(app.get("batch-split").value, "val");
  await app.click("batch-select-all"); await app.click("batch-new-group");
  let saved = (await app.backup()).records;
  const group = saved[0].captureGroup;
  assert.equal(saved[1].captureGroup, group);
  assert.equal(app.get("batch-group").value, group);
  await app.change("batch-split", "test");
  saved = (await app.backup()).records;
  assert.deepEqual(saved.map(record => record.split), ["test", "test"]);
  assert.doesNotThrow(() => core.validateProject(core.project(saved)));
  assert.deepEqual(core.prepareExport(saved).images.map(record => record.split), ["test", "test"]);
  const reloaded = await workspace([...app.state.values()], Object.fromEntries(app.local));
  assert.deepEqual((await reloaded.backup()).records, saved);
  assert.equal(reloaded.get("batch-split").value, "test");
  assert.equal(reloaded.get("batch-group").value, group);
});

test("changing a group split while an import decodes cannot leave the imported image in a different split", async () => {
  const app = await workspace([image("1")], {}, {deferDecode: true});
  await app.change("batch-import-group", "scene-1");
  const uploading = app.import(photo("extra.jpg", "same scene during split change"));
  for (let attempt = 0; !app.pendingDecodes.length && attempt < 100; attempt++) await new Promise(resolve => setTimeout(resolve, 1));
  assert.equal(app.pendingDecodes.length, 1, "The import reached image decoding");
  if (!app.get("batch-split").disabled && !app.get("batch-fields").disabled) await app.change("batch-split", "val");
  app.pendingDecodes.shift()(); await uploading;
  const saved = (await app.backup()).records;
  assert.equal(saved.length, 2);
  assert.equal(saved[0].captureGroup, saved[1].captureGroup);
  assert.equal(saved[0].split, saved[1].split);
  assert.doesNotThrow(() => core.validateProject(core.project(saved)));
});

const modelVersion = `sha256:${"b".repeat(64)}`;
const connectedModel = {checkpoint_loaded: true, model: "baseline-20261006.pt", version: modelVersion};
function modelPrediction(record, boxes = [[40, 20, 180, 200], [300, 200, 600, 450]]) {
  return {prediction: {checkpoint: connectedModel.model, version: modelVersion, input_sha256: record.id,
    image_width: record.width, image_height: record.height,
    settings: {confidence: 0.1, iou: 0.7, image_size: 640},
    boxes: boxes.map((box, index) => ({label: "duck", confidence: index ? 0.12 : 0.83,
      x_min: box[0], y_min: box[1], x_max: box[2], y_max: box[3]})),
  }};
}
function response(payload, status = 200) { return {ok: status === 200, status, json: async () => payload}; }
function chooseProposal(app, index, checked = true) {
  const input = app.get("batch-proposals-list").children[index].children[0];
  input.checked = checked; return input.emit("change");
}

test("model suggestions are a separate preview until selected and accepted, then stay unfinished with provenance", async () => {
  const record = image("1"), calls = [];
  const app = await workspace([record], {}, {fetch: async (url, options) => {
    calls.push({url, options}); return response(options.method ? modelPrediction(record) : connectedModel);
  }});
  assert.equal(app.get("batch-model-suggest").disabled, true);
  await app.click("batch-model-check");
  await app.click("batch-model-suggest");
  assert.match(calls[1].url, /^http:\/\/127\.0\.0\.1:8000\/api\/predict\?confidence=0.1$/);
  assert.equal(calls[1].options.body, record.blob);
  assert.deepEqual((await app.backup()).records[0].boxes, record.boxes);
  assert.equal(app.get("batch-proposals-accept").disabled, true);
  assert.equal(app.get("batch-proposals-list").children.length, 2);
  await chooseProposal(app, 1);
  await app.click("batch-proposals-accept");
  const saved = (await app.backup()).records[0];
  assert.deepEqual(saved.boxes, [...record.boxes, [300, 200, 600, 450]]);
  assert.equal(saved.annotationStatus, "unlabelled");
  assert.equal(saved.reviewStatus, "pending");
  assert.deepEqual(saved.modelAssistance[0].acceptedIndices, [1]);
  assert.equal(saved.modelAssistance[0].checkpoint, connectedModel.model);
  assert.equal(app.get("batch-export").disabled, true);
  const reloaded = await workspace([...app.state.values()]);
  assert.deepEqual((await reloaded.backup()).records, [saved]);
});

test("zero model detections do not finish an image or turn it into a negative", async () => {
  const record = image("1", {boxes: [], annotationStatus: "unlabelled", condition: "heavy-occlusion"});
  const app = await workspace([record], {}, {fetch: async (_url, options) => response(options.method ? modelPrediction(record, []) : connectedModel)});
  await app.click("batch-model-check"); await app.click("batch-model-suggest");
  assert.match(app.get("batch-model-message").textContent, /No labels or negative status/);
  const saved = (await app.backup()).records[0];
  assert.equal(saved.annotationStatus, "unlabelled"); assert.equal(saved.condition, "heavy-occlusion");
  assert.equal(app.get("batch-proposals-accept").disabled, true);
  assert.equal(app.get("batch-export").disabled, true);
});

test("a prediction finishing after navigation cannot supply boxes to the next image", async () => {
  const records = [image("1"), image("2")]; let complete;
  const app = await workspace(records, {}, {fetch: async (_url, options) => options.method
    ? new Promise(resolve => {complete = resolve;}) : response(connectedModel)});
  await app.click("batch-model-check");
  const pending = app.click("batch-model-suggest"); await settle();
  await app.click("batch-next");
  complete(response(modelPrediction(records[0]))); await pending;
  assert.equal(app.get("batch-model-proposals").hidden, true);
  assert.deepEqual((await app.backup()).records.map(record => record.boxes), records.map(record => record.boxes));
});

test("failed, mismatched and cancelled predictions preserve the current labels", async () => {
  for (const result of [response({}, 429), response(modelPrediction(image("2")))]) {
    const record = image("1");
    const app = await workspace([record], {}, {fetch: async (_url, options) => options.method ? result : response(connectedModel)});
    await app.click("batch-model-check"); await app.click("batch-model-suggest");
    assert.equal(app.get("batch-model-proposals").hidden, true);
    assert.deepEqual((await app.backup()).records[0].boxes, record.boxes);
  }
  const record = image("1"); let complete;
  const app = await workspace([record], {}, {fetch: async (_url, options) => options.method
    ? new Promise(resolve => {complete = resolve;}) : response(connectedModel)});
  await app.click("batch-model-check"); const pending = app.click("batch-model-suggest"); await settle();
  await app.click("batch-model-cancel"); complete(response(modelPrediction(record))); await pending;
  assert.match(app.get("batch-model-message").textContent, /cancelled/);
  assert.deepEqual((await app.backup()).records[0].boxes, record.boxes);
});

test("held-out test assignment discards previews and prevents model requests", async () => {
  const record = image("1"); let predictions = 0;
  const app = await workspace([record], {}, {fetch: async (_url, options) => {
    if (options.method) predictions++;
    return response(options.method ? modelPrediction(record) : connectedModel);
  }});
  await app.click("batch-model-check"); await app.click("batch-model-suggest");
  await chooseProposal(app, 0); await app.change("batch-split", "test");
  assert.equal(app.get("batch-model-proposals").hidden, true);
  assert.equal(app.get("batch-model-suggest").disabled, true);
  await app.click("batch-model-suggest"); assert.equal(predictions, 1);
  assert.deepEqual((await app.backup()).records[0].boxes, record.boxes);
});

test("invalid remote endpoints and confidence cannot send photographs", async () => {
  const record = image("1"); let requests = 0;
  const app = await workspace([record], {}, {fetch: async () => {requests++; return response(connectedModel);}});
  app.get("batch-model-endpoint").value = "https://remote.example";
  await app.click("batch-model-check"); assert.equal(requests, 0);
  app.get("batch-model-endpoint").value = "http://127.0.0.1:8000";
  await app.click("batch-model-check");
  app.get("batch-model-confidence").value = ""; await app.click("batch-model-suggest");
  assert.equal(requests, 1);
});

test("proposal previews, selection and discard preserve unapplied coordinate edits", async () => {
  const record = image("1"); let complete;
  const app = await workspace([record], {}, {fetch: async (_url, options) => options.method
    ? new Promise(resolve => {complete = resolve;}) : response(connectedModel)});
  await app.click("batch-model-check"); const pending = app.click("batch-model-suggest"); await settle();
  app.get("batch-x1").value = "260"; await app.get("batch-x1").emit("input");
  complete(response(modelPrediction(record))); await pending;
  assert.equal(app.get("batch-x1").value, "260");
  await chooseProposal(app, 0); assert.equal(app.get("batch-x1").value, "260");
  await app.click("batch-proposals-discard"); assert.equal(app.get("batch-x1").value, "260");
  await app.click("batch-apply-coordinates");
  assert.equal((await app.backup()).records[0].boxes[0][0], 260);
});

test("restoring a legacy project replaces later assistance history instead of retaining it", async () => {
  const record = image("1");
  const app = await workspace([record], {}, {fetch: async (_url, options) => response(options.method ? modelPrediction(record) : connectedModel)});
  await app.click("batch-model-check"); await app.click("batch-model-suggest");
  await chooseProposal(app, 0); await app.click("batch-proposals-accept");
  assert.equal((await app.backup()).records[0].modelAssistance.length, 1);
  await app.restore(core.project([record]));
  assert.equal((await app.backup()).records[0].modelAssistance, undefined);
});

test("moving an image into an existing held-out group cancels its pending suggestions", async () => {
  const records = [image("1"), image("2", {captureGroup: "held-out", split: "test"})]; let complete;
  const app = await workspace(records, {}, {fetch: async (_url, options) => options.method
    ? new Promise(resolve => {complete = resolve;}) : response(connectedModel)});
  await app.click("batch-model-check"); const pending = app.click("batch-model-suggest"); await settle();
  await app.change("batch-group", "held-out");
  complete(response(modelPrediction(records[0]))); await pending;
  assert.equal(app.get("batch-model-proposals").hidden, true);
  assert.equal(app.get("batch-model-suggest").disabled, true);
  assert.equal((await app.backup()).records[0].split, "test");
});

test("a slow restore locks other imports and restores until its changes are saved", async () => {
  const record = image("1"), app = await workspace([record]); let complete;
  app.get("batch-restore").files = [{size: 20, text: () => new Promise(resolve => {complete = resolve;})}];
  const pending = app.get("batch-restore").emit("change"); await settle();
  assert.equal(app.get("batch-upload").disabled, true);
  assert.equal(app.get("batch-restore").disabled, true);
  await app.import(photo("later.jpg", "must not import during restoration"));
  await app.restore(core.project([{...record, notes: "later project must not interrupt"}]));
  complete(JSON.stringify(core.project([{...record, notes: "restored first"}]))); await pending;
  const saved = (await app.backup()).records;
  assert.equal(saved.length, 1); assert.equal(saved[0].notes, "restored first");
  assert.equal(app.get("batch-upload").disabled, false); assert.equal(app.get("batch-restore").disabled, false);
});

test("restoring a partial project first applies valid coordinate edits to other images", async () => {
  const records = [image("1"), image("2")], app = await workspace(records);
  app.get("batch-x1").value = "270"; await app.get("batch-x1").emit("input");
  await app.restore(core.project([{...records[1], notes: "partial restore"}]));
  const saved = (await app.backup()).records;
  assert.equal(saved[0].boxes[0][0], 270); assert.equal(saved[0].annotationStatus, "unlabelled");
  assert.equal(saved[1].notes, "partial restore");
});

test("restoration accepts larger backups containing model history", async () => {
  const record = image("1"), app = await workspace([record]);
  app.get("batch-restore").files = [{size: 6 * 1024 * 1024, text: async () => JSON.stringify(core.project([{...record, notes: "large backup restored"}]))}];
  await app.get("batch-restore").emit("change");
  assert.equal((await app.backup()).records[0].notes, "large backup restored");
});
