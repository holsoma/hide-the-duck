/* Shared annotation validation and a dependency-free, uncompressed ZIP writer. */
(function (root, factory) {
  "use strict";
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.DuckAnnotation = api;
})(typeof globalThis === "object" ? globalThis : this, function () {
  "use strict";
  const splits = ["unassigned", "train", "diagnostic", "val", "test"];
  const statuses = ["unlabelled", "labelled", "negative", "excluded"];
  const conditions = ["unassigned", "unobscured", "partial-occlusion", "heavy-occlusion", "no-duck"];
  const tags = ["clutter", "small-target", "unusual-viewpoint", "distractors",
    "ordinary", "low-light", "head-occluded", "body-occluded", "multiple-ducks"];
  const categories = { unassigned: "Not assigned", ordinary: "Ordinary", "low-light": "Low lighting",
    "head-occluded": "Head obscured", "body-occluded": "Body obscured", "small-target": "Small target",
    clutter: "Clutter", "multiple-ducks": "Multiple ducks", negative: "Negative (no duck)" };
  const collectionTargets = {
    train: { groups: 15, images: 120, ordinary: 60, "low-light": 15, "head-occluded": 8, "body-occluded": 7, "small-target": 10, "clutter/multiple-ducks": 5, negative: 15 },
    diagnostic: { groups: 10, images: 80, ordinary: 20, "low-light": 10, "head-occluded": 10, "body-occluded": 10, "small-target": 10, clutter: 5, "multiple-ducks": 5, negative: 10 },
    val: { groups: 5, images: 40, ordinary: 10, "low-light": 5, "head-occluded": 5, "body-occluded": 5, "small-target": 5, clutter: 3, "multiple-ducks": 2, negative: 5 },
    test: { groups: 20, images: 100, ordinary: 20, "low-light": 15, "head-occluded": 15, "body-occluded": 10, "small-target": 10, clutter: 5, "multiple-ducks": 5, negative: 20 },
  };
  function collectionMetadata(record) {
    const primaryCategory = record.primaryCategory === undefined ? "unassigned" : record.primaryCategory;
    const shotNumber = record.shotNumber === undefined ? null : record.shotNumber;
    const collectionPlan = record.collectionPlan === undefined ? "none" : record.collectionPlan;
    if (!Object.hasOwn(categories, primaryCategory) || typeof primaryCategory !== "string"
      || !(shotNumber === null || Number.isInteger(shotNumber) && shotNumber >= 1 && shotNumber <= 8)
      || !["none", "first-cycle-real"].includes(collectionPlan)) {
      throw new Error("Invalid photo category, shot number or collection plan.");
    }
    return { primaryCategory, shotNumber, collectionPlan };
  }
  function categoryIssue(record) {
    const category = record.primaryCategory || "unassigned";
    if (category === "unassigned") return ""; // Older labels remain usable without guessed categories.
    if (category === "negative" && record.boxes.length) return "A negative photo cannot contain duck boxes.";
    if (record.annotationStatus === "negative" && category !== "negative") return "A no-duck photo needs the Negative category.";
    if (record.annotationStatus !== "labelled") return "";
    if (category === "negative") return "Use Mark no duck to confirm a negative photo.";
    if (category === "ordinary" && record.condition !== "unobscured") return "An ordinary photo must be unobscured.";
    if (["head-occluded", "body-occluded"].includes(category) && !["partial-occlusion", "heavy-occlusion"].includes(record.condition)) return "An obscured category needs partial or heavy occlusion.";
    if (category === "multiple-ducks" && record.boxes.length < 2) return "A multiple-duck photo needs at least two duck boxes.";
    return "";
  }
  function shotRecipe(split) {
    const slot = (label, ...allowed) => ({label, allowed});
    if (split === "train") return [1, 2, 3, 4].map(() => slot("Ordinary", "ordinary")).concat([
      slot("Low lighting", "low-light"), slot("Head or body obscured", "head-occluded", "body-occluded"),
      slot("Small target, clutter or multiple ducks", "small-target", "clutter", "multiple-ducks"), slot("Negative", "negative")]);
    if (split === "diagnostic" || split === "val") return [slot("Ordinary clear view", "ordinary"),
      slot("Ordinary other viewpoint", "ordinary"), slot("Low lighting", "low-light"), slot("Head obscured", "head-occluded"),
      slot("Body obscured", "body-occluded"), slot("Small target", "small-target"), slot("Clutter or exactly two ducks", "clutter", "multiple-ducks"), slot("Negative with distractors", "negative")];
    if (split === "test") return [slot("Ordinary", "ordinary"), slot("Negative", "negative"), ...[3, 4, 5].map(() =>
      slot("Challenging photo", "low-light", "head-occluded", "body-occluded", "small-target", "clutter", "multiple-ducks"))];
    return [];
  }
  function groupCoverage(records, group) {
    const members = records.filter(record => record.captureGroup.trim() === group.trim());
    const split = members.find(record => record.split !== "unassigned")?.split || "unassigned";
    const tracked = members.some(record => record.collectionPlan === "first-cycle-real");
    const usable = members.filter(record => record.annotationStatus !== "excluded");
    const slots = shotRecipe(split).map((shot, index) => {
      const matches = usable.filter(record => record.shotNumber === index + 1);
      const record = matches[0];
      const state = !matches.length ? "missing" : matches.length > 1 ? "duplicate"
        : !shot.allowed.includes(record.primaryCategory) || categoryIssue(record)
          || (record.primaryCategory === "multiple-ducks" && record.boxes.length !== 2 && ["diagnostic", "val"].includes(split))
          || (split === "test" && index >= 2 && usable.some(other => other !== record && other.shotNumber >= 3 && other.shotNumber <= 5 && other.primaryCategory === record.primaryCategory)) ? "check category/boxes"
          : !["labelled", "negative"].includes(record.annotationStatus) ? "unfinished" : "finished";
      return {number: index + 1, ...shot, state};
    });
    return {group, split, tracked, slots,
      unnumbered: usable.filter(record => !record.shotNumber).length,
      outOfRange: usable.filter(record => record.shotNumber > slots.length).length};
  }
  function collectionCoverage(records, split) {
    const members = records.filter(record => record.split === split && record.collectionPlan === "first-cycle-real");
    const finished = members.filter(record => ["labelled", "negative"].includes(record.annotationStatus) && !categoryIssue(record));
    const counts = Object.fromEntries(Object.keys(categories).map(category => [category, finished.filter(record => (record.primaryCategory || "unassigned") === category).length]));
    counts["clutter/multiple-ducks"] = counts.clutter + counts["multiple-ducks"];
    return { counts, images: finished.length, groups: [...new Set(members.map(record => record.captureGroup.trim()).filter(Boolean))].map(group => groupCoverage(members, group)) };
  }
  function setCollectionPlan(records, record, plan) {
    if (!records.includes(record) || !["none", "first-cycle-real"].includes(plan)) throw new Error("Choose a loaded capture group and collection plan.");
    const changed = records.filter(other => other.captureGroup.trim() === record.captureGroup.trim());
    changed.forEach(other => { other.collectionPlan = plan; });
    return changed;
  }
  function validBox(box, width, height) {
    return Array.isArray(box) && box.length === 4 && box.every(Number.isInteger)
      && box[0] >= 0 && box[1] >= 0 && box[2] <= width && box[3] <= height
      && box[2] > box[0] && box[3] > box[1];
  }
  function yoloLine(box, width, height) {
    if (!validBox(box, width, height)) throw new Error("A box is outside the image or has no area.");
    return "0 " + [(box[0] + box[2]) / (2 * width), (box[1] + box[3]) / (2 * height),
      (box[2] - box[0]) / width, (box[3] - box[1]) / height].map(value => value.toFixed(6)).join(" ");
  }
  function unitInterval(value) {
    return typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 1;
  }
  function validTimestamp(value) {
    if (typeof value !== "string") return false;
    const parts = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,3})?(?:Z|([+-])(\d{2}):(\d{2}))$/.exec(value);
    if (!parts || !Number.isFinite(Date.parse(value))) return false;
    const [, year, month, day, hour, minute, second, , offsetHour = "0", offsetMinute = "0"] = parts;
    const monthNumber = Number(month), dayNumber = Number(day), yearNumber = Number(year);
    const leap = yearNumber % 4 === 0 && (yearNumber % 100 !== 0 || yearNumber % 400 === 0);
    const days = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
    return monthNumber >= 1 && monthNumber <= 12 && dayNumber >= 1 && dayNumber <= days[monthNumber - 1]
      && Number(hour) <= 23 && Number(minute) <= 59 && Number(second) <= 59
      && Number(offsetHour) <= 23 && Number(offsetMinute) <= 59;
  }
  function validCheckpoint(value) {
    return typeof value === "string" && value.length > 0 && value.length <= 120 && value.trim() === value
      && value !== "." && value !== ".." && !/[<>:"/\\|?*\x00-\x1f]/.test(value);
  }
  function validImageIdentity(record) {
    return record && typeof record.id === "string" && /^[a-f0-9]{64}$/.test(record.id)
      && Number.isInteger(record.width) && Number.isInteger(record.height)
      && record.width > 0 && record.height > 0 && record.width * record.height <= 24000000;
  }
  function validateModelAssistance(record, entry) {
    const fields = ["checkpoint", "version", "confidence", "iou", "imageSize", "suggestedAt", "proposals", "acceptedIndices", "acceptedAt"];
    if (!entry || typeof entry !== "object" || Array.isArray(entry)
      || Object.keys(entry).some(key => !fields.includes(key)) || fields.some(key => !Object.hasOwn(entry, key))
      || !validCheckpoint(entry.checkpoint) || !/^sha256:[a-f0-9]{64}$/.test(entry.version)
      || !unitInterval(entry.confidence) || !unitInterval(entry.iou)
      || !Number.isInteger(entry.imageSize) || entry.imageSize < 32 || entry.imageSize > 4096
      || !validTimestamp(entry.suggestedAt) || !Array.isArray(entry.proposals) || entry.proposals.length > 100
      || !Array.from(entry.proposals).every(proposal => proposal && typeof proposal === "object" && !Array.isArray(proposal)
        && Object.keys(proposal).length === 2 && Object.hasOwn(proposal, "box") && Object.hasOwn(proposal, "confidence")
        && validBox(proposal.box, record.width, record.height) && unitInterval(proposal.confidence))
      || !Array.isArray(entry.acceptedIndices) || new Set(entry.acceptedIndices).size !== entry.acceptedIndices.length
      || !Array.from(entry.acceptedIndices).every(index => Number.isInteger(index) && index >= 0 && index < entry.proposals.length)
      || !(entry.acceptedAt === null || validTimestamp(entry.acceptedAt))
      || (entry.acceptedAt === null && entry.acceptedIndices.length)) {
      throw new Error("The model assistance history is invalid. Nothing was restored or changed.");
    }
    return { checkpoint: entry.checkpoint, version: entry.version, confidence: entry.confidence, iou: entry.iou,
      imageSize: entry.imageSize, suggestedAt: entry.suggestedAt,
      proposals: entry.proposals.map(proposal => ({box: proposal.box.slice(), confidence: proposal.confidence})),
      acceptedIndices: entry.acceptedIndices.slice(), acceptedAt: entry.acceptedAt };
  }
  function modelAssistanceHistory(record) {
    if (!Object.hasOwn(record, "modelAssistance")) return undefined;
    if (!Array.isArray(record.modelAssistance) || record.modelAssistance.length > 100) {
      throw new Error("The model assistance history is invalid. Nothing was restored or changed.");
    }
    return Array.from(record.modelAssistance).map(entry => validateModelAssistance(record, entry));
  }
  function createModelAssistance(record, prediction, suggestedAt = new Date().toISOString()) {
    if (!validImageIdentity(record) || !prediction || prediction.image_width !== record.width
      || prediction.image_height !== record.height || prediction.input_sha256 !== record.id) {
      throw new Error("The prediction does not match this photograph's bytes and dimensions. Request suggestions again.");
    }
    if (!prediction.settings || !Array.isArray(prediction.boxes) || prediction.boxes.length > 100
      || !Array.from(prediction.boxes).every(box => box && box.label === "duck"
        && ["class", "class_id", "class_index"].every(key => !Object.hasOwn(box, key) || box[key] === 0)
        && ["x_min", "y_min", "x_max", "y_max"].every(key => typeof box[key] === "number" && Number.isFinite(box[key]))
        && box.x_min >= 0 && box.y_min >= 0 && box.x_max <= record.width && box.y_max <= record.height
        && box.x_max > box.x_min && box.y_max > box.y_min && unitInterval(box.confidence))) {
      throw new Error("The local server returned invalid duck suggestions. Check its version and try again.");
    }
    return validateModelAssistance(record, { checkpoint: prediction.checkpoint, version: prediction.version,
      confidence: prediction.settings.confidence, iou: prediction.settings.iou, imageSize: prediction.settings.image_size,
      suggestedAt, proposals: prediction.boxes.map(box => ({
        box: [Math.floor(box.x_min), Math.floor(box.y_min), Math.ceil(box.x_max), Math.ceil(box.y_max)], confidence: box.confidence,
      })), acceptedIndices: [], acceptedAt: null });
  }
  function acceptModelSuggestions(record, assistance, indices, acceptedAt = new Date().toISOString()) {
    if (!validImageIdentity(record) || !Array.isArray(record.boxes) || record.boxes.length > 100
      || !record.boxes.every(box => validBox(box, record.width, record.height))) {
      throw new Error("The photograph or its existing boxes are invalid. Nothing was changed.");
    }
    const entry = validateModelAssistance(record, assistance), history = modelAssistanceHistory(record) || [];
    entry.acceptedIndices = Array.isArray(indices) ? indices.slice() : indices;
    entry.acceptedAt = acceptedAt;
    validateModelAssistance(record, entry);
    const boxes = record.boxes.map(box => box.slice()), known = new Set(boxes.map(box => box.join(",")));
    entry.acceptedIndices.forEach(index => {
      const box = entry.proposals[index].box, key = box.join(",");
      if (!known.has(key)) { boxes.push(box.slice()); known.add(key); }
    });
    if (boxes.length > 100) throw new Error("Accepting these suggestions would exceed 100 boxes. Nothing was changed.");
    record.boxes = boxes;
    record.annotationStatus = "unlabelled";
    record.reviewStatus = "pending";
    if (entry.acceptedIndices.length && record.condition === "no-duck") record.condition = "unassigned";
    if (entry.acceptedIndices.length && record.primaryCategory === "negative") record.primaryCategory = "unassigned";
    record.modelAssistance = [...history.slice(-99), entry];
    return entry;
  }
  function imageMetadata(record) {
    const metadata = {
      id: record.id, originalName: record.originalName, mime: record.mime,
      width: record.width, height: record.height, boxes: record.boxes.map(box => box.slice()),
      annotationStatus: record.annotationStatus, reviewStatus: "pending",
      captureGroup: record.captureGroup, split: record.split, condition: record.condition,
      tags: record.tags.slice(), annotator: record.annotator || "", notes: record.notes || "",
      ...collectionMetadata(record),
    };
    const assistance = modelAssistanceHistory(record);
    if (assistance !== undefined) metadata.modelAssistance = assistance;
    return metadata;
  }
  function project(records) {
    return { format: "hide-the-duck-annotations", version: 1, exportedAt: new Date().toISOString(),
      classes: { 0: "duck" }, boxRule: "visible-extent", coordinateFormat: "pixel-xyxy",
      imagesIncluded: false, records: records.map(imageMetadata) };
  }
  function validateProject(value) {
    if (!value || value.format !== "hide-the-duck-annotations" || value.version !== 1
      || value.boxRule !== "visible-extent" || value.coordinateFormat !== "pixel-xyxy"
      || value.classes?.[0] !== "duck" || Object.keys(value.classes).length !== 1
      || !Array.isArray(value.records) || value.records.length > 200) {
      throw new Error("Choose a version 1 Hide the Duck project JSON file.");
    }
    const ids = new Set();
    const result = value.records.map(record => {
      if (!record || typeof record.id !== "string" || !/^[a-f0-9]{64}$/.test(record.id) || ids.has(record.id)
        || !Number.isInteger(record.width) || !Number.isInteger(record.height)
        || record.width < 1 || record.height < 1 || record.width * record.height > 24000000
        || !["image/jpeg", "image/png"].includes(record.mime)
        || !Array.isArray(record.boxes) || record.boxes.length > 100
        || !record.boxes.every(box => validBox(box, record.width, record.height))
        || !statuses.includes(record.annotationStatus) || !splits.includes(record.split)
        || !conditions.includes(record.condition) || !Array.isArray(record.tags)
        || record.tags.some(tag => !tags.includes(tag))
        || ["originalName", "captureGroup", "annotator", "notes"].some(key => typeof record[key] !== "string" || record[key].length > 2000)
        || (record.annotationStatus === "labelled" && !record.boxes.length)
        || (record.boxes.length && record.condition === "no-duck")
        || (record.annotationStatus === "negative" && (record.boxes.length || record.condition !== "no-duck"))) {
        throw new Error("The project contains an invalid image, box or annotation status. Nothing was restored.");
      }
      ids.add(record.id);
      collectionMetadata(record);
      if (categoryIssue(record)) throw new Error(categoryIssue(record));
      return imageMetadata(record);
    });
    checkGroups(result);
    return result;
  }
  function checkGroups(records) {
    const groups = new Map();
    const plans = new Map();
    records.forEach(record => {
      const group = record.captureGroup.trim(), plan = record.collectionPlan || "none";
      if (group && plans.has(group) && plans.get(group) !== plan) throw new Error(`Capture group “${group}” has different collection plans.`);
      if (group) plans.set(group, plan);
      if (!record.captureGroup.trim() || record.split === "unassigned") return;
      const previous = groups.get(record.captureGroup.trim());
      if (previous && previous !== record.split) throw new Error(`Capture group “${record.captureGroup}” is assigned to more than one split.`);
      groups.set(record.captureGroup.trim(), record.split);
    });
  }
  function makeCaptureGroupId(records = []) {
    const token = typeof globalThis.crypto?.randomUUID === "function" ? globalThis.crypto.randomUUID()
      : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
    const base = `capture-${token}`, existing = new Set(records.map(record => record.captureGroup.trim()));
    let id = base, suffix = 2;
    while (existing.has(id)) id = `${base}-${suffix++}`;
    return id;
  }
  function assignMissingCaptureGroup(records, groupId) {
    const group = groupId.trim();
    if (!group) throw new Error("Choose a capture group before grouping photographs.");
    const changed = records.filter(record => !record.captureGroup.trim()), selected = new Set(changed);
    checkGroups(records.map(record => selected.has(record) ? { ...record, captureGroup: group } : record));
    changed.forEach(record => { record.captureGroup = group; });
    return changed;
  }
  function ensureCaptureGroups(records) {
    const groups = new Map(), proposed = records.map(record => ({ ...record }));
    proposed.forEach(record => {
      if (record.captureGroup.trim()) return;
      if (!groups.has(record.split)) groups.set(record.split, makeCaptureGroupId(proposed));
      record.captureGroup = groups.get(record.split);
    });
    checkGroups(proposed);
    const changed = [];
    records.forEach((record, index) => {
      if (record.captureGroup === proposed[index].captureGroup) return;
      record.captureGroup = proposed[index].captureGroup; changed.push(record);
    });
    return changed;
  }
  function assignCaptureGroup(records, selectedRecords, groupId) {
    if (selectedRecords.some(record => !records.includes(record))) throw new Error("Only loaded photographs can be grouped.");
    const group = groupId.trim();
    if (!group) throw new Error("Choose a capture group before grouping photographs.");
    if (!selectedRecords.length) return [];
    const selected = new Set(selectedRecords);
    const existing = records.filter(record => record.captureGroup.trim() === group);
    const assigned = new Set(existing.filter(record => record.split !== "unassigned").map(record => record.split));
    if (assigned.size > 1) throw new Error(`Capture group “${group}” is assigned to more than one split.`);
    const selectedSplits = new Set(selectedRecords.filter(record => record.split !== "unassigned").map(record => record.split));
    const split = assigned.size ? assigned.values().next().value
      : selectedSplits.size === 1 ? selectedSplits.values().next().value : "unassigned";
    const members = new Set([...selected, ...existing]);
    const sourcePlans = new Set(selectedRecords.map(record => record.collectionPlan || "none"));
    const collectionPlan = existing.length ? existing[0].collectionPlan || "none" : sourcePlans.size === 1 ? [...sourcePlans][0] : "none";
    checkGroups(records.map(record => members.has(record) ? { ...record, captureGroup: group, split, collectionPlan } : record));
    const changed = records.filter(record => members.has(record) && (record.captureGroup !== group || record.split !== split || (record.collectionPlan || "none") !== collectionPlan));
    changed.forEach(record => { record.captureGroup = group; record.split = split; record.collectionPlan = collectionPlan; });
    return changed;
  }
  function setCaptureGroup(records, record, groupId) {
    return assignCaptureGroup(records, [record], groupId.trim() || makeCaptureGroupId(records));
  }
  function setGroupSplit(records, record, split) {
    if (!records.includes(record)) throw new Error("Select a loaded photograph before assigning a split.");
    if (!splits.includes(split)) throw new Error("Choose a valid dataset split.");
    const changed = new Set(ensureCaptureGroups(records)), group = record.captureGroup.trim();
    records.forEach(other => {
      if (other.captureGroup.trim() !== group || other.split === split) return;
      other.split = split; changed.add(other);
    });
    return records.filter(other => changed.has(other));
  }
  function setAnnotator(records, name) {
    const changed = records.filter(record => record.annotator !== name);
    changed.forEach(record => { record.annotator = name; });
    return changed;
  }
  function prepareExport(records) {
    checkGroups(records);
    const completed = records.filter(record => ["labelled", "negative"].includes(record.annotationStatus));
    if (!completed.length) throw new Error("Finish at least one image, or explicitly mark a no-duck image, before exporting.");
    const images = [], files = [], used = new Set();
    completed.forEach(record => {
      collectionMetadata(record);
      if (categoryIssue(record)) throw new Error(categoryIssue(record));
      if (!record.boxes.every(box => validBox(box, record.width, record.height))
        || (record.annotationStatus === "labelled" && !record.boxes.length)
        || (record.annotationStatus === "negative" && record.boxes.length)) throw new Error("A completed annotation is invalid. Correct it before exporting.");
      const split = splits.includes(record.split) && record.captureGroup.trim() ? record.split : "unassigned";
      const stem = `duck_${record.id.slice(0, 16)}`;
      const imageName = `images/${split}/${stem}.${record.mime === "image/png" ? "png" : "jpg"}`;
      if (used.has(stem)) throw new Error("Image identifiers conflict. Export stopped to prevent overwritten labels.");
      used.add(stem);
      const labelName = `labels/${split}/${stem}.txt`;
      const lines = record.boxes.map(box => yoloLine(box, record.width, record.height));
      files.push({ name: labelName, text: lines.length ? lines.join("\n") + "\n" : "" });
      images.push({ record, name: imageName, labelName, split });
    });
    const ready = images.every(image => image.split !== "unassigned")
      && images.some(image => image.split === "train") && images.some(image => image.split === "val");
    if (ready) {
      files.push({ name: "data.yaml", text: "# Set path to the extracted dataset directory before training.\npath: .\ntrain: images/train\nval: images/val\n"
        + (images.some(image => image.split === "test") ? "test: images/test\n" : "")
        + (images.some(image => image.split === "diagnostic") ? "# Diagnostic images are excluded from train, val and test.\ndiagnostic: images/diagnostic\n" : "")
        + "names:\n  0: duck\n" });
    } else {
      files.push({ name: "SPLITS_REQUIRED.txt", text: "No training configuration was created. Assign complete capture groups to splits and include both training and validation images. Unassigned files are not training-ready.\n" });
    }
    const manifest = { ...project(completed), imagesIncluded: true, reviewStatus: "pending", records: images.map(image => ({
      ...imageMetadata(image.record), split: image.split, imagePath: image.name, labelPath: image.labelName,
    })), omitted: records.filter(record => !completed.includes(record)).map(record => ({id: record.id, originalName: record.originalName, annotationStatus: record.annotationStatus})) };
    files.push({ name: "annotations.json", text: JSON.stringify(manifest, null, 2) + "\n" });
    files.push({ name: "README.txt", text: "HIDE THE DUCK / DRAFT ANNOTATION EXPORT\n\nClass 0 = duck. Each label line is: class x_centre y_centre width height, normalised to 0–1. One line per physical duck; visible-extent boxes only. Explicit negatives have empty label files. Unlabelled and excluded images are omitted.\n\nImages retain their original bytes. Use an image loader that honours JPEG orientation metadata. File identifiers prevent duplicate original names from overwriting each other; annotations.json maps names and SHA-256 identifiers.\n\nIndependent review is pending for every image. Have a second person check targets, missed ducks, box extent and negatives. Grouped split allocation does not check visual near-duplicates or establish collection balance. Keep test scenes sealed.\n\nIf data.yaml is present, set its path to your extracted dataset directory. Otherwise resolve the missing split assignments before training.\n" });
    return { files, images, ready };
  }
  const crcTable = Array.from({ length: 256 }, (_, value) => {
    for (let bit = 0; bit < 8; bit++) value = value & 1 ? 0xedb88320 ^ (value >>> 1) : value >>> 1;
    return value >>> 0;
  });
  function crc32(bytes) {
    let value = 0xffffffff;
    for (const byte of bytes) value = crcTable[(value ^ byte) & 255] ^ (value >>> 8);
    return (value ^ 0xffffffff) >>> 0;
  }
  function zipParts(entries) {
    if (entries.length > 65535) throw new Error("Too many ZIP entries.");
    const local = [], central = [], names = new Set(); let offset = 0, centralSize = 0;
    for (const entry of entries) {
      if (!entry.name || entry.name.startsWith("/") || entry.name.includes("\\")
        || entry.name.split("/").some(part => !part || part === "." || part === "..")
        || names.has(entry.name) || !(entry.data instanceof Uint8Array)) throw new Error("Invalid or duplicate ZIP entry.");
      names.add(entry.name);
      const name = new TextEncoder().encode(entry.name), size = entry.data.length, checksum = crc32(entry.data);
      if (name.length > 65535 || size > 0xffffffff || offset + size + name.length + 30 > 0xffffffff) throw new Error("This ZIP is too large.");
      const header = new Uint8Array(30), view = new DataView(header.buffer);
      view.setUint32(0, 0x04034b50, true); view.setUint16(4, 20, true); view.setUint16(6, 0x800, true);
      view.setUint16(12, 33, true); view.setUint32(14, checksum, true);
      view.setUint32(18, size, true); view.setUint32(22, size, true); view.setUint16(26, name.length, true);
      local.push(header, name, entry.data);
      const directory = new Uint8Array(46), directoryView = new DataView(directory.buffer);
      directoryView.setUint32(0, 0x02014b50, true); directoryView.setUint16(4, 20, true);
      directoryView.setUint16(6, 20, true); directoryView.setUint16(8, 0x800, true);
      directoryView.setUint16(14, 33, true); directoryView.setUint32(16, checksum, true);
      directoryView.setUint32(20, size, true); directoryView.setUint32(24, size, true);
      directoryView.setUint16(28, name.length, true); directoryView.setUint32(42, offset, true);
      central.push(directory, name); centralSize += directory.length + name.length;
      offset += header.length + name.length + size;
    }
    const end = new Uint8Array(22), view = new DataView(end.buffer);
    view.setUint32(0, 0x06054b50, true); view.setUint16(8, entries.length, true); view.setUint16(10, entries.length, true);
    view.setUint32(12, centralSize, true); view.setUint32(16, offset, true);
    return [...local, ...central, end];
  }
  return { validBox, yoloLine, createModelAssistance, acceptModelSuggestions, imageMetadata, project, validateProject, checkGroups, makeCaptureGroupId,
    categories, collectionTargets, collectionMetadata, categoryIssue, shotRecipe, groupCoverage, collectionCoverage, setCollectionPlan,
    assignMissingCaptureGroup, ensureCaptureGroups, assignCaptureGroup, setCaptureGroup, setGroupSplit,
    setAnnotator, prepareExport, zipParts, crc32 };
});
