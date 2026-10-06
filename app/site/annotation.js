/* A local batch workspace. Photographs and labels are never sent to a server. */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const core = window.DuckAnnotation;
  const records = [];
  const selectedImages = new Set();
  const coordinates = ["batch-x1", "batch-y1", "batch-x2", "batch-y2"].map($);
  let database = null, activeId = null, selectedBox = -1, photoUrl = null;
  let drawing = false, pointer = null, coordinateDraft = false, importing = false, saving = Promise.resolve(), saveCount = 0, storageFailed = false;
  let sharedAnnotator = "";
  try { sharedAnnotator = localStorage.getItem("hide-duck-annotator") || ""; } catch { /* Optional name memory. */ }
  $("batch-annotator").value = sharedAnnotator;
  function current() { return records.find(record => record.id === activeId); }
  function message(text) { $("batch-message").textContent = text; }
  function rememberAnnotator() {
    try { localStorage.setItem("hide-duck-annotator", sharedAnnotator); } catch { /* Optional name memory. */ }
  }
  function syncSharedAnnotator() {
    const names = [...new Set(records.map(record => record.annotator).filter(Boolean))];
    if (names.length === 1) { sharedAnnotator = names[0]; $("batch-annotator").value = sharedAnnotator; rememberAnnotator(); }
  }
  function groupName(id) { return id.startsWith("capture-") ? `Group ${id.slice(-8)}` : id; }
  function refreshGroups() {
    const groups = [...new Set(records.map(record => record.captureGroup.trim()).filter(Boolean))];
    const splitNames = { train: "Training", val: "Validation", test: "Test", unassigned: "Not assigned" };
    ["batch-group", "batch-import-group", "batch-selected-group"].forEach(id => {
      const select = $(id), previous = select.value; select.replaceChildren();
      if (id !== "batch-group") select.append(new Option(id === "batch-import-group" ? "New automatic group" : "Choose an existing group", ""));
      groups.forEach(group => {
        const members = records.filter(record => record.captureGroup.trim() === group);
        const assigned = members.find(record => record.split !== "unassigned")?.split || "unassigned";
        const option = new Option(`${groupName(group)} · ${members.length} photos · ${splitNames[assigned]}`, group);
        option.title = group; select.append(option);
      });
      if (id === "batch-group") select.value = current()?.captureGroup.trim() || "";
      else if ([...select.options].some(option => option.value === previous)) select.value = previous;
    });
  }
  function refreshSelection() {
    const count = selectedImages.size;
    $("batch-selection-count").textContent = count ? `${count} photographs selected` : "No photographs selected";
    $("batch-select-all").disabled = importing || !records.length;
    $("batch-select-none").disabled = importing || !count;
    $("batch-new-group").disabled = importing || !count;
    $("batch-selected-group").disabled = importing || !count;
    $("batch-assign-group").disabled = importing || !count || !$("batch-selected-group").value;
    $("batch-import-group").disabled = importing;
    $("batch-annotator").disabled = importing;
  }
  function requestValue(request) {
    return new Promise((resolve, reject) => { request.onsuccess = () => resolve(request.result); request.onerror = () => reject(request.error); });
  }
  function transactionDone(transaction) {
    return new Promise((resolve, reject) => {
      transaction.oncomplete = resolve; transaction.onerror = () => reject(transaction.error);
      transaction.onabort = () => reject(transaction.error || new Error("Browser storage transaction aborted."));
    });
  }
  function storageStatus() {
    $("batch-storage").textContent = storageFailed || !database ? "Memory only / download a project backup" : saveCount ? "Saving in this browser…" : "Saved in this browser / not shared";
  }
  function persist(changed) {
    if (!database) { storageStatus(); return Promise.resolve(); }
    const snapshots = changed.map(record => ({ ...core.imageMetadata(record), blob: record.blob }));
    saveCount++; storageStatus();
    saving = saving.then(async () => {
      const transaction = database.transaction("images", "readwrite");
      const done = transactionDone(transaction), store = transaction.objectStore("images");
      snapshots.forEach(record => store.put(record)); await done;
    }).catch(() => {
      storageFailed = true;
      message("Browser storage could not save your latest changes. Keep this tab open and download a project JSON backup and YOLO ZIP.");
    }).finally(() => { saveCount--; storageStatus(); });
    return saving;
  }
  function refreshQueue() {
    const completed = records.filter(record => ["labelled", "negative"].includes(record.annotationStatus)).length;
    const excluded = records.filter(record => record.annotationStatus === "excluded").length;
    $("batch-count").textContent = records.length ? `${completed} / ${records.length} finished · ${excluded} excluded · reviews pending` : "No photographs loaded";
    $("batch-queue-empty").hidden = records.length > 0;
    $("batch-export").disabled = importing || !completed;
    $("batch-backup").disabled = importing || !records.length;
    $("batch-clear").disabled = importing || !records.length;
    $("batch-fields").disabled = importing || !current();
    $("batch-add-box").disabled = importing || !current();
    const index = records.findIndex(record => record.id === activeId);
    $("batch-previous").disabled = importing || index <= 0;
    $("batch-next").disabled = importing || index < 0 || index >= records.length - 1;
    const queue = $("batch-queue-list"), select = $("batch-select");
    queue.replaceChildren(); select.replaceChildren(); select.disabled = !records.length || importing;
    records.forEach((record, index) => {
      const item = document.createElement("li"), button = document.createElement("button");
      const checkbox = document.createElement("input"); checkbox.type = "checkbox"; checkbox.className = "batch-photo-check";
      checkbox.checked = selectedImages.has(record.id); checkbox.disabled = importing;
      checkbox.setAttribute("aria-label", `Select photograph ${index + 1}: ${record.originalName}`);
      checkbox.addEventListener("change", () => { if (checkbox.checked) selectedImages.add(record.id); else selectedImages.delete(record.id); refreshSelection(); });
      button.type = "button"; button.textContent = `${index + 1}. ${record.originalName}`;
      button.disabled = importing;
      button.setAttribute("aria-current", String(record.id === activeId));
      const status = document.createElement("span"); status.textContent = `${record.annotationStatus} / ${record.boxes.length} boxes / ${record.split} / ${groupName(record.captureGroup)}`;
      button.append(status); button.addEventListener("click", () => selectImage(record.id)); item.append(checkbox, button); queue.append(item);
      const option = document.createElement("option"); option.value = record.id;
      option.textContent = `${index + 1}/${records.length} · ${record.originalName} · ${record.annotationStatus}`; select.append(option);
    });
    if (!records.length) { const option = document.createElement("option"); option.textContent = "No images"; select.append(option); }
    else select.value = activeId;
    refreshGroups(); refreshSelection();
  }
  function fitImage() {
    const record = current(); if (!record) return;
    const stage = $("batch-image-stage"), ratio = record.width / record.height;
    const width = Math.min(stage.clientWidth, stage.clientHeight * ratio);
    $("batch-frame").style.width = `${width}px`; $("batch-frame").style.height = `${width / ratio}px`;
  }
  function renderBoxes(updateInputs = true) {
    const record = current(), layer = $("batch-layer"), select = $("batch-box-select");
    layer.replaceChildren(); select.replaceChildren();
    if (!record) return;
    if (selectedBox >= record.boxes.length) selectedBox = record.boxes.length - 1;
    record.boxes.forEach((box, index) => {
      const element = document.createElement("button"); element.type = "button"; element.className = "batch-drawn-box";
      element.dataset.boxIndex = String(index); element.setAttribute("aria-label", `Select duck box ${index + 1}`);
      element.setAttribute("aria-pressed", String(selectedBox === index));
      Object.assign(element.style, { left: `${box[0] / record.width * 100}%`, top: `${box[1] / record.height * 100}%`,
        width: `${(box[2] - box[0]) / record.width * 100}%`, height: `${(box[3] - box[1]) / record.height * 100}%` });
      const label = document.createElement("span"); label.textContent = `duck ${index + 1}`; element.append(label);
      element.addEventListener("click", event => { if (drawing || pointer) return; event.stopPropagation(); if (coordinateDraft && !applyCoordinates()) return; selectedBox = index; renderBoxes(); });
      layer.append(element);
      const option = document.createElement("option"); option.value = String(index); option.textContent = `Duck ${index + 1}`; select.append(option);
    });
    if (!record.boxes.length) { const option = document.createElement("option"); option.textContent = "No boxes"; select.append(option); }
    select.disabled = !record.boxes.length; select.value = String(selectedBox);
    const box = record.boxes[selectedBox];
    if (updateInputs) coordinateDraft = false;
    coordinates.forEach((input, index) => {
      input.disabled = !box; input.max = index % 2 ? record.height : record.width;
      if (updateInputs) input.value = box ? box[index] : "";
    });
    $("batch-delete-box").disabled = !box;
    $("batch-apply-coordinates").disabled = !box;
    $("batch-finish").disabled = !record.boxes.length;
    $("batch-negative").disabled = record.boxes.length > 0;
  }
  function updateStatus() {
    const record = current();
    $("batch-image-status").textContent = record ? `${record.annotationStatus.toUpperCase()} / REVIEW PENDING` : "NO IMAGE SELECTED";
    refreshQueue();
  }
  function stopDrawing() {
    if (pointer) {
      const unfinished = records.find(record => record.id === pointer.recordId);
      unfinished?.boxes.pop();
      selectedBox = pointer.oldSelected;
      if ($("batch-layer").hasPointerCapture(pointer.id)) $("batch-layer").releasePointerCapture(pointer.id);
    }
    drawing = false; pointer = null; $("batch-layer").classList.remove("is-drawing");
    $("batch-add-box").textContent = "Add a duck box";
    $("batch-draw-hint").textContent = "Select a box to edit its coordinates.";
  }
  function selectImage(id) {
    if (coordinateDraft && !applyCoordinates()) { $("batch-select").value = activeId; return; }
    stopDrawing(); activeId = id; selectedBox = current()?.boxes.length ? 0 : -1;
    const record = current();
    if (photoUrl) URL.revokeObjectURL(photoUrl);
    photoUrl = null; $("batch-frame").hidden = !record; $("batch-image-empty").hidden = Boolean(record);
    $("batch-fields").disabled = importing || !record; $("batch-add-box").disabled = importing || !record;
    if (record) {
      photoUrl = URL.createObjectURL(record.blob); $("batch-image").src = photoUrl;
      $("batch-image").alt = `Annotation photograph: ${record.originalName}`;
      $("batch-image-name").textContent = record.originalName;
      $("batch-image-dimensions").textContent = `${record.width} × ${record.height}`;
      $("batch-split").value = record.split;
      $("batch-condition").value = record.condition;
      $("batch-current-annotator").textContent = record.annotator ? `Annotator: ${record.annotator}` : "Annotator not set. Enter a name above the workspace.";
      $("batch-notes").value = record.notes;
      document.querySelectorAll(".batch-tags input").forEach(input => { input.checked = record.tags.includes(input.value); });
      fitImage(); renderBoxes();
      try { localStorage.setItem("hide-duck-active-image", id); } catch { /* Optional selection memory. */ }
    } else {
      $("batch-image").removeAttribute("src"); $("batch-layer").replaceChildren();
      $("batch-image-name").textContent = "No image selected"; $("batch-image-dimensions").textContent = "";
      $("batch-delete-box").disabled = true;
      $("batch-notes").value = "";
      $("batch-current-annotator").textContent = "Annotator not set";
      $("batch-split").value = "unassigned"; $("batch-condition").value = "unassigned";
      $("batch-box-select").replaceChildren(new Option("No boxes"));
      coordinates.forEach(input => { input.value = ""; });
    }
    updateStatus();
  }
  async function decodeFile(file) {
    const url = URL.createObjectURL(file), image = new Image();
    try {
      await new Promise((resolve, reject) => { image.onload = resolve; image.onerror = () => reject(new Error("could not decode image")); image.src = url; });
      if (image.naturalWidth * image.naturalHeight > 24000000) throw new Error("exceeds 24 million pixels");
      return { width: image.naturalWidth, height: image.naturalHeight };
    } finally { URL.revokeObjectURL(url); }
  }
  $("batch-upload").addEventListener("change", async event => {
    const files = [...event.target.files]; event.target.value = "";
    if (!files.length || importing) return;
    const importGroup = $("batch-import-group").value || core.makeCaptureGroupId(records);
    importing = true; $("batch-upload").disabled = true; $("batch-restore").disabled = true; refreshQueue();
    let added = 0, duplicates = 0, totalBytes = records.reduce((total, record) => total + record.blob.size, 0);
    const skipped = [];
    try {
      for (let index = 0; index < files.length; index++) {
        const file = files[index]; message(`Reading photograph ${index + 1} / ${files.length}: ${file.name}`);
        if (!["image/jpeg", "image/png"].includes(file.type)) { skipped.push(`${file.name}: JPEG/PNG only`); continue; }
        if (file.size > 16 * 1024 * 1024) { skipped.push(`${file.name}: over 16 MB`); continue; }
        if (!crypto.subtle) throw new Error("Image checksums require HTTPS or localhost. Open the published site or local server.");
        const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
        const id = [...new Uint8Array(digest)].map(byte => byte.toString(16).padStart(2, "0")).join("");
        if (records.some(record => record.id === id)) { duplicates++; continue; }
        if (records.length >= 200 || totalBytes + file.size > 250 * 1024 * 1024) { skipped.push(`${file.name}: workspace limit reached`); continue; }
        try {
          const size = await decodeFile(file);
          const importSplit = records.find(record => record.captureGroup.trim() === importGroup && record.split !== "unassigned")?.split || "unassigned";
          const record = { id, originalName: file.name, mime: file.type, ...size, boxes: [],
            annotationStatus: "unlabelled", captureGroup: importGroup, split: importSplit, condition: "unassigned",
            tags: [], annotator: sharedAnnotator, notes: "", blob: file };
          records.push(record); totalBytes += file.size; added++; await persist([record]);
        } catch (error) { skipped.push(`${file.name}: ${error.message}`); }
      }
      if (!activeId && records.length) selectImage(records[0].id);
      message(`Added ${added} photographs${added ? ` to ${groupName(importGroup)}` : ""}. ${duplicates} exact duplicates skipped.${skipped.length ? ` ${skipped.length} files skipped: ${skipped.slice(0, 3).join("; ")}.` : ""}${storageFailed ? " Saving failed: download a backup before closing this tab." : ""}`);
    } catch (error) { message(error.message); }
    finally { importing = false; $("batch-upload").disabled = false; $("batch-restore").disabled = false; refreshQueue(); }
  });
  $("batch-select").addEventListener("change", event => selectImage(event.target.value));
  $("batch-previous").addEventListener("click", () => { const index = records.findIndex(record => record.id === activeId); if (index > 0) selectImage(records[index - 1].id); });
  $("batch-next").addEventListener("click", () => { const index = records.findIndex(record => record.id === activeId); if (index < records.length - 1) selectImage(records[index + 1].id); });
  $("batch-box-select").addEventListener("change", event => {
    const next = Number(event.target.value);
    if (coordinateDraft && !applyCoordinates()) { event.target.value = String(selectedBox); return; }
    selectedBox = next; renderBoxes();
  });
  $("batch-add-box").addEventListener("click", () => {
    if (!current()) return;
    if (coordinateDraft && !applyCoordinates()) return;
    if (current().boxes.length >= 100) { message("This image already has 100 boxes."); return; }
    drawing = !drawing; $("batch-layer").classList.toggle("is-drawing", drawing);
    $("batch-add-box").textContent = drawing ? "Cancel drawing" : "Add a duck box";
    $("batch-draw-hint").textContent = drawing ? "Drag across the visible duck. You can edit exact pixel coordinates afterwards." : "Select a box to edit its coordinates.";
  });
  function imagePoint(event) {
    const record = current(), rectangle = $("batch-frame").getBoundingClientRect();
    return [Math.round(Math.min(1, Math.max(0, (event.clientX - rectangle.left) / rectangle.width)) * record.width),
      Math.round(Math.min(1, Math.max(0, (event.clientY - rectangle.top) / rectangle.height)) * record.height)];
  }
  $("batch-layer").addEventListener("pointerdown", event => {
    if (!drawing || !current() || event.button !== 0 || pointer) return;
    event.preventDefault(); const record = current();
    pointer = { id: event.pointerId, start: imagePoint(event), recordId: record.id, oldSelected: selectedBox };
    $("batch-layer").setPointerCapture(event.pointerId);
    selectedBox = record.boxes.length; record.boxes.push([...pointer.start, ...pointer.start]);
  });
  $("batch-layer").addEventListener("pointermove", event => {
    if (!pointer || pointer.id !== event.pointerId || pointer.recordId !== activeId) return;
    const point = imagePoint(event), start = pointer.start;
    current().boxes[selectedBox] = [Math.min(start[0], point[0]), Math.min(start[1], point[1]), Math.max(start[0], point[0]), Math.max(start[1], point[1])];
    renderBoxes();
  });
  function finishPointer(event, cancelled) {
    if (!pointer || pointer.id !== event.pointerId) return;
    const record = current(), box = record.boxes[selectedBox];
    if (cancelled || !core.validBox(box, record.width, record.height) || box[2] - box[0] < 4 || box[3] - box[1] < 4) {
      record.boxes.pop(); selectedBox = pointer.oldSelected; message("Drawing cancelled or too small. Existing boxes were kept.");
    } else {
      if (record.condition === "no-duck") { record.condition = "unassigned"; $("batch-condition").value = "unassigned"; }
      record.annotationStatus = "unlabelled"; persist([record]);
      message(`Added duck box ${selectedBox + 1}. Add any other ducks, then mark the image labelled.`);
    }
    pointer = null; stopDrawing(); renderBoxes(); updateStatus();
  }
  $("batch-layer").addEventListener("pointerup", event => finishPointer(event, false));
  $("batch-layer").addEventListener("pointercancel", event => finishPointer(event, true));
  coordinates.forEach(input => input.addEventListener("input", () => {
    coordinateDraft = true; message("Coordinate edits are not applied yet. Select Apply coordinates to update the box.");
  }));
  function applyCoordinates() {
    const record = current(); if (!record || selectedBox < 0) return false;
    const box = coordinates.map(field => field.value === "" ? NaN : Number(field.value));
    if (!core.validBox(box, record.width, record.height)) { message("Enter whole-pixel coordinates inside the image, with each maximum larger than its minimum. The saved box was kept."); return false; }
    record.boxes[selectedBox] = box; record.annotationStatus = "unlabelled";
    persist([record]); renderBoxes(); updateStatus(); message("Box updated. Mark the image labelled again after checking all ducks.");
    return true;
  }
  $("batch-apply-coordinates").addEventListener("click", applyCoordinates);
  $("batch-delete-box").addEventListener("click", () => {
    const record = current(); if (!record || selectedBox < 0) return;
    record.boxes.splice(selectedBox, 1); record.annotationStatus = "unlabelled";
    persist([record]); renderBoxes(); updateStatus(); message("Selected box deleted. Check the remaining objects before finishing.");
  });
  $("batch-group").addEventListener("change", () => {
    const record = current(); if (!record) return;
    try {
      persist(core.setCaptureGroup(records, record, $("batch-group").value));
      $("batch-split").value = record.split; refreshQueue();
      message(`Photograph assigned to ${groupName(record.captureGroup)}. It shares this group's dataset split.`);
    } catch (error) { refreshGroups(); message(error.message); }
  });
  $("batch-split").addEventListener("change", () => {
    const record = current(); if (!record) return;
    try {
      persist(core.setGroupSplit(records, record, $("batch-split").value)); refreshQueue();
      const count = records.filter(other => other.captureGroup.trim() === record.captureGroup.trim()).length;
      message(`Split applied to ${count} photographs in ${groupName(record.captureGroup)}. Related photographs stay together.`);
    } catch (error) { $("batch-split").value = record.split; message(error.message); }
  });
  $("batch-annotator").addEventListener("input", () => {
    sharedAnnotator = $("batch-annotator").value;
    persist(core.setAnnotator(records, sharedAnnotator));
    rememberAnnotator();
    $("batch-current-annotator").textContent = sharedAnnotator ? `Annotator: ${sharedAnnotator}` : "Annotator not set. Enter a name above the workspace.";
  });
  $("batch-selected-group").addEventListener("change", refreshSelection);
  $("batch-select-all").addEventListener("click", () => { records.forEach(record => selectedImages.add(record.id)); refreshQueue(); });
  $("batch-select-none").addEventListener("click", () => { selectedImages.clear(); refreshQueue(); });
  function groupSelected(group) {
    if (!selectedImages.size || importing) return;
    if (coordinateDraft && !applyCoordinates()) return;
    try {
      const selected = records.filter(record => selectedImages.has(record.id));
      persist(core.assignCaptureGroup(records, selected, group));
      $("batch-split").value = current()?.split || "unassigned"; refreshQueue();
      message(`${selected.length} selected photographs assigned to ${groupName(group)}. Choose a photograph in this group to set its dataset split.`);
    } catch (error) { message(error.message); }
  }
  $("batch-new-group").addEventListener("click", () => groupSelected(core.makeCaptureGroupId(records)));
  $("batch-assign-group").addEventListener("click", () => { if ($("batch-selected-group").value) groupSelected($("batch-selected-group").value); });
  ["batch-condition", "batch-notes"].forEach(id => $(id).addEventListener(id === "batch-condition" ? "change" : "input", () => {
    const record = current(); if (!record) return;
    const key = { "batch-condition": "condition", "batch-annotator": "annotator", "batch-notes": "notes" }[id];
    if (key === "condition" && $(id).value === "no-duck" && record.boxes.length) {
      $(id).value = record.condition; message("This image has duck boxes. Delete them before choosing a no-duck condition."); return;
    }
    if (key === "condition" && record.annotationStatus === "negative" && $(id).value !== "no-duck") {
      $(id).value = "no-duck"; message("Reopen the negative annotation before changing its visibility condition."); return;
    }
    record[key] = $(id).value; persist([record]);
  }));
  document.querySelectorAll(".batch-tags input").forEach(input => input.addEventListener("change", () => {
    const record = current(); if (!record) return;
    record.tags = [...document.querySelectorAll(".batch-tags input:checked")].map(field => field.value); persist([record]);
  }));
  function mark(status) {
    const record = current(); if (!record) return;
    if (coordinateDraft && !applyCoordinates()) return;
    if (status === "labelled" && (!record.boxes.length || !record.boxes.every(box => core.validBox(box, record.width, record.height)))) { message("Add valid boxes around every duck before marking labelled."); return; }
    if (status === "negative" && record.boxes.length) { message("Delete all boxes before marking this as a no-duck image."); return; }
    stopDrawing(); record.annotationStatus = status;
    if (status === "labelled" && record.condition === "no-duck") { record.condition = "unassigned"; $("batch-condition").value = "unassigned"; }
    if (status === "negative") { record.condition = "no-duck"; $("batch-condition").value = "no-duck"; }
    persist([record]); renderBoxes(); updateStatus();
    message(status === "excluded" ? "Image excluded from the YOLO export. Notes and boxes remain in your project backup."
      : status === "unlabelled" ? "Annotation reopened. It will be omitted from the YOLO ZIP until finished."
      : "Annotation finished. It still needs an independent reviewer; use Next to continue.");
  }
  $("batch-finish").addEventListener("click", () => mark("labelled"));
  $("batch-negative").addEventListener("click", () => mark("negative"));
  $("batch-exclude").addEventListener("click", () => mark("excluded"));
  $("batch-reopen").addEventListener("click", () => mark("unlabelled"));
  function download(blob, name) {
    const url = URL.createObjectURL(blob), anchor = document.createElement("a");
    anchor.href = url; anchor.download = name; document.body.append(anchor); anchor.click(); anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }
  $("batch-backup").addEventListener("click", () => {
    if (coordinateDraft && !applyCoordinates()) return;
    download(new Blob([JSON.stringify(core.project(records), null, 2) + "\n"], { type: "application/json" }), "hide-the-duck-project.json");
    message("Project JSON saved. It includes every annotation and exclusion, but no image bytes. Keep the original photographs for restoration.");
  });
  $("batch-clear").addEventListener("click", async () => {
    if (!records.length || importing) return;
    if (!window.confirm("Start a new batch? This clears the photographs and annotations saved in this browser. Download your project JSON and retain the original photographs first. This action cannot be undone without that backup.")) return;
    try {
      await saving;
      if (database) {
        const transaction = database.transaction("images", "readwrite"), done = transactionDone(transaction);
        transaction.objectStore("images").clear(); await done;
      }
      stopDrawing(); coordinateDraft = false; records.length = 0; selectedImages.clear(); selectImage(null);
      try { localStorage.removeItem("hide-duck-active-image"); } catch { /* Optional. */ }
      message("Workspace cleared. Add photographs to start a new batch.");
    } catch { message("The stored workspace could not be cleared. Your current photographs and labels remain available."); }
  });
  $("batch-restore").addEventListener("change", async event => {
    const file = event.target.files[0]; event.target.value = ""; if (!file || importing) return;
    try {
      if (file.size > 5 * 1024 * 1024) throw new Error("Project JSON must be smaller than 5 MB.");
      const restored = core.validateProject(JSON.parse(await file.text()));
      if (restored.some(record => !records.some(existing => existing.id === record.id))) throw new Error("Add all original photographs from this project first, then restore the JSON. Nothing was changed.");
      restored.forEach(record => {
        const existing = records.find(image => image.id === record.id);
        if (existing.width !== record.width || existing.height !== record.height || existing.mime !== record.mime) throw new Error("A restored image has different dimensions or type. Nothing was changed.");
      });
      const combined = records.map(record => restored.find(image => image.id === record.id) || record); core.checkGroups(combined);
      stopDrawing(); coordinateDraft = false;
      const changed = restored.map(record => { const existing = records.find(image => image.id === record.id); Object.assign(existing, record); return existing; });
      const migrated = core.ensureCaptureGroups(records);
      syncSharedAnnotator();
      await persist([...new Set([...changed, ...migrated])]); selectImage(activeId || records[0]?.id); message(`Restored ${changed.length} annotations by matching image checksums. Independent review remains pending.`);
    } catch (error) { message(`Could not restore: ${error.message}`); }
  });
  $("batch-export").addEventListener("click", async () => {
    $("batch-export").disabled = true;
    try {
      if (coordinateDraft) throw new Error("Apply the coordinate edits and mark the image labelled again before exporting.");
      const prepared = core.prepareExport(records), encoder = new TextEncoder();
      const entries = prepared.files.map(file => ({ name: file.name, data: encoder.encode(file.text) }));
      message(`Preparing ${prepared.images.length} finished photographs and labels…`);
      for (const image of prepared.images) entries.push({ name: image.name, data: new Uint8Array(await image.record.blob.arrayBuffer()) });
      download(new Blob(core.zipParts(entries), { type: "application/zip" }), "hide-the-duck-annotations.zip");
      message(`Exported ${prepared.images.length} finished images and matching labels. Reviews are pending.${prepared.ready ? " Set data.yaml path to the extracted folder before training." : " Capture-group splits and both train/validation sets are required before training."}`);
    } catch (error) { message(`Export stopped: ${error.message}`); }
    finally { refreshQueue(); }
  });
  new ResizeObserver(fitImage).observe($("batch-image-stage"));
  window.addEventListener("beforeunload", event => {
    if (coordinateDraft || importing || saveCount || storageFailed && records.length) { event.preventDefault(); event.returnValue = ""; }
  });
  async function initialise() {
    $("batch-upload").disabled = true;
    try {
      const request = indexedDB.open("hide-the-duck-annotation-v1", 1);
      request.onupgradeneeded = () => request.result.createObjectStore("images", { keyPath: "id" });
      database = await requestValue(request);
      const stored = await requestValue(database.transaction("images", "readonly").objectStore("images").getAll());
      if (stored.length) {
        core.validateProject(core.project(stored));
        if (stored.some(record => !(record.blob instanceof Blob))) throw new Error("Stored photographs are unavailable.");
        records.push(...stored);
        const migrated = core.ensureCaptureGroups(records); if (migrated.length) await persist(migrated);
        syncSharedAnnotator();
        let previous = null; try { previous = localStorage.getItem("hide-duck-active-image"); } catch { /* Optional. */ }
        selectImage(records.some(record => record.id === previous) ? previous : records[0].id);
        message(`Restored ${records.length} photographs and their annotations from this browser. Save a project JSON backup before clearing browser data.`);
      }
    } catch {
      database = null; storageFailed = true;
      message("Browser storage is unavailable. You can still annotate, but keep this tab open and download your project JSON and YOLO ZIP before leaving.");
    } finally { $("batch-upload").disabled = false; storageStatus(); refreshQueue(); }
  }
  initialise();
})();
