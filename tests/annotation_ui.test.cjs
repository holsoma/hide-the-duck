"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { webcrypto } = require("node:crypto");
const core = require("../app/site/annotation-core.js");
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
    window: {DuckAnnotation: core, addEventListener() {}, confirm: () => true}, document,
    localStorage: {getItem: key => local.get(key) || null, setItem: (key, value) => local.set(key, value), removeItem: key => local.delete(key)},
    indexedDB: {open: () => request(database)}, Blob, Image, Option, TextEncoder, Uint8Array, crypto: webcrypto,
    ResizeObserver: class {observe() {}},
    URL: {createObjectURL: blob => {const url = `blob:${++urlCount}`; urls.set(url, blob); return url;}, revokeObjectURL() {}},
    setTimeout() {},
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
