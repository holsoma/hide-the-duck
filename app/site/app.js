/* Browser-only annotation drafts and a viewer for recorded project evidence. */
"use strict";

const byId = (id) => document.getElementById(id);
const siteBase = new URL("./", document.baseURI);
const staticSite = document.documentElement.dataset.siteMode === "static";
const siteUrl = (path) => new URL(path.replace(/^\/+/, ""), siteBase).href;
const documentUrl = (path) => siteUrl(staticSite ? `source-docs/${path}.txt` : `docs/${path}`);
const state = {
  stage: "raw", custom: false, imageUrl: siteUrl("evidence/raw-image.jpg"),
  name: "duck-smoke.jpg", width: 1448, height: 1086,
  box: [481, 353, 918, 831], imageAvailable: true, drawing: false,
  status: null, report: null, uploadVersion: 0,
};
const image = byId("process-image");
const layer = byId("annotation-layer");
const boxElement = byId("annotation-box");
const coordinateInputs = ["box-x-min", "box-y-min", "box-x-max", "box-y-max"].map(byId);
const tabs = [...document.querySelectorAll("[data-stage]")];
let drag = null;

function setFacts(target, entries) {
  target.replaceChildren();
  entries.forEach(([term, definition]) => {
    const row = document.createElement("div");
    const dt = document.createElement("dt");
    const dd = document.createElement("dd");
    dt.textContent = term;
    dd.textContent = definition;
    row.append(dt, dd);
    target.append(row);
  });
}
function validBox(box) {
  return state.imageAvailable && box && box.every(Number.isFinite)
    && box[0] >= 0 && box[1] >= 0 && box[2] <= state.width && box[3] <= state.height
    && box[2] > box[0] && box[3] > box[1];
}
function yoloLabel(box) {
  return "0 " + [
    (box[0] + box[2]) / (2 * state.width), (box[1] + box[3]) / (2 * state.height),
    (box[2] - box[0]) / state.width, (box[3] - box[1]) / state.height,
  ].map((value) => value.toFixed(6)).join(" ");
}
function renderBox(updateInputs = true) {
  const valid = validBox(state.box);
  boxElement.hidden = !valid;
  byId("export-label").disabled = !valid;
  byId("draw-box").disabled = !state.imageAvailable;
  byId("yolo-label").textContent = valid ? yoloLabel(state.box) : "Draw a box to prepare a draft label.";
  if (valid) {
    const [x1, y1, x2, y2] = state.box;
    Object.assign(boxElement.style, {
      left: `${x1 / state.width * 100}%`, top: `${y1 / state.height * 100}%`,
      width: `${(x2 - x1) / state.width * 100}%`, height: `${(y2 - y1) / state.height * 100}%`,
    });
  }
  if (updateInputs) coordinateInputs.forEach((input, index) => { input.value = state.box ? state.box[index] : ""; });
  coordinateInputs.forEach((input, index) => {
    input.max = index % 2 === 0 ? state.width : state.height;
    input.disabled = !state.imageAvailable;
  });
}
function changeImage(url, alt) {
  if (image.getAttribute("src") !== url) image.src = url;
  image.alt = alt;
  image.width = state.width;
  image.height = state.height;
  byId("image-frame").style.aspectRatio = `${state.width} / ${state.height}`;
  image.hidden = !state.imageAvailable;
  byId("image-empty").hidden = state.imageAvailable;
}
function setStage(stage, focus = false) {
  if (drag) {
    if (layer.hasPointerCapture(drag.pointerId)) layer.releasePointerCapture(drag.pointerId);
    drag = null;
  }
  state.stage = stage;
  state.drawing = false;
  layer.classList.remove("is-drawing");
  byId("draw-box").textContent = "Draw a new box";
  tabs.forEach((tab) => {
    const active = tab.dataset.stage === stage;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    if (active && focus) tab.focus();
  });
  byId("stage-panel").setAttribute("aria-labelledby", `tab-${stage}`);
  byId("annotation-controls").hidden = stage !== "annotation";
  layer.hidden = stage !== "annotation" || !state.imageAvailable;
  byId("detection-note").hidden = stage !== "detection" || state.custom || !state.status?.smoke?.available;
  const recorded = stage === "detection" && !state.custom && state.status?.smoke?.prediction_available;
  changeImage(recorded ? siteUrl("evidence/smoke-prediction.jpg") : state.imageUrl,
    recorded ? "Recorded general detector boxes for a plant, vase, chair and table; no rubber duck detection" : `Photograph preview: ${state.name}`);
  byId("image-name").textContent = recorded ? "prediction.jpg / recorded smoke run" : state.name;
  byId("image-dimensions").textContent = `${state.width} × ${state.height}`;
  const title = byId("stage-title");
  const description = byId("stage-description");
  const status = byId("stage-status");
  const docButton = byId("stage-document");
  if (stage === "raw") {
    status.textContent = state.custom ? "BROWSER PREVIEW" : "LOCAL SAMPLE";
    title.textContent = "Original photograph";
    description.textContent = "Keep the original image and record its source, scene group and conditions before labelling.";
    setFacts(byId("stage-facts"), [["Image source", state.custom ? "Chosen in this browser" : "Local sample"], ["Dataset split", "Not assigned"], ["Review status", "Awaiting review"]]);
    docButton.dataset.document = "data-guide.md";
    docButton.textContent = "Read the data guide ↗";
  } else if (stage === "annotation") {
    status.textContent = "DRAFT, NOT REVIEWED";
    title.textContent = "Draft duck annotation";
    description.textContent = "Use a tight box around the visible duck. Keep the same box rule across clear and occluded images. A reviewer must check each label.";
    byId("annotation-instructions").textContent = state.custom
      ? "Draw a box around the visible duck, or enter its pixel coordinates. No annotation was supplied with this image."
      : "This example box is a draft. Drag a new box on the image, or edit its pixel coordinates below.";
    setFacts(byId("stage-facts"), [["Class", "0 / duck"], ["Box convention", "Visible extent"], ["Review status", "Draft only"]]);
    docButton.dataset.document = "data-guide.md";
    docButton.textContent = "Read the box rules ↗";
    renderBox();
  } else {
    status.textContent = state.custom ? "LIVE INFERENCE NOT CONNECTED" : recorded ? "RECORDED ENVIRONMENT CHECK" : "RECORDED OUTPUT UNAVAILABLE";
    title.textContent = state.custom ? "Uploaded photograph without predictions" : "Recorded general-detector output";
    description.textContent = state.custom
      ? "Your image stays in this browser. A trained duck model and an inference endpoint are still required to make predictions."
      : "This saved general-detector run checks the environment. The first duck baseline uses 55 reviewed photographs; open the detector page to test its saved checkpoint.";
    const report = state.report;
    setFacts(byId("stage-facts"), state.custom
      ? [["Model", "Not connected"], ["Predictions", "Not run"], ["Image upload", "Browser only"]]
      : [["Checkpoint", report?.checkpoint || "No report available"], ["Duck baseline", "Separate 55-image pilot"], ["Saved detections", report ? String(report.detections) : "Unavailable"], ["Run incl. initialisation", Number.isFinite(report?.elapsed_ms_including_initialisation) ? `${(report.elapsed_ms_including_initialisation / 1000).toFixed(2)} s` : "Unavailable"]]);
    docButton.dataset.document = "research-phases.md";
    docButton.textContent = "Read the baseline research phase ↗";
  }
}
tabs.forEach((tab, index) => {
  tab.addEventListener("click", () => setStage(tab.dataset.stage));
  tab.addEventListener("keydown", (event) => {
    let next;
    if (event.key === "ArrowRight") next = (index + 1) % tabs.length;
    if (event.key === "ArrowLeft") next = (index + tabs.length - 1) % tabs.length;
    if (event.key === "Home") next = 0;
    if (event.key === "End") next = tabs.length - 1;
    if (next !== undefined) { event.preventDefault(); setStage(tabs[next].dataset.stage, true); }
  });
});
image.addEventListener("error", () => {
  image.hidden = true;
  byId("image-empty").hidden = false;
  layer.hidden = true;
  byId("upload-message").textContent = "The requested image is unavailable. Choose a local JPEG or PNG to continue.";
  if (state.stage !== "detection") { state.imageAvailable = false; renderBox(); }
});
image.addEventListener("load", () => { image.hidden = false; byId("image-empty").hidden = true; });

coordinateInputs.forEach((input) => input.addEventListener("input", () => {
  state.box = coordinateInputs.map((field) => field.value === "" ? NaN : Math.round(Number(field.value)));
  byId("box-error").textContent = validBox(state.box) ? "" : "Use coordinates inside the image. Each maximum must be larger than its minimum.";
  renderBox(false);
}));
byId("draw-box").addEventListener("click", () => {
  if (!state.imageAvailable) return;
  state.drawing = !state.drawing;
  layer.classList.toggle("is-drawing", state.drawing);
  byId("draw-box").textContent = state.drawing ? "Drag on the image" : "Draw a new box";
  byId("box-error").textContent = state.drawing ? "Drag from one corner of the visible duck to the opposite corner." : "";
});
function imagePoint(event) {
  const rect = layer.getBoundingClientRect();
  return [
    Math.round(Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width)) * state.width),
    Math.round(Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height)) * state.height),
  ];
}
layer.addEventListener("pointerdown", (event) => {
  if (!state.drawing || event.button !== 0) return;
  event.preventDefault();
  drag = { start: imagePoint(event), previous: state.box?.slice(), pointerId: event.pointerId };
  layer.setPointerCapture(event.pointerId);
});
layer.addEventListener("pointermove", (event) => {
  if (!drag || drag.pointerId !== event.pointerId) return;
  const point = imagePoint(event);
  state.box = [Math.min(drag.start[0], point[0]), Math.min(drag.start[1], point[1]), Math.max(drag.start[0], point[0]), Math.max(drag.start[1], point[1])];
  renderBox();
});
function endDrag(event, cancelled) {
  if (!drag || drag.pointerId !== event.pointerId) return;
  if (cancelled || !validBox(state.box) || state.box[2] - state.box[0] < 4 || state.box[3] - state.box[1] < 4) {
    state.box = drag.previous;
    byId("box-error").textContent = "The box was too small or cancelled. Your previous draft is unchanged.";
  } else byId("box-error").textContent = "Draft box updated. Review it before adding it to a dataset.";
  drag = null;
  state.drawing = false;
  layer.classList.remove("is-drawing");
  byId("draw-box").textContent = "Draw a new box";
  renderBox();
}
layer.addEventListener("pointerup", (event) => endDrag(event, false));
layer.addEventListener("pointercancel", (event) => endDrag(event, true));
byId("export-label").addEventListener("click", () => {
  if (!validBox(state.box)) return;
  const url = URL.createObjectURL(new Blob([yoloLabel(state.box) + "\n"], { type: "text/plain;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = state.name.replace(/\.[^.]+$/, "") + ".txt";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  byId("box-error").textContent = "Draft YOLO label exported. Class 0 is duck; this label still needs review.";
});
byId("image-upload").addEventListener("change", (event) => {
  const file = event.target.files?.[0];
  event.target.value = "";
  if (!file) return;
  const version = ++state.uploadVersion;
  const message = byId("upload-message");
  if (!["image/jpeg", "image/png"].includes(file.type)) { message.textContent = "Choose a JPEG or PNG image."; return; }
  if (file.size > 8 * 1024 * 1024) { message.textContent = "This file is larger than 8 MB. Choose a smaller image."; return; }
  const url = URL.createObjectURL(file);
  const preview = new Image();
  preview.onload = () => {
    if (version !== state.uploadVersion) { URL.revokeObjectURL(url); return; }
    if (preview.naturalWidth * preview.naturalHeight > 24000000) {
      URL.revokeObjectURL(url); message.textContent = "This image exceeds 24 million pixels. Resize it before previewing."; return;
    }
    if (state.custom) URL.revokeObjectURL(state.imageUrl);
    Object.assign(state, { custom: true, imageUrl: url, name: file.name, width: preview.naturalWidth, height: preview.naturalHeight, box: null, imageAvailable: true });
    byId("box-error").textContent = "";
    message.textContent = "Preview loaded. Nothing was sent to the server. Open Annotation to draw a draft box.";
    setStage("raw");
  };
  preview.onerror = () => { URL.revokeObjectURL(url); if (version === state.uploadVersion) message.textContent = "This file could not be decoded as an image. Choose another JPEG or PNG."; };
  preview.src = url;
});
byId("reset-sample").addEventListener("click", () => {
  ++state.uploadVersion;
  if (state.custom) URL.revokeObjectURL(state.imageUrl);
  Object.assign(state, { custom: false, imageUrl: siteUrl("evidence/raw-image.jpg"), name: "duck-smoke.jpg", width: 1448, height: 1086, box: [481, 353, 918, 831], imageAvailable: state.status?.smoke?.raw_image_available ?? true });
  byId("upload-message").textContent = "Local sample restored.";
  byId("box-error").textContent = "";
  setStage("raw");
});

const candidates = [
  { id: "00", seed: 11, name: "Occlusion", decision: "reject", prompt: "one yellow rubber duck partially hidden behind a ceramic mug on a kitchen table", seconds: 24.409, checks: ["No", "No", "No", "No"] },
  { id: "01", seed: 12, name: "Clutter", decision: "reject", prompt: "one small yellow rubber duck among cluttered stationery and household objects", seconds: 22.475, checks: ["Yes", "Yes", "Yes", "No"] },
  { id: "02", seed: 13, name: "Small target", decision: "accept", prompt: "a tiny yellow rubber duck far away on a large tabletop, wide viewpoint", seconds: 22.491, checks: ["Yes", "Yes", "Yes", "Yes"] },
  { id: "03", seed: 14, name: "Viewpoint", decision: "accept", prompt: "a yellow rubber duck photographed from a low rear three-quarter viewpoint", seconds: 22.492, checks: ["Yes", "Yes", "Yes", "Yes"] },
  { id: "04", seed: 15, name: "Distractors", decision: "reject", prompt: "a yellow rubber duck beside a duck drawing and a yellow non-duck object", seconds: 22.494, checks: ["No", "No", "No", "No"] },
];
function candidateUrl(candidate) { return siteUrl(`evidence/candidates/${candidate.id}.png`); }
function candidateAvailable(candidate) {
  return state.status?.candidates?.find((entry) => entry.id === candidate.id)?.available ?? true;
}
function missingCandidateImage() {
  const placeholder = document.createElement("span");
  placeholder.className = "candidate-missing";
  placeholder.textContent = "Image unavailable in this checkout";
  return placeholder;
}
function showCandidate(candidate) {
  byId("candidate-title").textContent = `Candidate ${candidate.id} / ${candidate.name}`;
  const candidateImage = byId("candidate-image");
  const available = candidateAvailable(candidate);
  candidateImage.hidden = !available;
  byId("candidate-unavailable").hidden = available;
  if (available) candidateImage.src = candidateUrl(candidate);
  else candidateImage.removeAttribute("src");
  byId("candidate-image").alt = `LlamaGen feasibility output for ${candidate.name.toLowerCase()}, seed ${candidate.seed}`;
  byId("candidate-decision").textContent = candidate.decision === "accept" ? "ACCEPTED IN FEASIBILITY REVIEW" : "REJECTED IN FEASIBILITY REVIEW";
  byId("candidate-prompt").textContent = `Requested: ${candidate.prompt}`;
  byId("candidate-review-note").textContent = "A recorded feasibility decision. This candidate is not approved detector-training data.";
  setFacts(byId("candidate-facts"), [
    ["Seed", String(candidate.seed)], ["Generation time", `${candidate.seconds.toFixed(3)} s`],
    ...["Recognisable duck", "Box can be labelled", "Plausible image", "Intended hard case"].map((label, index) => [label, candidate.checks[index]]),
  ]);
  byId("candidate-dialog").showModal();
}
function renderGallery(filter = "all") {
  const gallery = byId("candidate-gallery");
  gallery.replaceChildren();
  document.querySelectorAll("[data-filter]").forEach((button) => button.setAttribute("aria-pressed", String(button.dataset.filter === filter)));
  candidates.filter((candidate) => filter === "all" || candidate.decision === filter).forEach((candidate) => {
    const card = document.createElement("button");
    card.className = "candidate-card";
    card.setAttribute("aria-label", `View candidate ${candidate.id}, ${candidate.name}, ${candidate.decision === "accept" ? "accepted" : "rejected"}`);
    const preview = document.createElement("img");
    preview.src = candidateUrl(candidate);
    preview.alt = `Generated ${candidate.name.toLowerCase()} candidate`;
    preview.loading = "lazy";
    preview.width = 256; preview.height = 256;
    const caption = document.createElement("span");
    caption.className = "candidate-caption";
    caption.textContent = `${candidate.id} / ${candidate.name}`;
    const decision = document.createElement("span");
    decision.className = "candidate-meta";
    const result = document.createElement("span");
    result.className = candidate.decision === "accept" ? "recorded-accept" : "";
    result.textContent = candidate.decision === "accept" ? "Accepted" : "Rejected";
    const seed = document.createElement("span"); seed.textContent = `Seed ${candidate.seed}`;
    decision.append(result, seed);
    preview.addEventListener("error", () => preview.replaceWith(missingCandidateImage()));
    card.append(candidateAvailable(candidate) ? preview : missingCandidateImage(), caption, decision);
    card.addEventListener("click", () => showCandidate(candidate));
    gallery.append(card);
  });
}
renderGallery();
byId("candidate-image").addEventListener("error", () => {
  byId("candidate-image").hidden = true;
  byId("candidate-unavailable").hidden = false;
});
document.querySelectorAll("[data-filter]").forEach((button) => button.addEventListener("click", () => renderGallery(button.dataset.filter)));

const experimentDescriptions = {
  "llamagen-xl-stage2-512:partial-occlusion": "A yellow duckling's head and neck emerge from a cream and yellow cup on a dark table.",
  "llamagen-xl-stage2-512:small-clutter": "A yellow duckling stands among small white and yellow objects on a desk.",
  "llamagen-xl-stage2-512:distant-target": "Several yellow duck shapes sit on a yellow tabletop with water and a distant shoreline behind them.",
  "llamagen-xl-stage2-512:unusual-viewpoint": "A yellow duck head rises from a broad yellow surface beside grey metal rails.",
  "llamagen-xl-stage2-512:duck-like-distractor": "A collage combines duck figures, lemons, lemon slices and blocks of text.",
  "llamagen-xl-stage2-512-prompt-v2:partial-occlusion": "A close-up yellow duck face has large black eyes and an orange bill, with containers behind it.",
  "llamagen-xl-stage2-512-prompt-v2:small-clutter": "A large yellow duck figure faces forward on a grey surface, with white drawers behind it.",
  "llamagen-xl-stage2-512-prompt-v2:distant-target": "A yellow duck figure with a broad rounded body faces forward against a white background.",
  "llamagen-xl-stage2-512-prompt-v2:unusual-viewpoint": "A yellow duck figure with black eyes and a curved bill sits against a white background.",
  "llamagen-xl-stage2-512-prompt-v2:duck-like-distractor": "Two upright duck figures stand behind a yellow, scale-textured duck shape lying on a white surface.",
  "sdxl-ip-adapter-feasibility-retry1:partial-occlusion": "A yellow toy duck with a red bill faces right on a dark reflective surface, with its whole body and reflection visible.",
  "sdxl-ip-adapter-feasibility-retry1:small-clutter": "A yellow toy duck faces slightly left near the centre of a dark reflective surface, with its reflection below.",
  "sdxl-ip-adapter-feasibility-retry1:distant-target": "A yellow toy duck faces right in the lower left of a mostly empty dark scene, with its reflection beneath it.",
  "sdxl-ip-adapter-feasibility-retry1:unusual-viewpoint": "A yellow toy duck faces left on a dark reflective surface, with its whole body visible above its reflection.",
  "sdxl-ip-adapter-feasibility-retry1:duck-like-distractor": "A single yellow toy duck faces left near the centre of a dark reflective surface, with a reflection directly below.",
  "sdxl-ip-adapter-feasibility-retry2:partial-occlusion": "A yellow toy duck with a red bill faces right against a plain light grey background, with its whole body visible.",
  "sdxl-ip-adapter-feasibility-retry2:small-clutter": "A single yellow toy duck faces slightly left near the centre of a plain grey background.",
  "sdxl-ip-adapter-feasibility-retry2:distant-target": "Two yellow toy ducks face right against a plain grey background, a smaller duck on the left and a larger duck lower right.",
  "sdxl-ip-adapter-feasibility-retry2:unusual-viewpoint": "A large yellow toy duck faces slightly left against a plain pale yellow background, with its face, chest and side visible.",
  "sdxl-ip-adapter-feasibility-retry2:duck-like-distractor": "A single yellow toy duck with a red bill faces slightly left against a plain beige background.",
};
function experimentAlt(batch, record) {
  return experimentDescriptions[`${batch.id}:${record.id}`] || `${batch.title}, generated candidate ${record.id}`;
}
function hardCaseLabel(record) {
  const labels = {
    "partial-occlusion": "Partial occlusion", "small-clutter": "Small target in clutter",
    "distant-target": "Small distant target", "unusual-viewpoint": "Unusual viewpoint",
    "duck-like-distractor": "Duck-like distractor",
  };
  return labels[record.id] || String(record.hard_case || record.id).replaceAll("-", " ").replace(/^./, (letter) => letter.toUpperCase());
}
function batchFacts(batch) {
  const settings = batch.settings || {};
  const metadata = batch.metadata || {};
  const facts = [];
  if (settings.image_size) facts.push(["Resolution", `${settings.image_size} × ${settings.image_size}`]);
  if (settings.width && settings.height) facts.push(["Resolution", `${settings.width} × ${settings.height}`]);
  if (metadata.checkpoint) facts.push(["Checkpoint", metadata.checkpoint]);
  if (metadata.model) facts.push(["Model", metadata.model]);
  if (settings.steps != null) facts.push(["Steps", String(settings.steps)]);
  if (settings.cfg_scale != null || settings.guidance_scale != null) facts.push(["Guidance", String(settings.cfg_scale ?? settings.guidance_scale)]);
  if (settings.ip_adapter_scale != null) facts.push(["IP-Adapter scale", String(settings.ip_adapter_scale)]);
  if (settings.temperature != null) facts.push(["Temperature", String(settings.temperature)]);
  if (settings.top_k != null) facts.push(["Top-k / top-p", `${settings.top_k} / ${settings.top_p ?? "Not recorded"}`]);
  if (metadata.device_used) facts.push(["Recorded device", metadata.device_used]);
  if (metadata.reference_sha256) facts.push(["Reference SHA-256", metadata.reference_sha256]);
  if (metadata.prompt_file_sha256) facts.push(["Prompt file SHA-256", metadata.prompt_file_sha256]);
  return facts;
}
function showExperimentCandidate(batch, record) {
  const label = hardCaseLabel(record);
  byId("candidate-title").textContent = `${batch.title} / ${label}`;
  const preview = byId("candidate-image");
  preview.hidden = !record.available;
  byId("candidate-unavailable").hidden = Boolean(record.available);
  if (record.available && record.image_url) preview.src = siteUrl(record.image_url);
  else preview.removeAttribute("src");
  preview.alt = experimentAlt(batch, record);
  byId("candidate-decision").textContent = "INDEPENDENT REVIEW PENDING";
  byId("candidate-prompt").textContent = `Requested: ${record.prompt || "Prompt not recorded"}`;
  setFacts(byId("candidate-facts"), [
    ["Seed", String(record.seed ?? "Not recorded")],
    ["Generation time", Number.isFinite(record.generation_seconds) ? `${record.generation_seconds.toFixed(3)} s` : "Not recorded"],
    ["Requested hard case", label], ...batchFacts(batch),
  ]);
  byId("candidate-review-note").textContent = "Raw experiment candidate. Independent validity checks and annotations are pending. Not approved training data.";
  byId("candidate-dialog").showModal();
  byId("candidate-dialog").scrollTop = 0;
}
function renderExperimentBatch(batch) {
  const section = document.createElement("section");
  section.className = "experiment-batch";
  section.id = batch.id;
  const header = document.createElement("div"); header.className = "batch-heading";
  const heading = document.createElement("h3"); heading.textContent = batch.title;
  const count = document.createElement("span"); count.className = "mono batch-count";
  count.textContent = batch.record_count ? `${batch.image_count} / ${batch.record_count} IMAGES AVAILABLE` : "MANIFEST ONLY";
  header.append(heading, count); section.append(header);
  const settings = batch.settings || {};
  const summary = document.createElement("p"); summary.className = "batch-settings";
  summary.textContent = batch.family === "llamagen512"
    ? `${settings.image_size ?? "Unknown"} px · Guidance ${settings.cfg_scale ?? "not recorded"} · Temperature ${settings.temperature ?? "not recorded"} · Top-k ${settings.top_k ?? "not recorded"}`
    : `${settings.width ?? "Unknown"} px · ${settings.steps ?? "Unknown"} steps · Guidance ${settings.guidance_scale ?? "not recorded"} · IP-Adapter ${settings.ip_adapter_scale ?? "not recorded"}`;
  section.append(summary);
  if (batch.metadata?.reference_sha256) {
    const reference = document.createElement("p"); reference.className = "batch-reference";
    reference.textContent = `Reference SHA-256: ${batch.metadata.reference_sha256.slice(0, 12)}…`;
    section.append(reference);
  }
  if (batch.records?.length) {
    const gallery = document.createElement("div"); gallery.className = "candidate-gallery";
    gallery.setAttribute("aria-label", batch.title);
    batch.records.forEach((record) => {
      const card = document.createElement("button"); card.className = "candidate-card";
      const label = hardCaseLabel(record);
      card.setAttribute("aria-label", `View ${batch.title}, ${label}, review pending`);
      if (record.available && record.image_url) {
        const photo = document.createElement("img"); photo.src = siteUrl(record.image_url);
        photo.alt = experimentAlt(batch, record);
        photo.loading = "lazy"; photo.width = settings.image_size || settings.width || 512; photo.height = settings.image_size || settings.height || 512;
        photo.addEventListener("error", () => photo.replaceWith(missingCandidateImage()));
        card.append(photo);
      } else card.append(missingCandidateImage());
      const caption = document.createElement("span"); caption.className = "candidate-caption"; caption.textContent = label;
      const meta = document.createElement("span"); meta.className = "candidate-meta";
      const review = document.createElement("span"); review.textContent = "Unreviewed";
      const seed = document.createElement("span"); seed.textContent = `Seed ${record.seed ?? "?"}`;
      meta.append(review, seed); card.append(caption, meta);
      card.addEventListener("click", () => showExperimentCandidate(batch, record));
      gallery.append(card);
    });
    section.append(gallery);
  } else {
    const empty = document.createElement("p"); empty.className = "batch-empty";
    empty.textContent = `No candidate images or records were uploaded for this attempt. The saved manifest says “${batch.manifest_status}”; this is a historical record, not a live process status.`;
    section.append(empty);
  }
  if (!["missing", "invalid"].includes(batch.manifest_status)) {
    const manifest = document.createElement("a"); manifest.className = "text-link batch-manifest";
    manifest.href = siteUrl(batch.manifest_url); manifest.target = "_blank"; manifest.rel = "noreferrer";
    manifest.textContent = "Open recorded settings ↗"; section.append(manifest);
  }
  return section;
}
async function loadExperiments() {
  const families = { llamagen512: byId("llamagen512-batches"), sdxl: byId("sdxl-batches") };
  try {
    const response = await fetch(siteUrl(staticSite ? "experiment-evidence.json" : "api/experiments"));
    if (!response.ok) throw new Error("unavailable");
    const evidence = await response.json();
    Object.values(families).forEach((container) => container.replaceChildren());
    evidence.batches.forEach((batch) => families[batch.family]?.append(renderExperimentBatch(batch)));
  } catch {
    Object.values(families).forEach((container) => { container.textContent = "The uploaded experiment evidence is unavailable in this copy of the site. Read the trial record for its documented status."; });
  }
}

function showFluxCandidate(record) {
  byId("candidate-title").textContent = `FLUX.2 Klein / ${record.condition}`;
  const preview = byId("candidate-image");
  preview.hidden = false;
  preview.src = siteUrl(record.image);
  preview.alt = record.caption;
  byId("candidate-unavailable").hidden = true;
  byId("candidate-decision").textContent = "UPLOADED OUTPUT / REVIEW PENDING";
  byId("candidate-prompt").textContent = `Branch prompt for this scene: ${record.prompt}`;
  setFacts(byId("candidate-facts"), [
    ["Uploaded image", `${record.width} × ${record.height} JPEG`],
    ["Reference", "Same reference duck image for all five outputs"],
  ]);
  const observations = Array.isArray(record.observations) ? record.observations.join(" ") : record.caption;
  byId("candidate-review-note").textContent = `Visual notes: ${observations} Formal validity review and bounding-box annotation are pending.`;
  byId("candidate-dialog").showModal();
  byId("candidate-dialog").scrollTop = 0;
}

async function loadFluxEvidence() {
  const gallery = byId("flux2-gallery");
  if (!gallery) return;
  try {
    const response = await fetch(siteUrl("assets/flux2-klein/evidence.json"));
    if (!response.ok) throw new Error("unavailable");
    const evidence = await response.json();
    if (!Array.isArray(evidence.images) || evidence.images.length !== 5) throw new Error("invalid evidence");
    const cards = evidence.images.map((record) => {
      if (!/^assets\/flux2-klein\/[a-z0-9-]+\.jpg$/.test(record.image)) throw new Error("invalid image");
      const card = document.createElement("button");
      card.type = "button"; card.className = "candidate-card";
      card.setAttribute("aria-label", `Inspect FLUX.2 Klein, ${record.condition}`);
      card.setAttribute("aria-haspopup", "dialog");
      const photo = document.createElement("img");
      photo.src = siteUrl(record.image); photo.alt = record.caption;
      photo.loading = "lazy"; photo.width = record.width; photo.height = record.height;
      photo.addEventListener("error", () => photo.replaceWith(missingCandidateImage()));
      const caption = document.createElement("span");
      caption.className = "candidate-caption"; caption.textContent = record.condition;
      const note = document.createElement("span");
      note.className = "flux-observation"; note.textContent = record.caption;
      const review = document.createElement("span");
      review.className = "candidate-meta"; review.textContent = "Review pending";
      card.append(photo, caption, note, review);
      card.addEventListener("click", () => showFluxCandidate(record));
      return card;
    });
    gallery.replaceChildren(...cards);
  } catch {
    gallery.textContent = "The FLUX.2 images could not be loaded. Refresh the page to try again.";
  }
}

const documentLabels = {
  "occlusion-experiment.md": "Synthetic-only training and real-image evaluation",
  "synthetic-finetuning.md": "Fine-tune on 55 and 100 synthetic images",
  "diagnostic-workflow.md": "Diagnostic-led retraining", "collection-plan.md": "Collection and execution plan", "generation-rationale.md": "Generation rationale", "research-phases.md": "Research phases", "data-guide.md": "Data and annotation guide",
  "experiments.md": "Training experiment procedure", "evaluation.md": "Evaluation protocol",
  "deployment.md": "Deployment plan", "related-work.md": "Related work",
  "generator-evidence.md": "Uploaded generator evidence",
  "experiments/flux2-occlusion-pilot-20261022-review/results.md": "FLUX.2 occlusion pilot review",
  "experiments/week1-llamagen-feasibility/results.md": "LlamaGen 256 px trial",
  "experiments/llamagen-512-feasibility/results.md": "LlamaGen 512 px trial",
  "experiments/sdxl-image-conditioned-feasibility/results.md": "SDXL feasibility trial",
};
function appendInline(element, text, sourcePath) {
  // Render source text through DOM nodes. Never execute HTML from project documents.
  const pattern = /\[([^\]]+)\]\(([^)]+)\)|\*\*([^*]+)\*\*|`([^`]+)`/g;
  let offset = 0;
  for (const match of text.matchAll(pattern)) {
    element.append(document.createTextNode(text.slice(offset, match.index)));
    if (match[1]) {
      let target;
      let internalDocument = null;
      try {
        const sourceFile = sourcePath.startsWith("experiments/") ? sourcePath : `docs/${sourcePath}`;
        target = new URL(match[2], new URL(sourceFile, siteBase));
        if (target.origin === siteBase.origin && target.pathname.startsWith(siteBase.pathname)) {
          const file = decodeURIComponent(target.pathname.slice(siteBase.pathname.length));
          const documentPath = file.startsWith("docs/") ? file.slice(5) : file.startsWith("experiments/") ? file : null;
          const available = state.status?.documents?.some((document) => document.path === documentPath)
            || Object.hasOwn(documentLabels, documentPath || "");
          if (documentPath && available) {
            internalDocument = documentPath;
            const hash = target.hash;
            target = new URL(documentUrl(documentPath));
            target.hash = hash;
          } else target = null;
        }
      } catch { target = null; }
      if (target && ["http:", "https:"].includes(target.protocol)) {
        const anchor = document.createElement("a");
        anchor.textContent = match[1]; anchor.href = target.href;
        anchor.target = "_blank"; anchor.rel = "noreferrer";
        if (internalDocument) {
          anchor.addEventListener("click", (event) => { event.preventDefault(); showDocument(internalDocument, target.hash.slice(1)); });
        }
        element.append(anchor);
      } else element.append(document.createTextNode(match[1]));
    } else {
      const node = document.createElement(match[3] ? "strong" : "code");
      node.textContent = match[3] || match[4]; element.append(node);
    }
    offset = match.index + match[0].length;
  }
  element.append(document.createTextNode(text.slice(offset)));
}
function renderMarkdown(text, target, sourcePath) {
  target.replaceChildren();
  const lines = text.replaceAll("\r", "").replaceAll("\u2014", " - ").split("\n");
  let paragraph = [], list = null, code = null, table = null;
  function flush() {
    if (paragraph.length) {
      const p = document.createElement("p"); appendInline(p, paragraph.join(" "), sourcePath); target.append(p); paragraph = [];
    }
    list = null; table = null;
  }
  for (const line of lines) {
    if (line.startsWith("```")) {
      flush();
      if (code) { target.append(code); code = null; } else code = document.createElement("pre");
      continue;
    }
    if (code) { code.textContent += line + "\n"; continue; }
    if (!line.trim()) { flush(); continue; }
    const heading = line.match(/^(#{1,6})\s+(.+)$/);
    if (heading) {
      flush();
      const node = document.createElement(`h${Math.min(heading[1].length + 1, 4)}`);
      node.id = heading[2].toLowerCase().replace(/[^a-z0-9 -]/g, "").replace(/\s+/g, "-");
      appendInline(node, heading[2], sourcePath); target.append(node); continue;
    }
    const item = line.match(/^\s*(?:[-*]|\d+\.)\s+(.+)$/);
    if (item) {
      if (paragraph.length) flush();
      if (!list) { list = document.createElement(/^\s*\d/.test(line) ? "ol" : "ul"); target.append(list); }
      const li = document.createElement("li"); appendInline(li, item[1], sourcePath); list.append(li); continue;
    }
    if (line.startsWith("|")) {
      if (paragraph.length) flush();
      if (/^\|[\s:|-]+\|$/.test(line)) continue;
      if (!table) {
        const wrapper = document.createElement("div"); wrapper.className = "document-table-wrapper";
        table = document.createElement("table"); wrapper.append(table); target.append(wrapper);
      }
      const row = document.createElement("tr");
      line.replace(/^\||\|$/g, "").split("|").forEach((cell) => {
        const node = document.createElement(table.children.length ? "td" : "th"); appendInline(node, cell.trim(), sourcePath); row.append(node);
      });
      table.append(row); continue;
    }
    list = null; table = null; paragraph.push(line);
  }
  flush();
  if (code) target.append(code);
}
let documentRequest = 0;
async function showDocument(path, anchorId = "") {
  const request = ++documentRequest;
  const dialog = byId("document-dialog");
  byId("document-title").textContent = documentLabels[path] || path.split("/").pop().replace(/\.md$/, "").replaceAll("-", " ");
  byId("document-content").textContent = "Loading the project document…";
  byId("document-source").href = documentUrl(path);
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
  try {
    const response = await fetch(documentUrl(path));
    if (!response.ok) throw new Error("unavailable");
    const text = await response.text();
    if (request !== documentRequest) return;
    renderMarkdown(text, byId("document-content"), path);
    if (anchorId) [...byId("document-content").querySelectorAll("[id]")].find((node) => node.id === anchorId)?.scrollIntoView();
  } catch {
    if (request === documentRequest) byId("document-content").textContent = "This source document is unavailable in this copy of the site.";
  }
}
document.querySelectorAll("[data-document]").forEach((button) => button.addEventListener("click", () => showDocument(button.dataset.document)));
document.querySelectorAll("[data-close-dialog]").forEach((button) => button.addEventListener("click", () => button.closest("dialog").close()));
document.querySelectorAll("dialog").forEach((dialog) => dialog.addEventListener("click", (event) => {
  const rect = dialog.getBoundingClientRect();
  if (event.target === dialog && (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom)) dialog.close();
}));
async function loadCollection() {
  try {
    const response = await fetch(siteUrl("assets/collection.json"), {cache: "no-cache"});
    if (!response.ok) throw new Error("unavailable");
    const collection = await response.json();
    DuckGallery.mount(byId("gallery-track"), collection.gallery, {siteUrl});
    const matrix = byId("coverage-matrix"); matrix.replaceChildren();
    collection.matrix.forEach((entry) => {
      const row = document.createElement("tr");
      const label = document.createElement("th"); label.scope = "row"; label.textContent = entry.condition;
      const rule = document.createElement("td"); rule.textContent = entry.rule; row.append(label, rule);
      ["train", "validation", "test"].forEach((split) => {
        const cell = document.createElement("td");
        const count = entry.counts?.[split];
        cell.textContent = Number.isInteger(count) && count >= 0 ? String(count) : "Pending";
        row.append(cell);
      });
      matrix.append(row);
    });
  } catch {
    DuckGallery.mount(byId("gallery-track"), [], {siteUrl});
    const row = document.createElement("tr"); const cell = document.createElement("td");
    cell.colSpan = 5; cell.textContent = "Collection coverage is pending a reviewed split manifest.";
    row.append(cell); byId("coverage-matrix").replaceChildren(row);
  }
}

async function loadEvidence() {
  try {
    const response = await fetch(siteUrl(staticSite ? "project-status.json" : "api/status"));
    if (!response.ok) return;
    state.status = await response.json();
    renderGallery(document.querySelector('[data-filter][aria-pressed="true"]')?.dataset.filter || "all");
    if (state.status.smoke?.report_available) {
      const report = await fetch(siteUrl("evidence/smoke-report.json"));
      if (report.ok) state.report = await report.json();
    }
    if (!state.custom) state.imageAvailable = Boolean(state.status.smoke?.raw_image_available);
    setStage(state.stage);
  } catch {
    byId("upload-message").textContent = "The evidence server is unavailable. Browser previews and draft annotation still work.";
  }
}
renderBox();
loadEvidence();
loadCollection();
loadExperiments();
loadFluxEvidence();
