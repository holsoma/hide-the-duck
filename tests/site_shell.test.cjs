"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const site = path.resolve(__dirname, "../app/site");
const script = fs.readFileSync(path.join(site, "site-shell.js"), "utf8");
const pages = ["index.html", "annotator.html", "detector.html", "collection-plan.html", "diagnostic.html"];

class Element {
  constructor(attributes = {}) {
    this.attributes = attributes; this.children = []; this.listeners = new Map();
    this.classes = new Set();
    this.classList = {toggle: (name, present) => { if (present) this.classes.add(name); else this.classes.delete(name); }};
  }
  getAttribute(name) { return this.attributes[name] ?? null; }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  addEventListener(name, callback) {
    if (!this.listeners.has(name)) this.listeners.set(name, []);
    this.listeners.get(name).push(callback);
  }
  dispatch(name, event = {}) { for (const callback of this.listeners.get(name) || []) callback(event); }
  contains(target) { return this === target || this.children.some(child => child.contains(target)); }
  querySelectorAll(selector) { assert.equal(selector, "a"); return this.children; }
}
const attributes = tag => Object.fromEntries([...tag.matchAll(/([\w-]+)="([^"]*)"/g)].map(match => [match[1], match[2]]));

// The real shared script runs against the header shipped by each page.
function shell(page, local = new Map(), unavailable = false) {
  const html = fs.readFileSync(path.join(site, page), "utf8");
  const header = /<header\b[\s\S]*?<\/header>/.exec(html)[0];
  const themeTag = /<button\b[^>]*id="theme-toggle"[^>]*>([\s\S]*?)<\/button>/.exec(header);
  const toggle = new Element(attributes(themeTag[0]));
  toggle.children = [...themeTag[1].matchAll(/<svg\b[^>]*>/g)].map(match => new Element(attributes(match[0])));
  const menu = new Element(attributes(/<button\b[^>]*id="nav-menu"[^>]*>/.exec(header)[0]));
  const navigation = new Element();
  const navContents = /<nav\b[^>]*id="navigation"[^>]*>([\s\S]*?)<\/nav>/.exec(header)[1];
  navigation.children = [...navContents.matchAll(/<a\b[^>]*>/g)].map(match => new Element(attributes(match[0])));
  const docEvents = new Element(), windowEvents = new Element(), media = new Element(), meta = {content: ""};
  const document = {
    documentElement: {dataset: {theme: "dark"}}, activeElement: null,
    getElementById: id => ({"theme-toggle": toggle, "nav-menu": menu, navigation})[id],
    querySelector: selector => { assert.equal(selector, 'meta[name="theme-color"]'); return meta; },
    addEventListener: (name, callback) => docEvents.addEventListener(name, callback),
  };
  menu.focus = () => { document.activeElement = menu; };
  const sandbox = {
    document,
    window: {addEventListener: (name, callback) => windowEvents.addEventListener(name, callback), matchMedia: () => media},
    localStorage: {
      getItem: key => { if (unavailable) throw new Error("Storage disabled"); return local.get(key) || null; },
      setItem: (key, value) => { if (unavailable) throw new Error("Storage disabled"); local.set(key, value); },
    },
  };
  vm.runInNewContext(script, sandbox, {filename: "site-shell.js"});
  return {
    toggle, menu, navigation, document, meta, header, html, media, local,
    click(element) { element.dispatch("click", {target: element}); docEvents.dispatch("click", {target: element}); },
    outside() { docEvents.dispatch("click", {target: new Element()}); },
    key(key) {
      let prevented = false;
      docEvents.dispatch("keydown", {key, preventDefault() { prevented = true; }});
      return prevented;
    },
    storage(value) { windowEvents.dispatch("storage", {key: "hide-duck-theme", newValue: value}); },
  };
}

test("the icon theme control preserves its images and carries a preference across pages", () => {
  const local = new Map([["hide-duck-theme", JSON.stringify("light")]]);
  const home = shell("index.html", local), icons = home.toggle.children.slice();
  assert.equal(home.document.documentElement.dataset.theme, "light");
  assert.equal(home.toggle.getAttribute("aria-label"), "Switch to dark mode");
  assert.equal(home.toggle.children.length, 2);
  home.click(home.toggle);
  assert.equal(home.document.documentElement.dataset.theme, "dark");
  assert.deepEqual(home.toggle.children, icons);
  assert.equal(home.toggle.getAttribute("title"), "Switch to light mode");
  for (const page of pages.slice(1)) {
    const next = shell(page, local);
    assert.equal(next.document.documentElement.dataset.theme, "dark");
    next.click(next.toggle);
    assert.equal(next.document.documentElement.dataset.theme, "light");
    next.click(next.toggle);
  }
});

test("theme changes still work without storage and another tab can update the displayed theme", () => {
  const app = shell("detector.html", new Map(), true);
  app.click(app.toggle);
  assert.equal(app.document.documentElement.dataset.theme, "light");
  app.storage(JSON.stringify("dark"));
  assert.equal(app.document.documentElement.dataset.theme, "dark");
  assert.equal(app.meta.content, "#13221c");
});

test("menus close on Escape, outside clicks, links and desktop resizing without trapping Tab", () => {
  for (const page of pages) {
    const app = shell(page);
    app.click(app.menu);
    assert.equal(app.menu.getAttribute("aria-expanded"), "true");
    assert.ok(app.navigation.classes.has("is-open"));
    assert.equal(app.key("Tab"), false);
    assert.equal(app.key("Escape"), true);
    assert.equal(app.document.activeElement, app.menu);
    assert.equal(app.menu.getAttribute("aria-expanded"), "false");
    app.click(app.menu); app.outside();
    assert.equal(app.navigation.classes.has("is-open"), false);
    app.click(app.menu); app.click(app.navigation.children[0]);
    assert.equal(app.menu.getAttribute("aria-expanded"), "false");
    app.click(app.menu); app.media.dispatch("change", {matches: true});
    assert.equal(app.menu.getAttribute("aria-expanded"), "false");
  }
});

test("page navigation starts at Workflow and keeps page sections out of the global navigation", () => {
  for (const page of pages) {
    const app = shell(page), base = `https://holsoma.github.io/hide-the-duck/${page}`;
    const links = app.navigation.children.map(link => link.attributes);
    const current = links.filter(link => link["aria-current"] === "page");
    assert.equal(current.length, 1);
    assert.equal(current[0].href, page);
    assert.equal(links[0].href, "index.html", "Workflow is the first page destination");
    assert.equal(links[1].href, "collection-plan.html");
    assert.ok(links.every(link => !link.href.includes("#")), "Global navigation contains pages, not page sections");
    for (const tool of ["annotator.html", "detector.html"]) {
      const link = links.find(link => link.href === tool);
      assert.equal(link.target, undefined);
      assert.equal(new URL(link.href, base).pathname, `/hide-the-duck/${tool}`);
    }
    assert.match(app.header, /class="nav-sections"/);
    const toolGroup = app.header.match(/<div class="nav-tools">([\s\S]*?)<\/div>/)?.[1];
    assert.ok(toolGroup, "Tool links must retain their navigation group");
    assert.match(toolGroup, /href="annotator\.html"/);
    assert.match(toolGroup, /href="detector\.html"/);
    assert.match(app.header, /aria-label="View repository on GitHub"/);
    assert.equal((app.header.match(/class="page-arrow"/g) || []).length, 2);
    assert.match(app.html, /<script src="site-shell\.js" defer>/);
    const styles = [...app.html.matchAll(/<link rel="stylesheet" href="([^"]+)"/g)].map(match => match[1]);
    assert.equal(styles.at(-1), "nav.css");
  }
  const home = shell("index.html");
  const contents = home.html.match(/<nav class="workflow-contents wrap"[\s\S]*?<\/nav>/)?.[0];
  assert.ok(contents, "Workflow exposes its own section navigation");
  assert.match(contents, /aria-label="On this page"/);
  assert.match(contents, /href="#training-gallery">Gallery/);
  assert.match(contents, /href="#journal">Experiments/);
});
