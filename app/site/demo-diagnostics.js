"use strict";

window.DemoDiagnostics = (() => {
  const assets = "../assets/";
  const categories = {
    "head-occluded":"Head obscured", "body-occluded":"Body obscured",
    "small-target":"Small target", negative:"Duck-free", ordinary:"Ordinary",
    "low-light":"Low light", clutter:"Clutter", "multiple-ducks":"Multiple ducks"
  };
  let collection;
  const pad = number => String(number).padStart(2, "0");
  const code = r => "CG" + pad(r.group) + " · " + pad(r.shot);
  const rawImage = r => assets + "demo-diagnostic/cg" + pad(r.group) + "-" + pad(r.shot) + ".jpg";
  const overlay = r => assets + "diagnostic/b1/" + r.id.slice(0, 16) + ".jpg";

  async function load() {
    const get = async path => {
      const response = await fetch(assets + path);
      if (!response.ok) throw Error("Diagnostic evidence unavailable");
      return response.json();
    };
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

  function comparisonChart(title, models, recall) {
    const chart = make("figure", undefined, "dd-chart");
    chart.append(make("figcaption", title));
    const scale = recall ? 100 : Math.max(1, ...models.flatMap(m => [m.diagnostic.fp, m.validation.fp]));
    for (const [key, label] of [["diagnostic", "Diagnostic"], ["validation", "Validation"]]) {
      const group = make("div", undefined, "dd-chart-group");
      group.append(make("strong", label));
      for (const [i, model] of models.entries()) {
        const m = model[key];
        const value = recall ? 100 * m.tp / m.objects : m.fp;
        const row = make("div", undefined, "dd-chart-row");
        const name = i === 0 ? "Original B1" : "Fine-tuned B1";
        row.append(make("span", name + ": ", "visually-hidden"));
        const track = make("div", undefined, "dd-chart-track");
        track.setAttribute("aria-hidden", "true");
        const bar = make("div", undefined, i === 0 ? "dd-bar-original" : "dd-bar-tuned");
        bar.style.width = (100 * value / scale) + "%";
        track.append(bar);
        const display = recall ? m.tp + "/" + m.objects + " (" + value.toFixed(1) + "%)" : String(value);
        row.append(track, make("span", display, "dd-chart-value"));
        group.append(row);
      }
      chart.append(group);
    }
    return chart;
  }

  async function loadComparison(section) {
    try {
      const response = await fetch(assets + "demo-run.json");
      if (!response.ok) throw Error("Comparison unavailable");
      const run = await response.json();
      const models = [run.models.B1, run.models["revised-40"]];
      const heading = make("h2", "B1 before and after synthetic fine-tuning");
      const note = make("p", "Both checkpoints used confidence " + run.evaluation_settings.confidence
        + " on the same " + models[0].diagnostic.images + " diagnostic and "
        + models[0].validation.images + " validation photos.", "dd-note");
      const legend = make("div", undefined, "dd-chart-legend");
      for (const [label, style] of [["Original B1","dd-bar-original"], ["B1 fine-tuned on 40 synthetic images","dd-bar-tuned"]]) {
        const item = make("span");
        const mark = make("i", undefined, style);
        mark.setAttribute("aria-hidden", "true");
        item.append(mark, label);
        legend.append(item);
      }
      const grid = make("div", undefined, "dd-chart-grid");
      grid.append(comparisonChart("False boxes", models, false), comparisonChart("Ducks found (recall)", models, true));
      section.replaceChildren(heading, note, legend, grid);
    } catch {
      section.replaceChildren(make("p", "The saved comparison could not be loaded."),
        button("Retry comparison", () => loadComparison(section)));
    }
  }

  function publishedReport(entry) {
    const link = new URL(entry.url);
    const embed = new URL(entry.embed_url || entry.url);
    for (const url of [link, embed]) {
      if (url.protocol !== "https:" || !["forge.coreweave.com", "wandb.ai"].includes(url.host)
          || url.username || url.password || !url.pathname.includes("/reports/")) throw Error("Invalid report URL");
    }
    if (!entry.embed_url) embed.searchParams.set("view", "embed");
    const box = make("details", undefined, "dd-report");
    box.append(make("summary", "View the full CoreWeave report"));
    const direct = make("a", "Open the comparison report in a new tab", "dd-source");
    direct.href = link.href;
    direct.target = "_blank";
    direct.rel = "noopener noreferrer";
    box.append(direct);
    box.addEventListener("toggle", () => {
      if (!box.open) {
        box.querySelector("iframe")?.remove();
        return;
      }
      if (box.querySelector("iframe")) return;
      const frame = document.createElement("iframe");
      frame.title = "CoreWeave report comparing original B1 with B1 fine-tuned on 40 synthetic images";
      frame.referrerPolicy = "no-referrer";
      frame.src = embed.href;
      box.append(frame);
    });
    return box;
  }

  async function loadReport(container) {
    try {
      const response = await fetch(assets + "reports.json");
      if (!response.ok) throw Error("Report index unavailable");
      const records = await response.json();
      const entry = records.find(r => r.id === "b1-synthetic-40-comparison");
      if (entry) container.replaceChildren(publishedReport(entry));
    } catch {
      container.replaceChildren(button("Retry CoreWeave report link", () => loadReport(container)));
    }
  }

  function diagnosis(root, data) {
    const {fixed, report} = data;
    const charts = make("section", undefined, "dd-comparison");
    charts.setAttribute("aria-label", "Checkpoint performance comparison");
    const reportPanel = make("div");
    root.append(charts, reportPanel);
    loadComparison(charts);
    loadReport(reportPanel);
    const metrics = make("dl",undefined,"dd-metrics");
    for (const [title,value] of [["Ducks found", fixed.overall.tp + " / " + fixed.overall.objects],["Ducks missed",fixed.overall.fn],["False boxes",fixed.overall.fp]]) {
      const group=make("div");
      group.append(make("dt",title),make("dd",value));
      metrics.append(group);
    }
    const {el,body} = table(["Condition","Photos","Ducks found","Misses","False boxes"], "Recorded diagnostic results by primary condition");
    for (const [key,label] of Object.entries(categories)) {
      const c = fixed.by_category[key];
      tableRow(body,label,[c.images,c.objects ? c.tp + "/" + c.objects : "0 ducks",c.fn,c.fp]);
    }
    const note = make("p", "All 80 photos · confidence " + report.settings.confidence + " · match IoU " + report.settings.match_iou.toFixed(2) + ". Three of ten duck-free photos triggered B1.","dd-note");
    const liveReport = make("a", "Open the original diagnostic report ↗","dd-source");
    liveReport.href = report.report_url;
    liveReport.target = "_blank";
    liveReport.rel = "noopener noreferrer";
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
    const baseline = make("details", undefined, "dd-original");
    baseline.append(make("summary", "Original B1 results by condition"), metrics, el, note, liveReport);
    root.append(baseline, all);
  }

  const cases = {
    bicycle:{name:"Bicycle",group:"CG04",clear:"0.951",score:"0.133",size:"50 × 24",outcome:"Missed"},
    poles:{name:"Poles",group:"CG07",clear:"0.899",score:"0.114",size:"34 × 66",outcome:"Missed"},
    pipe:{name:"Pipe",group:"CG03",score:"0.703",outcome:"Detected"},
    leaves:{name:"Leaves",group:"CG06",score:"0.625",outcome:"Detected"}
  };

  function figure(src, alt, caption) {
    const f = make("figure");
    f.append(photo(src,alt),make("figcaption",caption));
    return f;
  }

  function interpretation(root) {
    const bar = make("div",undefined,"dd-toolbar");
    const picker = select(bar,"Inspect a diagnostic case",Object.entries(cases).map(([k,c]) => [k,c.group+" · "+c.name+" · "+c.outcome]),render);
    const context = make("p",undefined,"dd-note");
    const pair = make("div",undefined,"dd-pair");
    const explain = make("p","Grad-CAM highlights regions contributing to one selected box’s duck score. The heatmap peaked inside the visible fragment in both misses. Each heatmap has its own colour scale.");
    function render() {
      const k = picker.value, c = cases[k];
      pair.replaceChildren(
        figure(assets+"demo-diagnostic/"+k+"-fragment.jpg",c.name+" photograph cropped around the visible duck","Photograph · visible fragment"),
        figure(assets+"timeline/week8/"+k+"-cam.jpg","Grad-CAM for the same "+c.name.toLowerCase()+" crop, with a cyan annotation around the duck","Grad-CAM · "+c.outcome.toLowerCase()+" at "+c.score)
      );
      context.textContent = c.size ? "At detector input, the fragment was "+c.size+" pixels. The clear view scored "+c.clear+". With the head covered, the score fell to "+c.score+", below 0.25." : "In this head-obscured photo the matching box scored "+c.score+", above the 0.25 reporting threshold.";
    }
    render();
    const masks=make("section",undefined,"dd-masking");
    masks.append(make("h3","Test the head-versus-body hypothesis"),make("p","An initial guess was that hiding the face would matter most. We placed equal-sized grey patches on ten clear controls and scored each photograph again."));
    const images=make("div",undefined,"dd-mask-photos");
    const options=[["head","Head",9],["body","Body",4],["context","Background",10]];
    for(const [key,name,found] of options)
      images.append(figure(assets+"demo-diagnostic/"+key+"-mask.jpg","The same clear duck with a grey square over the "+name.toLowerCase(),name+" masked · "+found+"/10 found"));
    masks.append(images,make("p","With the larger grey patch, B1 lost six detections when the body was covered and one when the head was covered. With a patch filled with the local mean colour, all ten were detected at every location. The effect depends on the artificial mask. In natural photos, size, blur and occlusion vary together.","dd-note"));
    root.append(bar,pair,context,explain,masks);
  }

  async function mount(container,stage) {
    const root=make("div",undefined,"dd-panel");
    container.replaceChildren(root);
    if (stage === "interpret") {interpretation(root);return;}
    root.append(make("p","Opening the saved diagnostic collection…","dd-note"));
    try {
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
