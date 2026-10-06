"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const path = require("node:path");
const core = require("../app/site/annotation-core.js");
function image(id = "1", changes = {}) {
  return { id: id.repeat(64), originalName: "IMG_0001.jpg", mime: "image/jpeg", width: 1000, height: 500,
    boxes: [[250, 150, 750, 350]], annotationStatus: "labelled", captureGroup: "kitchen-1", split: "train",
    condition: "unobscured", tags: [], annotator: "AL", notes: "", ...changes };
}
test("YOLO uses normalised centres and sizes, including image-edge boxes", () => {
  assert.equal(core.yoloLine([250, 150, 750, 350], 1000, 500), "0 0.500000 0.500000 0.500000 0.400000");
  assert.equal(core.yoloLine([0, 0, 1000, 500], 1000, 500), "0 0.500000 0.500000 1.000000 1.000000");
  assert.throws(() => core.yoloLine([100, 100, 100, 200], 1000, 500));
  assert.throws(() => core.yoloLine([0, 0, 1001, 500], 1000, 500));
});
test("completed positives export multiple ducks; only explicit negatives get empty files", () => {
  const positive = image("1", {boxes: [[0, 0, 100, 50], [500, 250, 800, 400]]});
  const negative = image("2", {boxes: [], annotationStatus: "negative", condition: "no-duck"});
  const unlabelled = image("3", {boxes: [], annotationStatus: "unlabelled"});
  const excluded = image("4", {annotationStatus: "excluded"});
  const output = core.prepareExport([positive, negative, unlabelled, excluded]);
  assert.equal(output.images.length, 2);
  assert.equal(output.files.find(file => file.name.endsWith("1111111111111111.txt")).text.trim().split("\n").length, 2);
  assert.equal(output.files.find(file => file.name.endsWith("2222222222222222.txt")).text, "");
  assert.equal(JSON.parse(output.files.find(file => file.name === "annotations.json").text).omitted.length, 2);
  assert.throws(() => core.prepareExport([unlabelled, excluded]));
});
test("same original filenames remain distinct and a group cannot leak between splits", () => {
  const first = image("1"), second = image("2", {captureGroup: "office-1", split: "val"});
  const output = core.prepareExport([first, second]);
  assert.notEqual(output.images[0].name, output.images[1].name);
  assert.equal(output.ready, true);
  assert.match(output.files.find(file => file.name === "data.yaml").text, /val: images\/val/);
  assert.throws(() => core.prepareExport([first, {...second, captureGroup: first.captureGroup}]), /more than one split/);
});
test("unassigned groups cannot produce a misleading training configuration", () => {
  const output = core.prepareExport([image("1", {captureGroup: ""})]);
  assert.equal(output.images[0].split, "unassigned");
  assert.equal(output.ready, false);
  assert.equal(output.files.some(file => file.name === "data.yaml"), false);
  assert.equal(output.files.some(file => file.name === "SPLITS_REQUIRED.txt"), true);
});
test("project restoration validates boxes, duplicate identities and negative status", () => {
  const project = core.project([image()]);
  assert.equal(core.validateProject(project)[0].reviewStatus, "pending");
  assert.throws(() => core.validateProject({...project, records: [project.records[0], project.records[0]]}));
  assert.throws(() => core.validateProject({...project, records: [{...project.records[0], boxes: [[-1, 0, 2, 2]]}]}));
  assert.throws(() => core.validateProject({...project, records: [{...project.records[0], annotationStatus: "negative"}]}));
  assert.throws(() => core.validateProject({...project, classes: {0: "duck", 1: "other"}}));
});
test("ZIP round-trips through Python's independent ZIP decoder with UTF-8 and empty labels", () => {
  const encoder = new TextEncoder();
  const bytes = Buffer.concat(core.zipParts([
    {name: "labels/train/duck.txt", data: encoder.encode("0 0.5 0.5 0.2 0.3\n")},
    {name: "labels/val/negative.txt", data: new Uint8Array()},
    {name: "notes/注釋.txt", data: encoder.encode("Reviewed by AL")},
  ]).map(part => Buffer.from(part)));
  const python = path.resolve(__dirname, process.platform === "win32" ? "../.venv/Scripts/python.exe" : "../.venv/bin/python");
  const result = spawnSync(python, ["-c", "import io,sys,zipfile,json; z=zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())); assert z.testzip() is None; print(json.dumps({n:z.read(n).decode('utf8') for n in z.namelist()}))"], {input: bytes});
  assert.equal(result.status, 0, result.stderr.toString());
  const decoded = JSON.parse(result.stdout.toString());
  assert.equal(decoded["labels/val/negative.txt"], "");
  assert.equal(decoded["notes/注釋.txt"], "Reviewed by AL");
  assert.equal(decoded["labels/train/duck.txt"], "0 0.5 0.5 0.2 0.3\n");
});
test("ZIP rejects traversal and duplicate paths instead of overwriting labels", () => {
  assert.throws(() => core.zipParts([{name: "../secret", data: new Uint8Array()}]));
  assert.throws(() => core.zipParts([{name: "a", data: new Uint8Array()}, {name: "a", data: new Uint8Array()}]));
});
