"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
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
test("automatic capture IDs avoid existing IDs with UUID and fallback generation", () => {
  const source = fs.readFileSync(path.resolve(__dirname, "../app/site/annotation-core.js"), "utf8");
  const uuid = "00000000-0000-4000-8000-000000000000";
  const sandbox = {module: {exports: {}}, crypto: {randomUUID: () => uuid}};
  vm.runInNewContext(source, sandbox);
  const generated = sandbox.module.exports;
  assert.equal(generated.makeCaptureGroupId(), `capture-${uuid}`);
  assert.equal(generated.makeCaptureGroupId([
    image("1", {captureGroup: `capture-${uuid}`}), image("2", {captureGroup: `capture-${uuid}-2`}),
  ]), `capture-${uuid}-3`);
  const fallbackSandbox = {module: {exports: {}}, Date: {now: () => 12345}, Math: {random: () => 0.25}};
  vm.runInNewContext(source, fallbackSandbox);
  const fallback = fallbackSandbox.module.exports;
  const first = fallback.makeCaptureGroupId();
  assert.match(first, /^capture-[a-z0-9]+-[a-z0-9]+$/);
  assert.notEqual(fallback.makeCaptureGroupId([image("1", {captureGroup: first})]), first);
});
test("one import can share an automatic group without changing named groups or split assignments", () => {
  const first = image("1", {captureGroup: "", split: "unassigned"});
  const second = image("2", {captureGroup: "   ", split: "unassigned"});
  const named = image("3", {captureGroup: "separate-scene", split: "val"});
  const records = [first, second, named], group = core.makeCaptureGroupId(records);
  assert.deepEqual(core.assignMissingCaptureGroup(records, group), [first, second]);
  assert.equal(first.captureGroup, group);
  assert.equal(second.captureGroup, group);
  assert.equal(named.captureGroup, "separate-scene");
  assert.equal(named.split, "val");
  assert.deepEqual(core.assignMissingCaptureGroup(records, core.makeCaptureGroupId(records)), []);
  const conflicting = [image("4", {captureGroup: "", split: "train"}), image("5", {captureGroup: "", split: "val"})];
  assert.throws(() => core.assignMissingCaptureGroup(conflicting, group), /more than one split/);
  assert.deepEqual(conflicting.map(record => record.captureGroup), ["", ""]);
});
test("old projects gain stable groups while retaining different saved splits and existing group names", () => {
  const records = [image("1", {captureGroup: ""}), image("2", {captureGroup: "  "}),
    image("3", {captureGroup: "", split: "val"}), image("4", {captureGroup: "old-test-scene", split: "test"}),
    image("5", {captureGroup: "", split: "unassigned"})];
  const splits = records.map(record => record.split);
  assert.deepEqual(core.ensureCaptureGroups(records), [records[0], records[1], records[2], records[4]]);
  records.filter(record => record !== records[3]).forEach(record => assert.match(record.captureGroup, /^capture-/));
  assert.equal(records[0].captureGroup, records[1].captureGroup);
  assert.notEqual(records[0].captureGroup, records[2].captureGroup);
  assert.notEqual(records[2].captureGroup, records[4].captureGroup);
  assert.equal(records[3].captureGroup, "old-test-scene");
  assert.deepEqual(records.map(record => record.split), splits);
  const restored = core.validateProject(core.project(records));
  const ids = restored.map(record => record.captureGroup);
  assert.deepEqual(core.ensureCaptureGroups(restored), []);
  assert.deepEqual(restored.map(record => record.captureGroup), ids);
  assert.equal(core.prepareExport(restored.slice(0, 4)).ready, true);
});
test("split selection works with automatic groups and keeps every related photograph together", () => {
  const first = image("1", {captureGroup: "", split: "unassigned"});
  const second = image("2", {captureGroup: "", split: "unassigned"});
  const separate = image("3", {captureGroup: "independent", split: "test"});
  const records = [first, second, separate];
  assert.deepEqual(core.setGroupSplit(records, first, "train"), [first, second]);
  const id = first.captureGroup;
  assert.match(id, /^capture-/);
  assert.equal(second.captureGroup, id);
  assert.equal(second.split, "train");
  assert.deepEqual(core.setGroupSplit(records, first, "val"), [first, second]);
  assert.equal(first.captureGroup, id);
  assert.equal(second.split, "val");
  assert.equal(separate.split, "test");
  assert.deepEqual(core.setGroupSplit(records, first, "val"), []);
  assert.throws(() => core.setGroupSplit(records, first, "invalid"), /valid dataset split/);
  assert.throws(() => core.setGroupSplit(records, image("4"), "train"), /loaded photograph/);
  assert.deepEqual(core.prepareExport(records).images.map(item => item.split), ["val", "val", "test"]);
});
test("bulk grouping inherits an existing split and respects destination members within the selection", () => {
  const train = image("1", {captureGroup: "train-scene"});
  const validation = image("2", {captureGroup: "validation-scene", split: "val"});
  const pending = image("3", {captureGroup: "validation-scene", split: "unassigned"});
  const untouched = image("4", {captureGroup: "independent", split: "test"});
  const records = [train, validation, pending, untouched];
  assert.deepEqual(core.assignCaptureGroup(records, [train, validation], "validation-scene"), [train, pending]);
  assert.deepEqual(records.slice(0, 3).map(record => record.split), ["val", "val", "val"]);
  assert.deepEqual(records.slice(0, 3).map(record => record.captureGroup), ["validation-scene", "validation-scene", "validation-scene"]);
  assert.equal(untouched.captureGroup, "independent");
  assert.equal(untouched.split, "test");
  assert.doesNotThrow(() => core.checkGroups(records));
});
test("new scene groups retain a single selected split and require reassignment when selections conflict", () => {
  const train = image("1"), pending = image("2", {captureGroup: "pending", split: "unassigned"});
  const validation = image("3", {captureGroup: "validation", split: "val"});
  const records = [train, pending, validation], firstGroup = core.makeCaptureGroupId(records);
  assert.deepEqual(core.assignCaptureGroup(records, [train, pending], firstGroup), [train, pending]);
  assert.equal(pending.split, "train");
  const combinedGroup = core.makeCaptureGroupId(records);
  core.assignCaptureGroup(records, [train, pending, validation], combinedGroup);
  assert.deepEqual(records.map(record => record.split), ["unassigned", "unassigned", "unassigned"]);
  assert.equal(new Set(records.map(record => record.captureGroup)).size, 1);
  assert.equal(core.prepareExport(records).ready, false);
  core.setGroupSplit(records, validation, "train");
  assert.deepEqual(records.map(record => record.split), ["train", "train", "train"]);
});
test("invalid grouping is rejected before any photograph changes", () => {
  const first = image("1"), second = image("2", {captureGroup: "destination", split: "val"});
  const third = image("3", {captureGroup: "destination", split: "test"}), records = [first, second, third];
  const before = JSON.stringify(core.project(records).records);
  assert.throws(() => core.assignCaptureGroup(records, [first], "destination"), /more than one split/);
  assert.throws(() => core.assignCaptureGroup(records, [image("4")], "new-scene"), /loaded photographs/);
  assert.throws(() => core.assignCaptureGroup(records, [first], "  "), /Choose a capture group/);
  assert.equal(JSON.stringify(core.project(records).records), before);
});
test("single-photo group changes preserve their split or inherit an existing destination split", () => {
  const first = image("1"), second = image("2", {captureGroup: "validation", split: "val"}), records = [first, second];
  assert.deepEqual(core.setCaptureGroup(records, first, ""), [first]);
  assert.match(first.captureGroup, /^capture-/);
  assert.equal(first.split, "train");
  assert.deepEqual(core.setCaptureGroup(records, first, "validation"), [first]);
  assert.equal(first.split, "val");
  assert.deepEqual(core.setCaptureGroup(records, first, "validation"), []);
});
test("one annotator applies to every loaded photo and survives project and YOLO exports", () => {
  const records = [image("1", {annotator: ""}), image("2", {annotator: "Other", captureGroup: "validation", split: "val"}),
    image("3", {annotator: "", annotationStatus: "excluded"})];
  assert.deepEqual(core.setAnnotator(records, "Amos"), records);
  assert.deepEqual(records.map(record => record.annotator), ["Amos", "Amos", "Amos"]);
  assert.deepEqual(core.setAnnotator(records, "Amos"), []);
  const restored = core.validateProject(core.project(records));
  assert.deepEqual(restored.map(record => record.annotator), ["Amos", "Amos", "Amos"]);
  const output = core.prepareExport(restored);
  const manifest = JSON.parse(output.files.find(file => file.name === "annotations.json").text);
  assert.deepEqual(manifest.records.map(record => record.annotator), ["Amos", "Amos"]);
  assert.deepEqual(core.setAnnotator(records, ""), records);
  assert.deepEqual(records.map(record => record.annotator), ["", "", ""]);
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
