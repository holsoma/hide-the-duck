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
const suggestedAt = "2026-10-22T08:00:00.000Z", acceptedAt = "2026-10-22T08:01:00.000Z";

test("primary categories and shot tracking round-trip without changing YOLO classes or legacy labels", () => {
  const record = image("1", {primaryCategory: "low-light", shotNumber: 3, collectionPlan: "first-cycle-real", tags: ["small-target"]});
  const restored = core.validateProject(core.project([record]));
  assert.equal(restored[0].primaryCategory, "low-light");
  assert.equal(restored[0].shotNumber, 3);
  const exported = core.prepareExport(restored);
  const manifest = JSON.parse(exported.files.find(file => file.name === "annotations.json").text);
  assert.deepEqual(manifest.classes, {0: "duck"});
  assert.equal(manifest.records[0].collectionPlan, "first-cycle-real");
  assert.deepEqual(manifest.records[0].tags, ["small-target"]);
  const old = core.project([image()]);
  for (const key of ["primaryCategory", "shotNumber", "collectionPlan"]) delete old.records[0][key];
  const legacy = core.validateProject(old)[0];
  assert.equal(legacy.primaryCategory, "unassigned");
  assert.equal(legacy.shotNumber, null);
  assert.equal(legacy.collectionPlan, "none");
  assert.deepEqual(legacy.boxes, old.records[0].boxes);
  for (const fields of [{primaryCategory: "unknown"}, {shotNumber: "3"}, {shotNumber: 9}, {collectionPlan: "synthetic"}]) {
    const bad = structuredClone(old); Object.assign(bad.records[0], fields);
    assert.throws(() => core.validateProject(bad), /Invalid photo/);
  }
  for (const fields of [{primaryCategory: "negative"}, {primaryCategory: "head-occluded"}, {primaryCategory: "multiple-ducks"}]) {
    assert.throws(() => core.prepareExport([image("2", fields)]));
  }
});

test("collection counts exclude older groups, drafts and exclusions and never count additional tags twice", () => {
  const records = [image("1", {split: "diagnostic", primaryCategory: "low-light", tags: ["small-target", "clutter"], collectionPlan: "first-cycle-real", shotNumber: 3}),
    image("2", {split: "diagnostic", collectionPlan: "first-cycle-real", annotationStatus: "unlabelled", primaryCategory: "ordinary", shotNumber: 1}),
    image("3", {split: "diagnostic", collectionPlan: "first-cycle-real", annotationStatus: "excluded", primaryCategory: "ordinary", shotNumber: 1}),
    image("4", {split: "diagnostic", captureGroup: "older", primaryCategory: "ordinary"})];
  const coverage = core.collectionCoverage(records, "diagnostic");
  assert.equal(coverage.images, 1);
  assert.equal(coverage.counts["low-light"], 1);
  assert.equal(coverage.counts["small-target"], 0);
  assert.equal(coverage.counts.ordinary, 0);
  assert.equal(coverage.groups.length, 1);
  assert.deepEqual(coverage.groups[0].slots.slice(0, 3).map(slot => slot.state), ["unfinished", "missing", "finished"]);
  records[2].annotationStatus = "labelled";
  assert.equal(core.groupCoverage(records, records[0].captureGroup).slots[0].state, "duplicate");
  records[0].primaryCategory = "small-target";
  assert.equal(core.groupCoverage(records, records[0].captureGroup).slots[2].state, "check category/boxes");
  assert.equal(core.shotRecipe("train").length, 8);
  assert.equal(core.shotRecipe("val").length, 8);
  assert.equal(core.shotRecipe("test").length, 5);
});

test("regrouping inherits collection tracking and mixed plans cannot be restored", () => {
  const first = image("1", {captureGroup: "new", collectionPlan: "first-cycle-real"});
  const second = image("2", {captureGroup: "older"});
  core.assignCaptureGroup([first, second], [second], "new");
  assert.equal(second.collectionPlan, "first-cycle-real");
  core.setCollectionPlan([first, second], first, "none");
  assert.equal(second.collectionPlan, "none");
  second.collectionPlan = "first-cycle-real";
  assert.throws(() => core.validateProject(core.project([first, second])), /different collection plans/);
});

test("diagnostic roles and new scene tags survive backups without entering training paths", () => {
  const diagnostic = image("3", {captureGroup: "diagnostic-1", split: "diagnostic",
    tags: ["low-light", "head-occluded", "body-occluded", "multiple-ducks", "ordinary"]});
  const restored = core.validateProject(core.project([diagnostic]));
  assert.equal(restored[0].split, "diagnostic");
  assert.deepEqual(restored[0].tags, diagnostic.tags);
  const diagnosticOnly = core.prepareExport(restored);
  assert.equal(diagnosticOnly.ready, false);
  assert.equal(diagnosticOnly.files.some(file => file.name === "data.yaml"), false);
  assert.match(diagnosticOnly.images[0].name, /^images\/diagnostic\//);
  const mixed = core.prepareExport([image(), image("2", {captureGroup: "val-1", split: "val"}), diagnostic]);
  const yaml = mixed.files.find(file => file.name === "data.yaml").text;
  assert.match(yaml, /^train: images\/train$/m);
  assert.match(yaml, /^val: images\/val$/m);
  assert.match(yaml, /^diagnostic: images\/diagnostic$/m);
  assert.throws(() => core.validateProject(core.project([diagnostic,
    image("4", {captureGroup: "diagnostic-1", split: "train"})])), /more than one split/);
});
function prediction(changes = {}) {
  return {checkpoint: "baseline-20261006.pt", version: `sha256:${"a".repeat(64)}`,
    settings: {confidence: 0.1, iou: 0.7, image_size: 640}, input_sha256: "1".repeat(64),
    image_width: 1000, image_height: 500,
    boxes: [{label: "duck", confidence: 0.15, x_min: 10.5, y_min: 20.9, x_max: 30.1, y_max: 40.2},
      {label: "duck", confidence: 0.92, x_min: 500, y_min: 100, x_max: 700, y_max: 200}], ...changes};
}

test("model suggestions retain multiple ducks, low confidence and provenance without changing labels", () => {
  const record = image(), before = JSON.stringify(record);
  const assistance = core.createModelAssistance(record, prediction(), suggestedAt);
  assert.equal(JSON.stringify(record), before);
  assert.deepEqual(assistance, {checkpoint: "baseline-20261006.pt", version: `sha256:${"a".repeat(64)}`,
    confidence: 0.1, iou: 0.7, imageSize: 640, suggestedAt,
    proposals: [{box: [10, 20, 31, 41], confidence: 0.15}, {box: [500, 100, 700, 200], confidence: 0.92}],
    acceptedIndices: [], acceptedAt: null});
  assert.equal(Object.hasOwn(core.imageMetadata(record), "modelAssistance"), false);
});

test("suggestions must match the photograph bytes and oriented dimensions", () => {
  for (const change of [{input_sha256: "2".repeat(64)}, {input_sha256: undefined},
    {image_width: 999}, {image_height: 1000}, {image_width: "1000"}]) {
    assert.throws(() => core.createModelAssistance(image(), prediction(change), suggestedAt), /bytes and dimensions/);
  }
  assert.throws(() => core.createModelAssistance(image("x"), prediction(), suggestedAt), /bytes and dimensions/);
});

test("malformed model metadata, classes and coordinates cannot become annotation suggestions", () => {
  const base = prediction(), box = base.boxes[0];
  const invalid = [{checkpoint: "outputs/best.pt"}, {checkpoint: "C:\\models\\best.pt"},
    {checkpoint: "x".repeat(121)}, {checkpoint: ""}, {version: "a".repeat(64)},
    {settings: {...base.settings, confidence: NaN}}, {settings: {...base.settings, iou: 1.1}},
    {settings: {...base.settings, image_size: 31}}, {settings: {...base.settings, image_size: 4097}},
    {settings: {...base.settings, image_size: 640.5}}, {boxes: new Array(1)},
    {boxes: Array.from({length: 101}, () => box)},
    ...[{label: "bird"}, {label: undefined}, {class_id: 1}, {class: "duck"}, {class_index: 0.5},
      {x_min: -1}, {x_max: 1001}, {y_max: Infinity}, {x_max: box.x_min}, {confidence: -0.1},
      {confidence: "0.5"}].map(change => ({boxes: [{...box, ...change}]}))];
  invalid.forEach(change => assert.throws(() => core.createModelAssistance(image(), prediction(change), suggestedAt)));
  for (const date of ["yesterday", "2026-02-30T12:00:00Z", "2026-10-22T24:00:00Z", null]) {
    assert.throws(() => core.createModelAssistance(image(), base, date));
  }
  assert.doesNotThrow(() => core.createModelAssistance(image(), prediction({boxes: [{...box, class_id: 0}]}), "2026-10-22T16:00:00+08:00"));
});

test("accepting selected suggestions preserves manual boxes and requires completion and review again", () => {
  const record = image("1", {reviewStatus: "approved"}), manual = record.boxes[0].slice();
  const assistance = core.createModelAssistance(record, prediction(), suggestedAt);
  const saved = core.acceptModelSuggestions(record, assistance, [1], acceptedAt);
  assert.deepEqual(record.boxes, [manual, [500, 100, 700, 200]]);
  assert.equal(record.annotationStatus, "unlabelled");
  assert.equal(record.reviewStatus, "pending");
  assert.deepEqual(saved.acceptedIndices, [1]);
  assert.equal(saved.acceptedAt, acceptedAt);
  assert.equal(record.modelAssistance[0], saved);
  assert.deepEqual(assistance.acceptedIndices, []);
  assert.equal(assistance.acceptedAt, null);
  assert.throws(() => core.prepareExport([record]), /Finish at least one image/);
});

test("accepting duck suggestions clears a previous no-duck decision and skips exact duplicates", () => {
  const negative = image("1", {boxes: [], condition: "no-duck", annotationStatus: "negative"});
  const base = prediction(), duplicate = {...base.boxes[0]};
  const assistance = core.createModelAssistance(negative, {...base, boxes: [duplicate, duplicate]}, suggestedAt);
  core.acceptModelSuggestions(negative, assistance, [0, 1], acceptedAt);
  assert.deepEqual(negative.boxes, [[10, 20, 31, 41]]);
  assert.equal(negative.condition, "unassigned");
  assert.equal(negative.annotationStatus, "unlabelled");
  core.acceptModelSuggestions(negative, assistance, [0], acceptedAt);
  assert.deepEqual(negative.boxes, [[10, 20, 31, 41]]);
  assert.equal(negative.modelAssistance.length, 2);
});

test("zero detections and declined boxes never mark a photograph as a completed negative", () => {
  const record = image("1", {boxes: [], annotationStatus: "unlabelled", condition: "unassigned"});
  const empty = core.createModelAssistance(record, prediction({boxes: []}), suggestedAt);
  assert.deepEqual(empty.proposals, []);
  assert.equal(Object.hasOwn(record, "modelAssistance"), false);
  core.acceptModelSuggestions(record, empty, [], acceptedAt);
  assert.deepEqual(record.boxes, []);
  assert.equal(record.annotationStatus, "unlabelled");
  assert.equal(record.condition, "unassigned");
  assert.equal(record.modelAssistance[0].acceptedAt, acceptedAt);
  const declined = core.createModelAssistance(record, prediction(), suggestedAt);
  core.acceptModelSuggestions(record, declined, [], acceptedAt);
  assert.deepEqual(record.boxes, []);
  assert.equal(record.annotationStatus, "unlabelled");
  assert.throws(() => core.prepareExport([record]), /Finish at least one image/);
});

test("invalid selections and box limits fail before changing any annotation or history", () => {
  const record = image(), assistance = core.createModelAssistance(record, prediction(), suggestedAt);
  const before = JSON.stringify(record);
  for (const indices of [[0, 0], [-1], [2], [0.5], ["0"], new Array(1), null]) {
    assert.throws(() => core.acceptModelSuggestions(record, assistance, indices, acceptedAt));
    assert.equal(JSON.stringify(record), before);
  }
  assert.throws(() => core.acceptModelSuggestions(record, assistance, [0], "invalid"));
  const full = image("1", {boxes: Array.from({length: 100}, (_, index) => [index, 0, index + 1, 1])});
  const fullBefore = JSON.stringify(full);
  assert.throws(() => core.acceptModelSuggestions(full, assistance, [0], acceptedAt), /exceed 100 boxes/);
  assert.equal(JSON.stringify(full), fullBefore);
});

test("optional model history survives project restoration and YOLO export without sharing mutable arrays", () => {
  const legacy = image("2", {captureGroup: "validation", split: "val"}), assisted = image();
  const assistance = core.createModelAssistance(assisted, prediction(), suggestedAt);
  core.acceptModelSuggestions(assisted, assistance, [0, 1], acceptedAt);
  assisted.annotationStatus = "labelled";
  const saved = core.project([assisted, legacy]);
  assert.equal(Object.hasOwn(saved.records[1], "modelAssistance"), false);
  assert.deepEqual(saved.records[0].modelAssistance, assisted.modelAssistance);
  const restored = core.validateProject(saved);
  assert.deepEqual(restored[0].modelAssistance, assisted.modelAssistance);
  assert.equal(Object.hasOwn(restored[1], "modelAssistance"), false);
  const exported = JSON.parse(core.prepareExport(restored).files.find(file => file.name === "annotations.json").text);
  assert.deepEqual(exported.records[0].modelAssistance, assisted.modelAssistance);
  assert.equal(Object.hasOwn(exported.records[1], "modelAssistance"), false);
  restored[0].modelAssistance[0].proposals[0].box[0] = 99;
  restored[0].modelAssistance[0].acceptedIndices.push(0);
  assert.equal(assisted.modelAssistance[0].proposals[0].box[0], 10);
  assert.deepEqual(assisted.modelAssistance[0].acceptedIndices, [0, 1]);
});

test("restoration rejects malformed assistance histories instead of dropping provenance", () => {
  const record = image(), entry = core.createModelAssistance(record, prediction(), suggestedAt);
  const saved = core.project([record]);
  const invalidEntries = [{...entry, checkpoint: "../secret.pt"}, {...entry, version: "sha256:invalid"},
    {...entry, acceptedIndices: [0], acceptedAt: null}, {...entry, acceptedIndices: [0, 0], acceptedAt},
    {...entry, acceptedIndices: [2], acceptedAt}, {...entry, suggestedAt: "2026-02-30T00:00:00Z"},
    {...entry, proposals: [{box: [0, 0, 1001, 1], confidence: 0.9}]},
    {...entry, proposals: [{box: [0, 0, 1, 1], confidence: null}]}, {...entry, unexpected: "data"}];
  const invalidHistories = [null, {}, new Array(1), Array.from({length: 101}, () => entry), ...invalidEntries.map(value => [value])];
  invalidHistories.forEach(modelAssistance => {
    const corrupt = {...saved, records: [{...saved.records[0], modelAssistance}]};
    assert.throws(() => core.validateProject(corrupt), /model assistance history is invalid/);
  });
  assert.deepEqual(core.validateProject({...saved, records: [{...saved.records[0], modelAssistance: []}]})[0].modelAssistance, []);
});

test("model audit history retains its latest 100 entries", () => {
  const record = image(), assistance = core.createModelAssistance(record, prediction({boxes: []}), suggestedAt);
  record.modelAssistance = Array.from({length: 100}, (_, index) => ({...assistance,
    suggestedAt: `2026-10-22T06:${String(Math.floor(index / 60)).padStart(2, "0")}:${String(index % 60).padStart(2, "0")}.000Z`}));
  const previousSecond = record.modelAssistance[1].suggestedAt;
  core.acceptModelSuggestions(record, assistance, [], acceptedAt);
  assert.equal(record.modelAssistance.length, 100);
  assert.equal(record.modelAssistance[0].suggestedAt, previousSecond);
  assert.equal(record.modelAssistance[99].suggestedAt, suggestedAt);
});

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
  const python = process.env.PYTHON || path.resolve(__dirname, process.platform === "win32" ? "../.venv/Scripts/python.exe" : "../.venv/bin/python");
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
