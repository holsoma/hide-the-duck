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
  removeEventListener(name, callback) {
    this.listeners.set(name, (this.listeners.get(name) || []).filter(listener => listener !== callback));
  }
  contains(element) {
    return this === element || this.children.some(child => child.contains(element));
  }
  closest(selector) {
    assert.equal(selector, ".training-carousel");
    for (let element = this; element; element = element.parentNode) {
      if ((element.className || "").split(/\s+/).includes("training-carousel")) return element;
    }
    return null;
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
  const elements = new Map(), globalListeners = [], timers = new Map(), timerCalls = [];
  const documentListeners = new Map(), mediaListeners = [], observers = [];
  let now = 0, nextTimer = 0;
  const document = {
    getElementById(id) { assert.ok(elements.has(id), `Missing gallery element: ${id}`); return elements.get(id); },
    createElement(tag) { return new Element(tag, document); },
    addEventListener(name, callback) {
      globalListeners.push({target: "document", name, callback});
      if (!documentListeners.has(name)) documentListeners.set(name, []);
      documentListeners.get(name).push(callback);
    },
    removeEventListener(name, callback) {
      documentListeners.set(name, (documentListeners.get(name) || []).filter(listener => listener !== callback));
      const index = globalListeners.findIndex(listener => listener.target === "document"
        && listener.name === name && listener.callback === callback);
      if (index >= 0) globalListeners.splice(index, 1);
    },
    emit(name) {
      for (const callback of documentListeners.get(name) || []) callback({target: document});
    },
    hidden: Boolean(options.hidden),
    activeElement: null,
  };
  for (const [id, tag] of [
    ["training-gallery", "div"], ["gallery-previous", "button"], ["gallery-next", "button"],
    ["gallery-playback", "button"],
    ["gallery-caption", "div"], ["gallery-status", "span"], ["gallery-condition", "h4"],
    ["gallery-description", "p"], ["gallery-preset-link", "a"],
  ]) elements.set(id, new Element(tag, document));
  const get = id => document.getElementById(id), container = get("training-gallery");
  const carousel = options.noCarousel ? container : new Element("section", document);
  if (!options.noCarousel) {
    carousel.className = "training-carousel";
    carousel.append(...elements.values());
  }
  get("gallery-status").setAttribute("aria-live", "polite");
  const timer = (callback, delay) => {
    assert.equal(typeof callback, "function");
    assert.ok(delay > 0, "Autoplay must schedule a positive delay");
    const id = ++nextTimer;
    timers.set(id, {callback, at: now + delay}); timerCalls.push({id, delay});
    return id;
  };
  const media = {
    matches: Boolean(options.reducedMotion),
    addEventListener(name, callback) { assert.equal(name, "change"); mediaListeners.push(callback); },
    removeEventListener(name, callback) {
      assert.equal(name, "change");
      const index = mediaListeners.indexOf(callback);
      if (index >= 0) mediaListeners.splice(index, 1);
    },
  };
  const window = {
    matchMedia: () => media,
    addEventListener(name, callback) { globalListeners.push({target: "window", name, callback}); },
    setTimeout: timer,
    clearTimeout(id) { timers.delete(id); },
    IntersectionObserver: class {
      constructor(callback, observerOptions) {
        this.callback = callback; this.options = observerOptions; this.targets = [];
        observers.push(this);
      }
      observe(target) { this.targets.push(target); }
      disconnect() { this.disconnected = true; this.targets = []; }
      emit(visible, ratio = visible ? 1 : 0) {
        if (this.disconnected) return;
        this.callback(this.targets.map(target => ({target, isIntersecting: visible, intersectionRatio: ratio})));
      }
    },
  };
  if (options.noMatchMedia) delete window.matchMedia;
  if (options.noMediaEvents) delete media.addEventListener;
  if (options.noIntersectionObserver) delete window.IntersectionObserver;
  vm.runInNewContext(source, {window, document}, {filename: "gallery.js"});
  const api = window.DuckGallery.mount(container, records, {siteUrl: file => new URL(file, base).href});
  if (!options.offscreen) observers.at(-1)?.emit(true);
  return {get, container, carousel, api, document, timers, timerCalls, globalListeners, observers,
    remount(nextRecords) {
      this.api = window.DuckGallery.mount(container, nextRecords, {siteUrl: file => new URL(file, base).href});
      if (!options.offscreen && !observers.at(-1)?.disconnected) observers.at(-1)?.emit(true);
      return this.api;
    },
    advance(milliseconds) {
      const end = now + milliseconds;
      for (let count = 0; ; count++) {
        assert.ok(count < 100, "Unexpected repeated timer scheduling");
        const next = [...timers.entries()].sort((a, b) => a[1].at - b[1].at)[0];
        if (!next || next[1].at > end) break;
        now = next[1].at; timers.delete(next[0]); next[1].callback();
      }
      now = end;
    },
    setHidden(hidden) { document.hidden = hidden; document.emit("visibilitychange"); },
    setReducedMotion(matches) {
      media.matches = matches;
      for (const callback of mediaListeners) callback({matches});
    },
  };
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
  assert.equal(app.globalListeners.some(listener => listener.name === "keydown"), false,
    "Navigation must be scoped to the carousel");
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
    assert.equal(app.get("gallery-playback").disabled, true);
    assert.equal(app.timers.size, 0);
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
  assert.equal(app.get("gallery-playback").disabled, true);
  assert.equal(app.timers.size, 0);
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

test("autoplay advances every five seconds without moving focus and wraps immediately", () => {
  const app = gallery(); selected(app, 0);
  const outside = new Element("button", app.document); outside.focus();
  assert.equal(app.timers.size, 1);
  assert.equal(app.timerCalls[0].delay, 5000);
  assert.equal(app.container.scrolls.length, 1);
  app.advance(4999); selected(app, 0);
  app.advance(1); selected(app, 1);
  assert.equal(app.container.scrolls.at(-1).behavior, "smooth");
  app.advance(5000); selected(app, 2);
  app.advance(5000); selected(app, 0);
  assert.equal(app.container.scrolls.at(-1).behavior, "auto");
  assert.equal(app.container.dataset.instant, "true");
  assert.equal(app.document.activeElement, outside);
  assert.equal(app.container.children.some(button => button.focuses.length), false);
  assert.equal(app.timers.size, 1, "Only one advance may be pending");
});

test("manual selection restarts the full five-second delay", () => {
  const app = gallery(); app.advance(4000);
  app.get("gallery-next").emit("click"); selected(app, 1);
  app.advance(4999); selected(app, 1);
  app.advance(1); selected(app, 2);
  app.advance(4000); app.container.children[0].emit("click"); selected(app, 0);
  app.advance(4999); selected(app, 0);
  app.advance(1); selected(app, 1);
  app.advance(4000); app.api.select(2); selected(app, 2);
  app.advance(4999); selected(app, 2);
  app.advance(1); selected(app, 0);
  assert.equal(app.timers.size, 1);
});

test("Pause and Play controls update their labels, timers and live announcements", () => {
  const app = gallery(), playback = app.get("gallery-playback"), status = app.get("gallery-status");
  assert.equal(playback.disabled, false);
  assert.equal(playback.textContent, "Pause");
  assert.equal(playback.getAttribute("aria-label"), "Pause gallery");
  assert.equal(status.getAttribute("aria-live"), "off");
  app.advance(4000); playback.emit("click");
  assert.equal(playback.textContent, "Play");
  assert.equal(playback.getAttribute("aria-label"), "Play gallery");
  assert.equal(status.getAttribute("aria-live"), "polite");
  assert.equal(app.timers.size, 0);
  app.advance(10000); selected(app, 0);
  playback.emit("click");
  assert.equal(playback.textContent, "Pause");
  assert.equal(status.getAttribute("aria-live"), "off");
  app.advance(4999); selected(app, 0);
  app.advance(1); selected(app, 1);
});

test("hover and keyboard focus independently pause playback until both leave", () => {
  const app = gallery(), carousel = app.carousel, status = app.get("gallery-status");
  app.advance(4000); carousel.emit("pointerenter");
  assert.equal(app.timers.size, 0);
  assert.equal(status.getAttribute("aria-live"), "polite");
  carousel.emit("focusin", {target: app.container.children[0]});
  carousel.emit("pointerleave");
  app.advance(10000); selected(app, 0);
  carousel.emit("focusout", {relatedTarget: app.get("gallery-next")});
  assert.equal(app.timers.size, 0, "Moving focus within the carousel must keep playback paused");
  carousel.emit("focusout", {relatedTarget: new Element("button", app.document)});
  assert.equal(status.getAttribute("aria-live"), "off");
  app.advance(4999); selected(app, 0);
  app.advance(1); selected(app, 1);
});

test("manual pause survives interaction and visibility changes, and explicit Play resumes", () => {
  const app = gallery(), playback = app.get("gallery-playback"), observer = app.observers[0];
  playback.emit("click");
  app.carousel.emit("pointerenter"); app.carousel.emit("pointerleave");
  app.carousel.emit("focusin"); app.carousel.emit("focusout", {relatedTarget: null});
  app.carousel.emit("pointerdown"); app.carousel.emit("pointerup");
  app.setHidden(true); app.setHidden(false); observer.emit(false); observer.emit(true);
  assert.equal(app.timers.size, 0);
  app.advance(10000); selected(app, 0);
  app.carousel.emit("pointerenter"); app.carousel.emit("focusin");
  app.carousel.emit("pointerdown"); playback.emit("click");
  assert.equal(app.timers.size, 1);
  assert.equal(app.get("gallery-status").getAttribute("aria-live"), "off");
  app.advance(5000); selected(app, 1);
  app.setHidden(true); app.advance(10000); selected(app, 1);
  app.setHidden(false); app.advance(5000); selected(app, 2);
});

test("pointer presses pause playback and release or cancellation respects other blockers", () => {
  const app = gallery(), carousel = app.carousel;
  carousel.emit("pointerdown"); app.advance(10000); selected(app, 0);
  assert.equal(app.timers.size, 0);
  carousel.emit("pointerup"); app.advance(5000); selected(app, 1);
  carousel.emit("pointerdown"); app.advance(10000); selected(app, 1);
  carousel.emit("pointercancel"); app.advance(5000); selected(app, 2);
  carousel.emit("pointerenter"); carousel.emit("pointerdown");
  carousel.emit("pointercancel"); app.advance(10000); selected(app, 2);
  carousel.emit("pointerleave"); app.advance(5000); selected(app, 0);
  carousel.emit("pointerenter"); carousel.emit("pointerdown"); carousel.emit("pointerup");
  app.advance(10000); selected(app, 0);
  carousel.emit("pointerleave"); app.advance(5000); selected(app, 1);
});

test("hidden documents pause playback and resume with a full delay when visible", () => {
  const app = gallery(); app.advance(4000); app.setHidden(true);
  assert.equal(app.timers.size, 0);
  assert.equal(app.get("gallery-status").getAttribute("aria-live"), "polite");
  app.advance(10000); selected(app, 0);
  app.setHidden(false); app.advance(4999); selected(app, 0);
  app.advance(1); selected(app, 1);
  const hidden = gallery(undefined, {hidden: true});
  assert.equal(hidden.timers.size, 0);
  hidden.advance(10000); selected(hidden, 0);
  hidden.setHidden(false); hidden.advance(5000); selected(hidden, 1);
});

test("the visibility observer pauses off-screen playback and shares other pause blockers", () => {
  const app = gallery(); assert.equal(app.observers.length, 1);
  const observer = app.observers[0];
  assert.equal(observer.options.threshold, 0.2);
  assert.deepEqual(observer.targets, [app.carousel]);
  app.advance(4000); observer.emit(true, 0.19);
  assert.equal(app.timers.size, 0);
  app.advance(10000); selected(app, 0);
  app.setHidden(true); observer.emit(true);
  app.advance(10000); selected(app, 0);
  app.setHidden(false); app.advance(4999); selected(app, 0);
  app.advance(1); selected(app, 1);
  app.carousel.emit("pointerenter"); observer.emit(false); app.carousel.emit("pointerleave");
  app.advance(10000); selected(app, 1);
  observer.emit(true); app.advance(5000); selected(app, 2);
  observer.emit(false, 1); app.advance(10000); selected(app, 2);
  observer.emit(true, 0.2); app.advance(5000); selected(app, 0);
});

test("an initially off-screen carousel waits for the observer before starting playback", () => {
  const app = gallery(undefined, {offscreen: true});
  assert.equal(app.timers.size, 0);
  app.advance(10000); selected(app, 0);
  app.observers[0].emit(true); app.advance(5000); selected(app, 1);
});

test("reduced motion starts paused but explicit Play advances immediately", () => {
  const app = gallery(undefined, {reducedMotion: true}), playback = app.get("gallery-playback");
  assert.equal(app.timers.size, 0);
  assert.equal(playback.textContent, "Play");
  assert.equal(app.get("gallery-status").getAttribute("aria-live"), "polite");
  app.advance(10000); selected(app, 0);
  playback.emit("click"); app.advance(5000); selected(app, 1);
  assert.equal(app.container.scrolls.at(-1).behavior, "auto");
  assert.equal(app.container.dataset.instant, "true");
  app.advance(5000); selected(app, 2);
  assert.equal(app.container.scrolls.at(-1).behavior, "auto");
});

test("enabling reduced motion pauses default autoplay until the user chooses Play", () => {
  const app = gallery(); app.advance(4000); app.setReducedMotion(true);
  assert.equal(app.timers.size, 0);
  assert.equal(app.get("gallery-playback").textContent, "Play");
  app.advance(10000); selected(app, 0);
  app.get("gallery-playback").emit("click"); app.advance(5000); selected(app, 1);
  assert.equal(app.container.scrolls.at(-1).behavior, "auto");
});

test("optional observer and motion-listener APIs are not required for playback", () => {
  for (const options of [{noIntersectionObserver: true}, {noMatchMedia: true}, {noMediaEvents: true}]) {
    const app = gallery(undefined, options);
    app.advance(5000); selected(app, 1);
    app.get("gallery-playback").emit("click");
    assert.equal(app.timers.size, 0);
  }
});

test("a standalone gallery uses its container for playback interaction and visibility", () => {
  const app = gallery(undefined, {noCarousel: true});
  assert.equal(app.observers[0].targets[0], app.container);
  app.container.emit("pointerenter"); app.advance(10000); selected(app, 0);
  app.container.emit("pointerleave"); app.advance(5000); selected(app, 1);
});

test("remounting clears the previous timer, observer and listeners", () => {
  const app = gallery(), firstObserver = app.observers[0];
  app.advance(4000);
  const originalTimer = [...app.timers.keys()][0];
  app.remount([photo("replacement-first"), photo("replacement-second")]);
  selected(app, 0);
  assert.equal(firstObserver.disconnected, true);
  assert.equal(app.timers.has(originalTimer), false);
  assert.equal(app.timers.size, 1);
  assert.equal(app.globalListeners.filter(listener => listener.name === "visibilitychange").length, 1);
  assert.equal(app.carousel.listeners.get("pointerenter").length, 1);
  app.advance(1000); selected(app, 0);
  app.advance(4000); selected(app, 1);
  firstObserver.emit(false); assert.equal(app.timers.size, 1);
  app.remount([]);
  assert.equal(app.timers.size, 0);
  assert.equal(app.observers[1].disconnected, true);
  assert.equal(app.globalListeners.filter(listener => listener.name === "visibilitychange").length, 0);
  assert.equal(app.carousel.listeners.get("pointerenter").length, 0);
  assert.equal(app.get("gallery-playback").disabled, true);
  assert.equal(app.container.emit("keydown", {key: "ArrowRight"}).defaultPrevented, false);
  assert.equal(app.get("gallery-caption").hidden, true);
  assert.equal(app.get("gallery-previous").disabled, true);
  assert.equal(app.get("gallery-next").disabled, true);
  app.advance(10000); assert.equal(app.container.children.length, 0);
});
