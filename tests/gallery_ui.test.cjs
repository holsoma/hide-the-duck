"use strict";

const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const source = fs.readFileSync(path.join(__dirname, "../app/site/gallery.js"), "utf8");
const base = "https://holsoma.github.io/hide-the-duck/";

// Run the production browser code with observable DOM and lifecycle behaviour.
class Element {
  constructor(tag, ownerDocument) {
    this.tagName = tag.toUpperCase(); this.ownerDocument = ownerDocument;
    this.children = []; this.listeners = new Map(); this.attributes = {};
    this.dataset = {}; this.disabled = false; this.hidden = false; this.tabIndex = -1;
    this.textWrites = 0;
    const properties = new Map();
    this.style = {
      setProperty(name, value) { properties.set(name, String(value)); },
      getPropertyValue(name) { return properties.get(name) || ""; },
    };
  }
  set textContent(value) { this._text = String(value); this.children = []; this.textWrites++; }
  get textContent() { return this._text || ""; }
  append(...children) {
    for (const child of children) { child.parentNode = this; this.children.push(child); }
  }
  replaceChildren(...children) { this.children = []; this._text = ""; this.append(...children); }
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
  removeEventListener(name, callback) {
    this.listeners.set(name, (this.listeners.get(name) || []).filter(listener => listener !== callback));
  }
  contains(element) { return this === element || this.children.some(child => child.contains(element)); }
  focus() { this.ownerDocument.activeElement = this; }
  emit(name, values = {}) {
    if (name === "click" && this.disabled) return;
    const event = {target: this, currentTarget: this, ...values};
    for (const callback of this.listeners.get(name) || []) callback(event);
    this[`on${name}`]?.(event);
  }
}

function photo(id, overrides = {}) {
  return {id, image: `assets/gallery/${id}.jpg`, split: "train", reviewStatus: "approved",
    condition: `Condition ${id}`, description: `Photograph ${id}`, ...overrides};
}
const photos = (count = 36) => Array.from({length: count}, (_, index) => photo(`photo-${index + 1}`));

function gallery(records = photos(), options = {}) {
  const elements = new Map(), observers = [];
  const document = new Element("document");
  document.ownerDocument = document;
  document.hidden = Boolean(options.hidden);
  document.activeElement = null;
  document.getElementById = id => {
    assert.ok(elements.has(id), `Unexpected gallery element: ${id}`);
    return elements.get(id);
  };
  document.createElement = tag => new Element(tag, document);
  for (const [id, tag] of [["gallery-track", "div"], ["gallery-playback", "button"], ["gallery-status", "p"]]) {
    elements.set(id, new Element(tag, document));
  }
  const get = id => document.getElementById(id), container = get("gallery-track");
  const playbackIcons = [document.createElement("svg"), document.createElement("svg")];
  get("gallery-playback").append(...playbackIcons);
  const media = new Element("media-query");
  media.matches = Boolean(options.reducedMotion);
  const window = {
    matchMedia(query) { assert.equal(query, "(prefers-reduced-motion: reduce)"); return media; },
    setTimeout() { assert.fail("The photo wall must not schedule slide timers"); },
    setInterval() { assert.fail("The photo wall must not schedule slide timers"); },
    requestAnimationFrame() { assert.fail("The shared grid motion belongs in CSS"); },
    IntersectionObserver: class {
      constructor(callback, observerOptions) {
        this.callback = callback; this.options = observerOptions; this.targets = [];
        observers.push(this);
      }
      observe(target) { this.targets.push(target); }
      disconnect() { this.disconnected = true; this.targets = []; }
      emit(visible) {
        if (!this.disconnected) {
          this.callback(this.targets.map(target => ({target, isIntersecting: visible})));
        }
      }
    },
  };
  if (options.noMatchMedia) delete window.matchMedia;
  if (options.noMediaEvents) media.addEventListener = undefined;
  if (options.noIntersectionObserver) delete window.IntersectionObserver;
  vm.runInNewContext(source, {window, document}, {filename: "gallery.js"});
  const mount = nextRecords => {
    window.DuckGallery.mount(container, nextRecords, {siteUrl: file => new URL(file, base).href});
    if (!options.offscreen) observers.at(-1)?.emit(true);
  };
  mount(records);
  return {get, container, document, media, observers, playbackIcons, remount: mount,
    setHidden(hidden) { document.hidden = hidden; document.emit("visibilitychange"); },
    setReducedMotion(matches) { media.matches = matches; media.emit("change", {matches}); },
  };
}

const track = app => app.container.children[0];
const grids = app => track(app).children;
const images = grid => grid.children.map(tile => tile.children[0]);
const playing = app => app.container.dataset.playing === "true";
const listenerCount = element => [...element.listeners.values()].reduce((sum, values) => sum + values.length, 0);

test("the gallery exposes one image grid and hides its identical seamless-loop copy", () => {
  const app = gallery();
  assert.equal(track(app).className, "gallery-moving-grid");
  assert.equal(track(app).style.getPropertyValue("--gallery-duration"), "96s");
  assert.equal(grids(app).length, 2);
  const [main, duplicate] = grids(app);
  assert.equal(main.className, "gallery-photo-grid");
  assert.equal(main.getAttribute("aria-hidden"), null);
  assert.equal(duplicate.getAttribute("aria-hidden"), "true");
  assert.equal(duplicate.getAttribute("inert"), "");
  assert.deepEqual(images(duplicate).map(image => image.src), images(main).map(image => image.src));
  assert.equal(main.children.length, 36);
  for (const [index, tile] of main.children.entries()) {
    assert.equal(tile.tagName, "DIV");
    assert.equal(tile.className, "gallery-photo");
    assert.equal(tile.children.length, 1, "Photographs must have no caption or description element");
    assert.equal(tile.children[0].tagName, "IMG");
    assert.equal(tile.children[0].alt, `Photograph photo-${index + 1}`);
    assert.equal(tile.children[0].src, `${base}assets/gallery/photo-${index + 1}.jpg`);
    assert.equal(tile.tabIndex, -1, "Each photograph must not add a keyboard stop");
  }
  assert.ok(images(duplicate).every(image => image.alt === ""));
  assert.equal(app.container.tabIndex, 0, "The viewport needs one keyboard stop to pause the wall");
  assert.equal(app.container.dataset.static, "false");
  assert.equal(playing(app), true);
});

test("only unique approved training JPEG paths from the gallery directory are displayed", () => {
  const rejected = [
    {split: "val"}, {split: "test"}, {reviewStatus: "pending"}, {reviewStatus: "rejected"},
    {image: ""}, {image: "https://example.com/photo.jpg"}, {image: "/assets/gallery/photo.jpg"},
    {image: "assets/gallery/../private.jpg"}, {image: "assets/gallery/%2e%2e/private.jpg"},
    {image: "assets\\gallery\\photo.jpg"}, {image: "assets/gallery/photo.jpg?private=1"},
    {image: "assets/gallery/photo.svg"}, {image: "assets/gallery/photo.jpg/extra"},
    {image: "assets/gallery/photo.jpg#fragment"},
  ].map((changes, index) => photo(`rejected-${index}`, changes));
  const app = gallery([null, ...rejected, photo("first"), photo("first"), photo("second")]);
  assert.deepEqual(images(grids(app)[0]).map(image => image.src), [
    `${base}assets/gallery/first.jpg`, `${base}assets/gallery/second.jpg`,
  ]);
  assert.equal(app.get("gallery-status").textContent, "2 photographs");
});

test("safe thumbnails are preferred and rejected thumbnails fall back to the approved image", () => {
  const invalid = [undefined, "", "https://example.com/thumbnail.jpg", "assets/gallery/../private.jpg",
    "assets/gallery/%2e%2e/private.jpg", "assets/gallery/thumb.jpg?private=1", "assets/gallery/thumb.svg",
    "/assets/gallery/thumb.jpg", "assets\\gallery\\thumb.jpg"];
  const records = [photo("thumb", {thumbnail: "assets/gallery/thumb-small.jpg"}),
    ...invalid.map((thumbnail, index) => photo(`fallback-${index}`, {thumbnail}))];
  const app = gallery(records), rendered = images(grids(app)[0]);
  assert.equal(rendered[0].src, `${base}assets/gallery/thumb-small.jpg`);
  assert.deepEqual(rendered.slice(1).map(image => image.src), records.slice(1).map(record => `${base}${record.image}`));
});

test("the first visible frame prepares every thumbnail before distant tiles drift into view", () => {
  const app = gallery(undefined, {offscreen: true});
  const [main, duplicate] = grids(app).map(images);
  assert.ok(main.slice(0, 24).every(image => image.loading === "eager"));
  assert.ok(main.slice(24).every(image => image.loading === "lazy"));
  assert.ok(duplicate.every(image => image.loading === "lazy"));
  app.observers[0].emit(true);
  assert.ok([...main, ...duplicate].every(image => image.loading === "eager"));
  app.observers[0].emit(false);
  assert.ok([...main, ...duplicate].every(image => image.loading === "eager"));
  const unsupported = gallery(undefined, {noIntersectionObserver: true});
  assert.ok(grids(unsupported).flatMap(images).every(image => image.loading === "eager"));
});

test("image descriptions remain accessible with useful fallbacks and missing-image feedback", () => {
  const app = gallery([photo("described"), photo("condition", {description: ""}),
    photo("fallback", {description: "", condition: ""})]);
  const grid = grids(app)[0], rendered = images(grid);
  assert.deepEqual(rendered.map(image => image.alt), [
    "Photograph described", "Condition condition", "Reviewed training photograph",
  ]);
  rendered[0].emit("error");
  assert.equal(grid.children[0].children[0].tagName, "SPAN");
  assert.equal(grid.children[0].children[0].textContent, "Photograph unavailable");
});

test("empty and invalid records show an empty state with no playable or focusable gallery", () => {
  for (const records of [[], null, "invalid", [photo("pending", {reviewStatus: "pending"})]]) {
    const app = gallery(records);
    assert.equal(app.container.children.length, 0);
    assert.match(app.container.textContent, /photographs are unavailable/);
    assert.equal(app.get("gallery-status").textContent, "No photographs available");
    assert.equal(app.get("gallery-playback").disabled, true);
    assert.equal(app.get("gallery-playback").hidden, true);
    assert.equal(app.container.tabIndex, -1);
    assert.equal(playing(app), false);
  }
});

test("small collections remain a single static grid without duplicated photos or playback", () => {
  for (const count of [1, 3, 24]) {
    const app = gallery(photos(count));
    assert.equal(grids(app).length, 1);
    assert.equal(images(grids(app)[0]).length, count);
    assert.equal(app.container.dataset.static, "true");
    assert.equal(playing(app), false);
    assert.equal(app.get("gallery-playback").disabled, true);
    assert.equal(app.get("gallery-playback").hidden, true);
  }
});

test("the icon-only Pause and Play control preserves its SVGs, focus and gallery count", () => {
  const app = gallery(), playback = app.get("gallery-playback"), status = app.get("gallery-status");
  const countWrites = status.textWrites;
  playback.focus();
  assert.equal(playback.disabled, false);
  assert.equal(playback.hidden, false);
  assert.equal(playback.dataset.state, "playing");
  assert.equal(playback.getAttribute("aria-label"), "Pause gallery");
  assert.equal(playback.getAttribute("title"), "Pause gallery");
  assert.deepEqual(playback.children, app.playbackIcons);
  playback.emit("click");
  assert.equal(playing(app), false);
  assert.equal(playback.dataset.state, "paused");
  assert.equal(playback.getAttribute("aria-label"), "Play gallery");
  assert.equal(playback.getAttribute("title"), "Play gallery");
  playback.emit("click");
  assert.equal(playing(app), true);
  assert.equal(playback.dataset.state, "playing");
  assert.equal(playback.getAttribute("aria-label"), "Pause gallery");
  assert.equal(playback.getAttribute("title"), "Pause gallery");
  assert.deepEqual(playback.children, app.playbackIcons);
  assert.equal(playback.textWrites, 0, "Playback updates must preserve the icon-only button contents");
  assert.equal(app.document.activeElement, playback);
  assert.equal(status.textContent, "36 photographs");
  assert.equal(status.textWrites, countWrites, "Playback changes must not rewrite or announce the image count");
});

test("pointer hover leaves the gallery moving and cannot override a manual pause", () => {
  const app = gallery(), viewport = app.container, playback = app.get("gallery-playback");
  for (const pointerType of ["mouse", "pen", "touch"]) {
    viewport.emit("pointerenter", {pointerType});
    assert.equal(playing(app), true, `${pointerType} hover must not pause the gallery`);
    playback.emit("click");
    viewport.emit("pointerleave", {pointerType});
    viewport.emit("pointerenter", {pointerType});
    assert.equal(playing(app), false, "Pointer movement must preserve an explicit Pause");
    playback.emit("click");
    assert.equal(playing(app), true, "Play must resume while the pointer remains over the gallery");
    viewport.emit("pointerleave", {pointerType});
    assert.equal(playing(app), true);
  }
});

test("viewport focus still pauses playback until focus leaves the gallery", () => {
  const app = gallery(), viewport = app.container;
  viewport.emit("focusin");
  assert.equal(playing(app), false);
  viewport.emit("focusout", {relatedTarget: grids(app)[0].children[0]});
  assert.equal(playing(app), false, "Focus moving within the viewport must keep playback paused");
  viewport.emit("focusout", {relatedTarget: app.get("gallery-playback")});
  assert.equal(playing(app), true);
});

test("manual pause survives interaction, page visibility and off-screen changes", () => {
  const app = gallery(), playback = app.get("gallery-playback"), observer = app.observers[0];
  playback.emit("click");
  app.container.emit("pointerenter"); app.container.emit("pointerleave");
  app.container.emit("focusin"); app.container.emit("focusout", {relatedTarget: null});
  app.setHidden(true); app.setHidden(false); observer.emit(false); observer.emit(true);
  assert.equal(playing(app), false);
  assert.equal(playback.dataset.state, "paused");
  playback.emit("click");
  assert.equal(playing(app), true);
});

test("hidden documents and off-screen viewports pause independently and preserve image order", () => {
  const app = gallery(), observer = app.observers[0], originalTrack = track(app);
  assert.deepEqual(observer.targets, [app.container]);
  observer.emit(false);
  assert.equal(playing(app), false);
  app.setHidden(true); observer.emit(true);
  assert.equal(playing(app), false);
  app.setHidden(false);
  assert.equal(playing(app), true);
  assert.equal(track(app), originalTrack, "Pausing must preserve the existing grid and animation position");
  const hidden = gallery(undefined, {hidden: true});
  assert.equal(playing(hidden), false);
  hidden.setHidden(false);
  assert.equal(playing(hidden), true);
  const offscreen = gallery(undefined, {offscreen: true});
  assert.equal(playing(offscreen), false);
  offscreen.observers[0].emit(true);
  assert.equal(playing(offscreen), true);
});

test("reduced motion exposes a static grid and disables playback", () => {
  const app = gallery(undefined, {reducedMotion: true}), playback = app.get("gallery-playback");
  assert.equal(app.container.dataset.static, "true");
  assert.equal(playing(app), false);
  assert.equal(playback.disabled, true);
  assert.equal(playback.hidden, true);
  assert.equal(images(grids(app)[0]).length, 36, "The static grid must retain every photograph");
  playback.emit("click");
  assert.equal(playing(app), false);
  app.setReducedMotion(false);
  assert.equal(app.container.dataset.static, "false");
  assert.equal(playing(app), false, "Removing a motion preference must not restart movement automatically");
  assert.equal(playback.disabled, false);
  playback.emit("click");
  assert.equal(playing(app), true);
});

test("changing to reduced motion immediately stops playback until another Play action", () => {
  const app = gallery();
  app.setReducedMotion(true);
  assert.equal(app.container.dataset.static, "true");
  assert.equal(playing(app), false);
  app.setReducedMotion(false);
  assert.equal(playing(app), false);
  app.get("gallery-playback").emit("click");
  assert.equal(playing(app), true);
});

test("optional browser visibility and motion APIs are not required", () => {
  for (const options of [{noIntersectionObserver: true}, {noMatchMedia: true}, {noMediaEvents: true}]) {
    const app = gallery(undefined, options);
    assert.equal(playing(app), true);
    app.get("gallery-playback").emit("click");
    assert.equal(playing(app), false);
  }
});

test("remounting removes the previous observer and listeners and installs one working set", () => {
  const app = gallery(), oldObserver = app.observers[0];
  const oldTrack = track(app);
  app.remount(photos(39));
  assert.equal(oldObserver.disconnected, true);
  assert.notEqual(track(app), oldTrack);
  assert.equal(app.document.listeners.get("visibilitychange").length, 1);
  assert.equal(app.container.listeners.get("focusin").length, 1);
  assert.equal(app.container.listeners.get("focusout").length, 1);
  assert.equal(app.container.listeners.has("pointerenter"), false);
  assert.equal(app.container.listeners.has("pointerleave"), false);
  assert.equal(app.media.listeners.get("change").length, 1);
  assert.equal(app.get("gallery-status").textContent, "39 photographs");
  oldObserver.emit(false);
  assert.equal(playing(app), true);
  app.container.emit("focusin");
  assert.equal(playing(app), false);
  app.container.emit("focusout", {relatedTarget: null});
  assert.equal(playing(app), true);
  app.container._duckGalleryCleanup();
  assert.equal(playing(app), false);
  assert.equal(app.observers[1].disconnected, true);
  assert.equal(listenerCount(app.container), 0);
  assert.equal(listenerCount(app.document), 0);
  assert.equal(listenerCount(app.media), 0);
  assert.equal(app.get("gallery-playback").onclick, null);
});
