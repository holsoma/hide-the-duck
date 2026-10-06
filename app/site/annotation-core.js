/* Shared annotation validation and a dependency-free, uncompressed ZIP writer. */
(function (root, factory) {
  "use strict";
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.DuckAnnotation = api;
})(typeof globalThis === "object" ? globalThis : this, function () {
  "use strict";
  const splits = ["unassigned", "train", "val", "test"];
  const statuses = ["unlabelled", "labelled", "negative", "excluded"];
  const conditions = ["unassigned", "unobscured", "partial-occlusion", "heavy-occlusion", "no-duck"];
  const tags = ["clutter", "small-target", "unusual-viewpoint", "distractors"];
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
  function imageMetadata(record) {
    return {
      id: record.id, originalName: record.originalName, mime: record.mime,
      width: record.width, height: record.height, boxes: record.boxes.map(box => box.slice()),
      annotationStatus: record.annotationStatus, reviewStatus: "pending",
      captureGroup: record.captureGroup, split: record.split, condition: record.condition,
      tags: record.tags.slice(), annotator: record.annotator || "", notes: record.notes || "",
    };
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
      return imageMetadata(record);
    });
    checkGroups(result);
    return result;
  }
  function checkGroups(records) {
    const groups = new Map();
    records.forEach(record => {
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
    checkGroups(records.map(record => members.has(record) ? { ...record, captureGroup: group, split } : record));
    const changed = records.filter(record => members.has(record) && (record.captureGroup !== group || record.split !== split));
    changed.forEach(record => { record.captureGroup = group; record.split = split; });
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
        + (images.some(image => image.split === "test") ? "test: images/test\n" : "") + "names:\n  0: duck\n" });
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
  return { validBox, yoloLine, imageMetadata, project, validateProject, checkGroups, makeCaptureGroupId,
    assignMissingCaptureGroup, ensureCaptureGroups, assignCaptureGroup, setCaptureGroup, setGroupSplit,
    setAnnotator, prepareExport, zipParts, crc32 };
});
