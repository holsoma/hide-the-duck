"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const script = fs.readFileSync(path.join(__dirname, "../app/site/training.js"), "utf8");
const configuredReport = "https://wandb.ai/team/ducks/reports/Configured--abc?view=embed";
const previewReport = "https://wandb.ai/team/ducks/reports/Preview--def?view=embed";
const settle = () => new Promise(resolve => setImmediate(resolve));

function trainingPage() {
  const elements = new Map();
  const get = id => {
    if (!elements.has(id)) elements.set(id, {
      src: "", href: "", hidden: true, textContent: "", value: "", listeners: {},
      addEventListener(name, callback) { this.listeners[name] = callback; },
    });
    return elements.get(id);
  };
  let resolveSummary;
  vm.runInNewContext(script, {
    document: {getElementById: get}, URL,
    fetch(url, options) {
      assert.equal(url, "assets/training/summary.json");
      assert.equal(options.cache, "no-cache");
      return new Promise(resolve => { resolveSummary = resolve; });
    },
  }, {filename: "training.js"});
  return {
    get,
    preview(value) {
      get("training-report-url").value = value;
      let prevented = false;
      get("training-report-form").listeners.submit({preventDefault() { prevented = true; }});
      assert.equal(prevented, true);
    },
    async loadSummary() {
      resolveSummary({ok: true, json: async () => ({
        schema_version: 1, status: "awaiting_export", report_embed_url: configuredReport,
      })});
      await settle();
    },
  };
}

test("a delayed saved summary does not replace a successful user report preview", async () => {
  const app = trainingPage();
  app.preview(previewReport);
  assert.equal(app.get("training-frame").src, previewReport);
  await app.loadSummary();
  assert.equal(app.get("training-frame").src, previewReport);
  assert.equal(app.get("training-report-link").href, previewReport);
  assert.equal(app.get("training-report").hidden, false);
  assert.match(app.get("training-report-message").textContent, /Report preview opened/);
  assert.doesNotMatch(app.get("training-status").textContent, /Loading/);
});

test("a rejected user report URL does not suppress the saved report", async () => {
  const app = trainingPage();
  app.preview("https://example.com/unapproved-report");
  assert.match(app.get("training-report-message").textContent, /Use an HTTPS report URL/);
  assert.equal(app.get("training-frame").src, "");
  await app.loadSummary();
  assert.equal(app.get("training-frame").src, configuredReport);
  assert.equal(app.get("training-report-link").href, configuredReport);
  assert.equal(app.get("training-report").hidden, false);
});

test("the saved report loads normally and can then be replaced by a user preview", async () => {
  const app = trainingPage();
  await app.loadSummary();
  assert.equal(app.get("training-frame").src, configuredReport);
  app.preview(previewReport);
  assert.equal(app.get("training-frame").src, previewReport);
  assert.equal(app.get("training-report-link").href, previewReport);
});
