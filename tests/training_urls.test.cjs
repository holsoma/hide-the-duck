"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {trainingUrl} = require("../app/site/training.js");
const report = "https://forge.coreweave.com/wandb/monkeyyey-singapore-institute-of-technology/hide-the-duck/reports/Hide-the-Duck-real-image-pilot-baseline--VmlldzoxODA3MTIzMg";

test("the configured CoreWeave project report and existing W&B reports are permitted", () => {
  assert.equal(trainingUrl(report, true), report);
  const sharedReport = `${report}?accessToken=public-report-share-token`;
  assert.equal(trainingUrl(sharedReport, true), sharedReport);
  const wandb = "https://wandb.ai/team/ducks/reports/Baseline--abc?view=embed";
  assert.equal(trainingUrl(wandb, true), wandb);
  const run = "https://wandb.ai/team/ducks/runs/abc";
  assert.equal(trainingUrl(run), run);
  assert.throws(() => trainingUrl(run, true));
  assert.throws(() => trainingUrl(report));
});

test("CoreWeave report previews reject other hosts, projects and routes", () => {
  for (const url of [
    report.replace("https:", "http:"),
    report.replace("forge.coreweave.com", "forge.coreweave.com.evil"),
    report.replace("forge.coreweave.com", "user:password@forge.coreweave.com"),
    report.replace("forge.coreweave.com", "forge.coreweave.com:8080"),
    report.replace("monkeyyey-singapore-institute-of-technology", "other-entity"),
    report.replace("/hide-the-duck/", "/other-project/"),
    report.replace("/reports/", "/runs/"),
    report + "/extra-path",
    "https://forge.coreweave.com/login",
    "https://example.com/reports/pilot",
    "javascript:alert(1)",
    report + " ",
  ]) assert.throws(() => trainingUrl(url, true), undefined, url);
});
