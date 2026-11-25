"use strict";

window.DemoDiagnostics = (() => {
  const assets = "../assets/";
  const categories = {
    "head-occluded":"Head obscured", "body-occluded":"Body obscured",
    "small-target":"Small target", negative:"Duck-free", ordinary:"Ordinary",
    "low-light":"Low light", clutter:"Clutter", "multiple-ducks":"Multiple ducks"
  };
  let collection;
  let camEvidence;
  const pad = number => String(number).padStart(2, "0");
  const code = r => "CG" + pad(r.group) + " · " + pad(r.shot);
  const rawImage = r => assets + "demo-diagnostic/cg" + pad(r.group) + "-" + pad(r.shot) + ".jpg";
  const overlay = r => assets + "diagnostic/b1/" + r.id.slice(0, 16) + ".jpg";

  async function get(path) {
    const response = await fetch(assets + path);
    if (!response.ok) throw Error("Diagnostic evidence unavailable");
    return response.json();
  }
  async function load() {
    const [index, report] = await Promise.all([get("demo-diagnostic/index.json"), get("diagnostic/summary.json")]);
    if (index.dataset_fingerprint !== report.dataset_fingerprint) throw Error("Dataset versions differ");
    const fixed = report.models.B1.fixed;
    const keyed = new Map(fixed.per_image.map(row => [row.image_id, row]));
    const rows = index.photos.map(r => {
      const result = keyed.get(r.id);
      if (!result) throw Error("Missing photo result");
      return {...result, ...r};
    });
    return {rows, names:index.groups, fixed, report};
  }

  function make(tag, text, cls) {
    const el = document.createElement(tag);
    if (text !== undefined) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  }

  function button(label, handler, cls) {
    const el = make("button", label, cls);
    el.type = "button";
    el.addEventListener("click", handler);
    return el;
  }

  function select(parent, title, choices, onChange) {
    const label = make("label", title);
    const input = make("select");
    input.setAttribute("aria-label", title);
    for (const [value, text] of choices) input.add(new Option(text, value));
    label.append(input);
    parent.append(label);
    input.addEventListener("change", onChange);
    return input;
  }

  function groupChoices(data) {
    return data.names.map((name, i) => [String(i + 1), "CG" + pad(i + 1) + " · " + name]);
  }

  function photo(src, alt) {
    const im = new Image();
    im.alt = alt;
    im.src = src;
    return im;
  }

  function counts(r) {
    return r.tp + " found · " + r.fn + " missed · " + r.fp + " false boxes";
  }

  function viewer(root, data) {
    const dialog = make("dialog", undefined, "dd-dialog");
    dialog.setAttribute("aria-label", "Photograph inspection");
    const bar = make("div", undefined, "dd-dialog-bar");
    const heading = make("h3");
    const close = button("Close", () => dialog.close());
    bar.append(heading, close);
    const im = new Image();
    const detail = make("p");
    const footer = make("div", undefined, "dd-dialog-bar");
    let rows, index, results;
    const previous = button("← Previous photo", () => show(index - 1));
    const next = button("Next photo →", () => show(index + 1));
    footer.append(previous, next);
    dialog.append(bar, im, detail, footer);
    root.append(dialog);
    function show(position) {
      if (position < 0 || position >= rows.length) return;
      index = position;
      const r = rows[index];
      heading.textContent = code(r) + " · " + data.names[r.group - 1];
      im.src = results ? overlay(r) : rawImage(r);
      im.alt = categories[r.primary_category] + " in " + data.names[r.group - 1] + (results ? " with saved B1 predictions and human labels" : "");
      detail.textContent = categories[r.primary_category] + " · " + (results ? counts(r) + ". Dotted boxes are annotations. Solid boxes are predictions." : r.objects + " labelled " + (r.objects === 1 ? "duck" : "ducks")) ;
      previous.disabled = index === 0;
      next.disabled = index === rows.length - 1;
    }
    dialog.addEventListener("keydown", e => {
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
        e.preventDefault();
        show(index + (e.key === "ArrowRight" ? 1 : -1));
      }
    });
    return (matching, position, useResults) => {
      rows = matching;
      results = useResults;
      show(position);
      dialog.showModal();
      close.focus();
    };
  }

  function dataset(root, data) {
    const bar = make("div", undefined, "dd-toolbar");
    const picker = select(bar, "Capture group", groupChoices(data), render);
    const tally = make("p", undefined, "dd-count");
    tally.setAttribute("role","status");
    bar.append(tally);
    const grid = make("div", undefined, "dd-contact");
    root.append(bar, grid);
    const open = viewer(root, data);
    function render() {
      const group = Number(picker.value);
      const rows = data.rows.filter(r => r.group === group);
      tally.textContent = rows.length + " photos in this group · 80 across ten groups";
      grid.replaceChildren();
      rows.forEach((r, i) => {
        const b = button("", () => open(rows, i, false), "dd-tile");
        const im = photo(rawImage(r), "");
        const bar = make("span",undefined,"dd-tile-label");
        bar.append(make("small",pad(r.shot)),make("strong",categories[r.primary_category]));
        b.append(im, bar);
        b.setAttribute("aria-label", "Open " + code(r) + ", " + categories[r.primary_category]);
        grid.append(b);
      });
    }
    render();
    root.append(make("p","Each group contains eight planned shots. Some groups share physical settings. Library 1 includes seven digitally recoloured ducks. Independent annotation review is pending.","dd-note"));
  }

  function table(headings, label) {
    const el = make("table",undefined,"dd-table");
    el.setAttribute("aria-label",label);
    const tr = el.createTHead().insertRow();
    for (const title of headings) {
      const th = make("th",title);
      th.scope = "col";
      tr.append(th);
    }
    return {el, body:el.createTBody()};
  }

  function tableRow(body, name, values) {
    const tr = body.insertRow();
    const th = make("th");
    th.scope = "row";
    th.append(name);
    tr.append(th);
    for (const value of values) tr.insertCell().textContent = value;
  }

  function diagnosis(root, data) {
    const {fixed, report} = data;
    const metrics = make("dl",undefined,"dd-metrics");
    for (const [title,value] of [["Ducks found", fixed.overall.tp + " / " + fixed.overall.objects],["Ducks missed",fixed.overall.fn],["False boxes",fixed.overall.fp]]) {
      const group=make("div");
      group.append(make("dt",title),make("dd",value));
      metrics.append(group);
    }
    const {el,body} = table(["Condition","Photos","Ducks found","Misses","False boxes"], "Original B1 diagnostic results by primary condition");
    for (const [key,label] of Object.entries(categories)) {
      const c = fixed.by_category[key];
      tableRow(body,label,[c.images,c.objects ? c.tp + "/" + c.objects : "0 ducks",c.fn,c.fp]);
    }
    const note = make("p", "Original B1 on " + fixed.overall.images + " diagnostic photos at confidence " +
      report.settings.confidence + " and matching IoU " + report.settings.match_iou.toFixed(2) + ". " +
      fixed.overall.false_positive_negative_images + " of " + fixed.overall.negative_images + " duck-free photos triggered a false alarm.","dd-note");
    const open = viewer(root,data);
    const all = make("details",undefined,"dd-all");
    all.append(make("summary","Inspect individual results · 80 photos"));
    const controls = make("div",undefined,"dd-toolbar");
    const group = select(controls,"Capture group", [["all","All groups"],...groupChoices(data)],render);
    const outcome = select(controls,"Outcome", [["all","All outcomes"],["miss","Missed a duck"],["false","False box"],["clean","No detection errors"]],render);
    const tally = make("p",undefined,"dd-count");
    tally.setAttribute("role","status");
    controls.append(tally);
    const list = table(["Photo","Condition","Found","Missed","False boxes"],"Individual B1 photo results");
    all.append(controls,list.el);
    function render() {
      const visible = data.rows.filter(r => (group.value === "all" || r.group === Number(group.value)) &&
        (outcome.value === "all" || (outcome.value === "miss" && r.fn) || (outcome.value === "false" && r.fp) ||
        (outcome.value === "clean" && !r.fp && !r.fn)));
      tally.textContent = visible.length + " matching " + (visible.length === 1 ? "photo" : "photos");
      list.body.replaceChildren();
      visible.forEach((r,i) => {
        const b=button(code(r),() => open(visible,i,true),"dd-link");
        b.setAttribute("aria-label","Inspect predictions for " + code(r));
        tableRow(list.body,b,[categories[r.primary_category],r.tp,r.fn,r.fp]);
      });
    }
    render();
    root.append(metrics, note, make("h3", "Results by condition", "dd-subheading"), el, all);
  }

  function figure(src, alt, caption) {
    const f = make("figure");
    f.append(photo(src,alt),make("figcaption",caption));
    return f;
  }

  function targetFigure(item, name, heatmap) {
    const frame = make("div", undefined, "dd-target-frame");
    const kind = heatmap ? "Grad-CAM" : "Photograph";
    frame.append(photo(assets + "demo-diagnostic/" + item.case + (heatmap ? "-gradcam.jpg" : "-fragment.jpg"),
      name + " " + kind.toLowerCase() + " crop. " + (item.reported_match
        ? "The solid red B1 detection overlaps the dotted cyan annotation."
        : "The dotted cyan annotation marks the missed target.")));
    const [left, top, right, bottom] = item.crop;
    function box(coords, style) {
      const mark = make("span", undefined, "dd-box " + style);
      mark.setAttribute("aria-hidden", "true");
      const [x1, y1, x2, y2] = coords;
      mark.style.left = (100 * (x1 - left) / (right - left)) + "%";
      mark.style.top = (100 * (y1 - top) / (bottom - top)) + "%";
      mark.style.width = (100 * (x2 - x1) / (right - left)) + "%";
      mark.style.height = (100 * (y2 - y1) / (bottom - top)) + "%";
      frame.append(mark);
    }
    if (item.reported_match) box(item.reported_match, "dd-prediction");
    box(item.annotation, "dd-annotation");
    const panel = make("figure");
    panel.append(frame, make("figcaption", kind));
    return panel;
  }

  function interpretation(root, evidence) {
    const names = {bicycle:"Bicycle", poles:"Poles", pipe:"Pipe", leaves:"Leaves"};
    const picker = make("fieldset", undefined, "dd-cases");
    picker.append(make("legend", "Inspect a head-obscured target"));
    const options = make("div", undefined, "dd-case-options");
    picker.append(options);
    const legend = make("div", undefined, "dd-legend");
    for (const [style, text] of [["dd-annotation","Annotation · dotted cyan"],["dd-prediction","B1 detection · solid red"]]) {
      const key = make("span");
      const mark = make("i", undefined, style);
      mark.setAttribute("aria-hidden", "true");
      key.append(mark, text);
      legend.append(key);
    }
    const pair = make("div", undefined, "dd-pair");
    const context = make("p", undefined, "dd-verdict");
    context.setAttribute("role", "status");
    function render(item) {
      const name = names[item.case];
      const verdict = item.reported_match ? "Detected" : "Missed";
      pair.replaceChildren(targetFigure(item, name, false), targetFigure(item, name, true));
      context.replaceChildren(make("strong", name + " · " + verdict + ". "), "The matching proposal scored " +
        item.score.toFixed(3) + (item.reported_match ? ", above " : ", below ") + "the reporting threshold of " +
        evidence.threshold + ". The clear view in this group scored " + item.clear_score.toFixed(3) + ".");
    }
    evidence.cases.forEach((item, index) => {
      const choice = make("label");
      const radio = make("input");
      radio.type = "radio";
      radio.name = "diagnostic-target";
      radio.checked = index === 0;
      const face = make("span", undefined, "dd-case-face");
      face.append(make("strong", names[item.case]), make("small", "CG" + pad(item.group) + " · " + (item.reported_match ? "Detected" : "Missed")));
      choice.append(radio, face);
      radio.addEventListener("change", () => render(item));
      options.append(choice);
    });
    render(evidence.cases[0]);
    const explain = make("p", "Both crops show the same labelled target. Grad-CAM highlights the regions contributing to its proposal score, including scores below the reporting threshold. Each heatmap has its own colour scale.", "dd-note");
    const masks=make("section",undefined,"dd-masking");
    masks.append(make("h3","Test the head-versus-body hypothesis"),make("p","We expected a hidden head to matter most. We covered the head, body or background with equal-sized grey patches in ten clear photos."));
    const images=make("div",undefined,"dd-mask-photos");
    const maskOptions=[["head","Head",9],["body","Body",4],["context","Background",10]];
    for(const [key,name,found] of maskOptions)
      images.append(figure(assets+"demo-diagnostic/"+key+"-mask.jpg","The same clear duck with a grey square over the "+name.toLowerCase(),name+" masked · "+found+"/10 found"));
    masks.append(images,make("p","Grey body patches disrupted six detections. When each patch used the mean colour of the pixels it covered, B1 found all ten at every position. The result depended on the mask.","dd-note"));
    root.append(picker,legend,pair,context,explain,masks);
  }

  async function mount(container,stage) {
    const root=make("div",undefined,"dd-panel");
    container.replaceChildren(root);
    root.append(make("p","Opening the saved diagnostic collection…","dd-note"));
    try {
      if (stage === "interpret") {
        camEvidence ||= get("demo-diagnostic/gradcam.json").catch(error => {camEvidence=undefined;throw error;});
        const evidence = await camEvidence;
        if (container.contains(root)) {
          root.replaceChildren();
          interpretation(root, evidence);
        }
        return;
      }
      collection ||= load().catch(error => {collection=undefined;throw error;});
      const data=await collection;
      if(!container.contains(root))return;
      root.replaceChildren();
      if(stage==="dataset")dataset(root,data);
      if(stage==="diagnosis")diagnosis(root,data);
    } catch {
      if(!container.contains(root))return;
      root.replaceChildren(make("p","The diagnostic photographs or results could not be loaded."),button("Try again",()=>mount(container,stage)));
    }
  }

  return {mount};
})();
