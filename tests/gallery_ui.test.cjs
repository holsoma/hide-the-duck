"use strict";

const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const source = fs.readFileSync(path.join(__dirname, "../app/site/gallery.js"), "utf8");
const base = "https://holsoma.github.io/hide-the-duck/";

// Run the production browser code with DOM geometry, focus and event behaviour.
class Element {
  constructor(tag, ownerDocument) {
    this.tagName = tag.toUpperCase(); this.ownerDocument = ownerDocument;
    this.children = []; this.listeners = new Map(); this.attributes = {};
    this.dataset = {}; this.disabled = false; this.hidden = false;
    this.tabIndex = -1; this.offsetLeft = 120; this.offsetWidth = 360;
    this.clientWidth = 1000; this.scrolls = []; this.focuses = [];
  }
  set textContent(value) { this._text = String(value); this.children = []; }
  get textContent() { return this._text || ""; }
  append(...children) {
    for (const child of children) {
      child.parentNode = this;
      child.offsetLeft = this.offsetLeft + this.children.length * 400;
      this.children.push(child);
    }
  }
  replaceChildren(...children) {
    this.children = []; this._text = ""; this.append(...children);
  }
  replaceWith(replacement) {
    const index = this.parentNode.children.indexOf(this);
    this.parentNode.children[index] = replacement; replacement.parentNode = this.parentNode;
  }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  getAttribute(name) { return this.attributes[name] ?? null; }
  addEventListener(name, callback) {
    if (!this.listeners.has(name)) this.listeners.set(name, []);
    this.listeners.get(name).push(callback);
  }
  focus(options = {}) {
    this.ownerDocument.activeElement = this; this.focuses.push({...options});
  }
  scrollTo(options) { this.scrolls.push({...options}); }
  emit(name, values = {}) {
    const event = {target: this, currentTarget: this, detail: 1,
      altKey: false, ctrlKey: false, metaKey: false, defaultPrevented: false,
      preventDefault() { this.defaultPrevented = true; }, ...values};
    for (const callback of this.listeners.get(name) || []) callback(event);
    this[`on${name}`]?.(event);
    return event;
  }
}

function photo(id, overrides = {}) {
  return {id, image: `assets/gallery/${id}.jpg`, split: "train", reviewStatus: "approved",
    condition: `Condition ${id}`, description: `Photograph ${id}`, ...overrides};
}

function gallery(records = [photo("first"), photo("second"), photo("third")], options = {}) {
  const elements = new Map(), globalListeners = [], timers = [];
  const document = {
    getElementById(id) { assert.ok(elements.has(id), `Missing gallery element: ${id}`); return elements.get(id); },
    createElement(tag) { return new Element(tag, document); },
    addEventListener(...args) { globalListeners.push(args); },
    activeElement: null,
  };
  for (const [id, tag] of [
    ["training-gallery", "div"], ["gallery-previous", "button"], ["gallery-next", "button"],
    ["gallery-caption", "div"], ["gallery-status", "span"], ["gallery-condition", "h4"],
    ["gallery-description", "p"], ["gallery-preset-link", "a"],
  ]) elements.set(id, new Element(tag, document));
  const timer = (...args) => { timers.push(args); return timers.length; };
  const window = {
    matchMedia: () => ({matches: Boolean(options.reducedMotion)}),
    addEventListener(...args) { globalListeners.push(args); },
    setInterval: timer, setTimeout: timer, requestAnimationFrame: timer,
  };
  if (options.noMatchMedia) delete window.matchMedia;
  vm.runInNewContext(source, {window, document, setInterval: timer, setTimeout: timer,
    requestAnimationFrame: timer}, {filename: "gallery.js"});
  const get = id => document.getElementById(id), container = get("training-gallery");
  const api = window.DuckGallery.mount(container, records, {siteUrl: file => new URL(file, base).href});
  return {get, container, api, document, timers, globalListeners};
}

function selected(app, index) {
  assert.equal(app.api.activeIndex, index);
  const buttons = app.container.children;
  assert.equal(buttons.filter(button => button.getAttribute("aria-pressed") === "true").length, 1);
  assert.equal(buttons.filter(button => button.tabIndex === 0).length, 1);
  for (const [position, button] of buttons.entries()) {
    assert.equal(button.getAttribute("aria-pressed"), String(position === index));
    assert.equal(button.tabIndex, position === index ? 0 : -1);
  }
}

test("mount selects one accessible photograph and resolves images under the Pages project", () => {
  const app = gallery(); selected(app, 0);
  assert.equal(app.container.children.length, 3);
  for (const [index, button] of app.container.children.entries()) {
    assert.equal(button.tagName, "BUTTON"); assert.equal(button.type, "button");
    assert.equal(button.className, "gallery-slide");
    assert.match(button.getAttribute("aria-label"), new RegExp(`photograph ${index + 1} of 3`));
    assert.equal(button.children[0].alt, "");
    assert.equal(button.children[0].src, `${base}assets/gallery/${["first", "second", "third"][index]}.jpg`);
  }
  assert.equal(app.get("gallery-caption").hidden, false);
  assert.equal(app.get("gallery-condition").textContent, "Condition first");
  assert.equal(app.get("gallery-description").textContent, "Photograph first");
  assert.equal(app.get("gallery-status").textContent, "01 / 03 · Condition first");
  assert.equal(app.get("gallery-previous").disabled, false);
  assert.equal(app.get("gallery-next").disabled, false);
  assert.equal(app.container.scrolls.at(-1).behavior, "auto");
});

test("selecting a slide updates its caption and encoded detector preset without stealing focus", () => {
  const id = "duck 3/?", app = gallery([photo("first"), photo("second"), photo("third", {id})]);
  const previous = app.get("gallery-previous"); previous.focus();
  app.container.children[2].emit("click"); selected(app, 2);
  assert.equal(app.get("gallery-condition").textContent, "Condition third");
  assert.equal(app.get("gallery-description").textContent, "Photograph third");
  assert.equal(app.get("gallery-status").textContent, "03 / 03 · Condition third");
  const preset = new URL(app.get("gallery-preset-link").href, base);
  assert.equal(preset.pathname, "/hide-the-duck/detector.html");
  assert.equal(preset.searchParams.get("preset"), id);
  assert.equal(preset.hash, "");
  assert.equal(app.document.activeElement, previous);
  assert.equal(app.container.dataset.instant, "false");
  const scroll = app.container.scrolls.at(-1), slide = app.container.children[2];
  assert.equal(scroll.behavior, "smooth");
  assert.equal(scroll.left, slide.offsetLeft - app.container.offsetLeft - (app.container.clientWidth - slide.offsetWidth) / 2);
});

test("previous and next wrap at either end while maintaining one selected slide", () => {
  const app = gallery();
  app.get("gallery-previous").emit("click", {detail: 0}); selected(app, 2);
  assert.equal(app.container.scrolls.at(-1).behavior, "auto");
  app.get("gallery-next").emit("click", {detail: 0}); selected(app, 0);
  app.get("gallery-next").emit("click"); selected(app, 1);
  app.get("gallery-previous").emit("click"); selected(app, 0);
  app.api.select(5, {instant: true}); selected(app, 2);
  app.api.select(-1, {instant: true}); selected(app, 2);
});

test("scoped arrow, Home and End keys move selection and focus to the selected slide", () => {
  const app = gallery();
  for (const [key, index] of [["ArrowLeft", 2], ["ArrowRight", 0], ["End", 2], ["Home", 0], ["ArrowRight", 1]]) {
    const event = app.container.emit("keydown", {key}); selected(app, index);
    assert.equal(event.defaultPrevented, true);
    assert.equal(app.document.activeElement, app.container.children[index]);
    assert.deepEqual(app.document.activeElement.focuses.at(-1), {preventScroll: true});
    assert.equal(app.container.scrolls.at(-1).behavior, "auto");
  }
  assert.equal(app.globalListeners.length, 0, "Navigation must be scoped to the carousel");
});

test("unrelated and modified keys preserve selection and browser key behaviour", () => {
  const app = gallery(); app.api.select(1, {instant: true, focus: true});
  const scrollCount = app.container.scrolls.length, focused = app.document.activeElement;
  for (const values of [{key: "Tab"}, {key: "Escape"}, {key: "Enter"}, {key: "ArrowUp"},
    {key: "ArrowRight", ctrlKey: true}, {key: "ArrowLeft", altKey: true}, {key: "End", metaKey: true}]) {
    assert.equal(app.container.emit("keydown", values).defaultPrevented, false); selected(app, 1);
    assert.equal(app.document.activeElement, focused);
    assert.equal(app.container.scrolls.length, scrollCount);
  }
});

test("only approved training JPEG paths from the gallery directory are mounted", () => {
  const rejected = [
    {split: "val"}, {split: "test"}, {reviewStatus: "pending"}, {reviewStatus: "rejected"},
    {image: ""}, {image: "https://example.com/photo.jpg"}, {image: "/assets/gallery/photo.jpg"},
    {image: "assets/gallery/../private.jpg"}, {image: "assets/gallery/%2e%2e/private.jpg"},
    {image: "assets\\gallery\\photo.jpg"}, {image: "assets/gallery/photo.jpg?private=1"},
    {image: "assets/gallery/photo.svg"}, {image: "assets/gallery/photo.jpg/extra"},
  ].map((changes, index) => photo(`rejected-${index}`, changes));
  const app = gallery([photo("approved-first"), ...rejected, photo("approved-second")]);
  assert.equal(app.container.children.length, 2); selected(app, 0);
  app.get("gallery-next").emit("click"); selected(app, 1);
  assert.equal(app.get("gallery-condition").textContent, "Condition approved-second");
  assert.equal(app.get("gallery-status").textContent, "02 / 02 · Condition approved-second");
  assert.equal(app.container.children[1].children[0].src, `${base}assets/gallery/approved-second.jpg`);
});

test("empty or entirely unapproved galleries have disabled controls and no visible caption", () => {
  for (const records of [[], undefined, "invalid", [photo("pending", {reviewStatus: "pending"})]]) {
    const app = gallery(records === undefined ? null : records);
    assert.equal(app.container.children.length, 0);
    assert.equal(app.get("gallery-previous").disabled, true);
    assert.equal(app.get("gallery-next").disabled, true);
    assert.equal(app.get("gallery-caption").hidden, true);
    assert.equal(app.get("gallery-status").textContent, "No photographs available");
    assert.match(app.container.textContent, /photographs are unavailable/);
    assert.doesNotThrow(() => app.api.select(0));
    assert.equal(app.container.scrolls.length, 0);
  }
});

test("a single photograph remains selected and disables both direction controls", () => {
  const app = gallery([photo("only")]); selected(app, 0);
  assert.equal(app.get("gallery-previous").disabled, true);
  assert.equal(app.get("gallery-next").disabled, true);
  app.container.emit("keydown", {key: "ArrowRight"}); selected(app, 0);
  assert.equal(app.document.activeElement, app.container.children[0]);
});

test("reduced motion makes slide changes immediate without requiring matchMedia support", () => {
  const app = gallery(undefined, {reducedMotion: true});
  app.get("gallery-next").emit("click"); selected(app, 1);
  assert.equal(app.container.dataset.instant, "true");
  assert.equal(app.container.scrolls.at(-1).behavior, "auto");
  const unsupported = gallery(undefined, {noMatchMedia: true});
  assert.doesNotThrow(() => unsupported.get("gallery-next").emit("click"));
  selected(unsupported, 1);
});

test("photographs change only in response to selection and no autoplay timers are registered", () => {
  const app = gallery(); selected(app, 0);
  assert.equal(app.timers.length, 0);
  assert.equal(app.container.scrolls.length, 1);
  app.get("gallery-next").emit("click"); selected(app, 1);
  assert.equal(app.timers.length, 0);
});
