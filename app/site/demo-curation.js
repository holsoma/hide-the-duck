/* Browser replay of eight archived FLUX edits and original B1 proposals. */
(() => {
  "use strict";

  const slots = ["006", "010", "014", "018", "022", "028", "031", "034"];
  const assetBase = new URL("assets/demo-curation/", document.currentScript.src);
  const recordedBox = [473, 520, 526, 557];
  const edgeNames = ["Left", "Top", "Right", "Bottom"];
  let catalogue;

  function validBox(box) {
    return Array.isArray(box) && box.length === 4 && box.every(Number.isInteger)
      && box[0] >= 0 && box[1] >= 0 && box[2] <= 768 && box[3] <= 768
      && box[0] < box[2] && box[1] < box[3];
  }

  function retained(session) {
    return slots.filter(id => session.curation?.decisions?.[id] === "accept");
  }

  function completeLabel(c, id) {
    const list = c?.labels?.[id];
    return Array.isArray(list) && list.length > 0 && list.every(validBox) && c.confirmed?.[id] === true;
  }

  function summary(session) {
    const c = session.curation;
    const accepted = retained(session);
    return {
      accepted: accepted.length,
      withheld: slots.filter(id => c?.decisions?.[id] === "withhold").length,
      confirmed: accepted.filter(id => completeLabel(c, id)).length,
    };
  }

  function ready(stage, session) {
    const {accepted, withheld, confirmed} = summary(session);
    if (!accepted || accepted + withheld !== slots.length) return false;
    if (stage === "curate") return true;
    return (stage === "label" || stage === "review") && confirmed === accepted;
  }

  function matchesRecorded(session) {
    if (!ready("label", session)) return false;
    const accepted = retained(session);
    const boxes = session.curation.labels["014"];
    return accepted.length === 1 && accepted[0] === "014" && boxes.length === 1
      && recordedBox.every((v, index) => boxes[0][index] === v);
  }

  function loadCatalogue() {
    if (!catalogue) {
      catalogue = fetch(new URL("images.json", assetBase)).then(response => {
        if (!response.ok) throw Error("The saved image record could not be loaded.");
        return response.json();
      }).then(data => {
        if (data.images.map(row => row.slot).join() !== slots.join()) throw Error("Incomplete image record.");
        return data.images;
      }).catch(error => { catalogue = null; throw error; });
    }
    return catalogue;
  }

  function element(tag, css, text) {
    const node = document.createElement(tag);
    if (css) node.className = css;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function button(text, action, css = "dc-button") {
    const node = element("button", css, text);
    node.type = "button";
    node.addEventListener("click", action);
    return node;
  }

  function svgNode(tag, attrs = {}) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, val);
    return node;
  }

  function asset(id, thumbnail = false) {
    return new URL(id + (thumbnail ? "-thumb" : "") + ".jpg", assetBase).href;
  }

  function boxOption(boxes, index, proposals) {
    const proposal = proposals.find(p => p.box.every((v,k) => v === boxes[index][k]));
    return "Box " + (index+1) + " of " + boxes.length
      + (proposal ? " · B1 " + proposal.confidence.toFixed(3) : " · edited");
  }

  async function mount(container, stage, session, onChange = () => {}) {
    const panel = element("div", "dc-panel");
    container.replaceChildren(panel);
    panel.textContent = "Loading the eight generated images…";
    let rows;
    try {
      rows = await loadCatalogue();
    } catch {
      if (!container.contains(panel)) return;
      panel.replaceChildren(element("p", "", "The saved image record could not be loaded."),
        button("Retry image review", () => mount(container, stage, session, onChange)));
      return;
    }
    if (!container.contains(panel)) return;
    const c = session.curation ||= {};
    c.decisions ||= {};
    c.labels ||= {};
    c.confirmed ||= {};
    const curating = stage === "curate";
    const labelling = stage === "label";
    const ids = curating ? slots : retained(session);
    if (!ids.length) {
      panel.textContent = "The presenter withheld all eight images.";
      return;
    }
    const lookup = Object.fromEntries(rows.map(row => [row.slot, row]));
    if (labelling) {
      let initialised = false;
      for (const id of ids) {
        if (Array.isArray(c.labels[id])) continue;
        c.labels[id] = lookup[id].proposals.map(proposal => proposal.box.slice());
        initialised = true;
      }
      if (initialised) onChange("view");
    }
    let current = (curating ? ids.find(id => !c.decisions[id]) : ids.find(id => !c.confirmed[id])) || ids[0];
    let activeBox = 0;
    let zoom = true;
    let roster, count, confirm, canvas, overlays, status;
    const announce = text => { status.textContent = text; };

    function redraw(focus) {
      panel.replaceChildren();
      const row = lookup[current];
      const layout = element("div", "dc-layout");
      const film = element("figure", "dc-photo");
      const bar = element("div", "dc-photo-bar");
      bar.append(element("strong", "", current + " / " + row.scene));
      const zoomControl = button(zoom ? "Show full scene" : "Inspect fragment", () => {
        zoom = !zoom;
        redraw("zoom");
      });
      zoomControl.dataset.focus = "zoom";
      zoomControl.setAttribute("aria-pressed", String(zoom));
      bar.append(zoomControl);
      film.append(bar);
      const [left, top, right, bottom] = row.label;
      const cx = (left + right) / 2, cy = (top + bottom) / 2;
      const x = Math.max(0, Math.min(768 - 236, Math.round(cx - 118)));
      const y = Math.max(0, Math.min(768 - 198, Math.round(cy - 99)));
      canvas = svgNode("svg", {viewBox: zoom ? [x,y,236,198].join(" ") : "0 0 768 768",
        role: "img", "aria-label": row.scene + ". " + row.note + (labelling ? " Edit using the box edge controls." : ""),
        class: labelling ? "dc-canvas dc-draw" : "dc-canvas"});
      canvas.append(svgNode("image", {href:asset(current),width:768,height:768}));
      overlays = svgNode("g", {"aria-hidden":"true"});
      canvas.append(overlays);
      film.append(canvas);
      const caption = element("figcaption", "", row.occlusion === "head-occluded" ? "Head obscured" : "Body obscured");
      caption.append(element("span", "", zoom ? "Enlarged fragment" : "Full 768 × 768 frame"));
      film.append(caption);
      const tools = element("div", "dc-details");
      status = element("p", "dc-status");
      status.setAttribute("role", "status");
      confirm = null;
      if (curating) {
        tools.append(element("h3", "", "Keep this image?"),
          element("p", "", "Inspect where the duck, the object hiding it and the generated background meet."));
        const details = element("details", "dc-note");
        details.append(element("summary", "", "Read the recorded inspection"), element("p", "", row.note));
        tools.append(details);
        const actions = element("div", "dc-actions");
        for (const [choice, label] of [["accept", "Accept image"], ["withhold", "Withhold image"]]) {
          const pick = button(label, () => decide(choice), "dc-button" + (choice === "accept" ? " dc-primary" : ""));
          pick.setAttribute("aria-pressed", String(c.decisions[current] === choice));
          pick.dataset.focus = choice;
          actions.append(pick);
        }
        tools.append(actions);
        const record = button("Use recorded selection", () => {
          for (const entry of rows) setDecision(entry.slot, entry.retained ? "accept" : "withhold");
          current = "014"; activeBox = 0;
          redraw("recorded"); announce("Recorded selection applied. Kept 014 and withheld seven. You can still change any decision.");
          onChange("selection");
        }, "dc-link");
        record.dataset.focus = "recorded";
        tools.append(record);
      } else if (labelling) {
        tools.append(element("h3", "", "Check the duck boxes"),
          element("p", "", "Box each visible duck once. Drag on the image to redraw the selected box, or change its four edges in pixels."));
        const proposals = row.proposals;
        const n = proposals.length;
        const scores = proposals.map(p => p.confidence.toFixed(3)).join(" and ");
        tools.append(element("p", "dc-proposals", n ? "B1 proposed " + n + (n === 1 ? " box at " : " boxes at ") + scores + "." :
          "B1 returned no box at confidence 0.25. Add the missing duck."));
        const boxes = c.labels[current];
        activeBox = Math.max(0, Math.min(activeBox, boxes.length - 1));
        if (boxes.length) {
          const selectLabel = element("label", "dc-select-label", "Selected box");
          const select = element("select");
          select.dataset.focus = "box-select";
          boxes.forEach((_,i) => {
            select.add(new Option(boxOption(boxes,i,proposals), String(i)));
          });
          select.value = String(activeBox);
          select.addEventListener("change", () => {activeBox = Number(select.value);redraw("box-select");});
          selectLabel.append(select); tools.append(selectLabel);
          if (boxes.length > 1) tools.append(element("p", "dc-box-key",
            "The selected box has a solid outline. Other boxes have dashed outlines."));
          const edges = element("fieldset", "dc-edges");
          edges.append(element("legend", "visually-hidden", "Visible box edges in pixels"));
          edgeNames.forEach((name,i) => {
            const label = element("label", "", name);
            const field = element("input");
            field.type = "number"; field.min = "0"; field.max = "768"; field.step = "1";
            field.value = boxes[activeBox][i] ?? "";
            field.dataset.focus = "edge-" + i;
            field.addEventListener("input", () => {
              const v = field.valueAsNumber;
              boxes[activeBox][i] = Number.isFinite(v) ? v : null;
              changedBoxes();
            });
            label.append(field);edges.append(label);
          });
          tools.append(edges);
        }
        const editActions = element("div", "dc-actions");
        const add = button("Add box", () => {
          boxes.push([null,null,null,null]); activeBox = boxes.length-1; c.confirmed[current] = false;
          redraw("edge-0"); announce("Draw the new box or enter its four edges."); onChange("annotation");
        });
        add.dataset.focus = "add";
        editActions.append(add);
        if (boxes.length) editActions.append(button("Remove selected box", () => {
          boxes.splice(activeBox,1); c.confirmed[current] = false;
          redraw(boxes.length ? "box-select" : "add"); onChange("annotation");
        }));
        tools.append(editActions);
        confirm = button("Confirm boxes for " + current, () => {
          if (!boxes.length || !boxes.every(validBox)) return;
          const previous = current;
          c.confirmed[current] = true;
          current = ids.find(id => !completeLabel(c, id)) || current;
          activeBox = 0;
          redraw("confirm"); announce("Confirmed boxes for " + previous + "."); onChange("annotation");
        }, "dc-button dc-primary");
        confirm.dataset.focus = "confirm";
        tools.append(confirm);
        const reference = button("Load recorded human box", () => {
          c.labels[current] = [row.label.slice()]; activeBox = 0; c.confirmed[current] = false;
          redraw("confirm"); announce("Loaded the archived first-pass label. Check it before confirming."); onChange("annotation");
        }, "dc-link");
        tools.append(reference);
        attachDrawing();
      } else {
        tools.append(element("h3", "", "Inspect the submitted label"),
          element("p", "", "Compare the submitted boxes with the visible duck. Check for missed ducks, duplicate boxes and edges that include the obstruction."));
        const list = element("ul", "dc-submitted");
        (c.labels[current] || []).forEach((box,i) => list.append(element("li", "",
          "Box " + (i+1) + " · " + box.join(", ") + " px")));
        tools.append(list);
      }
      tools.append(status);
      layout.append(film,tools);
      panel.append(layout);
      count = element("p", "dc-count");
      panel.append(count);
      roster = element("div", "dc-roster");
      roster.setAttribute("role","group");
      roster.setAttribute("aria-label",curating ? "Generated image selection" : "Accepted images");
      for (const id of ids) {
        const control = button("", () => { current = id; activeBox = 0; redraw("slot-" + id); }, "dc-tile");
        control.dataset.focus = "slot-" + id;
        control.dataset.slot = id;
        control.setAttribute("aria-pressed", String(current === id));
        const thumb = element("img");
        thumb.src = asset(id,true); thumb.alt = "";thumb.width = 166;thumb.height = 130;
        const line = element("span", "dc-tile-caption");
        line.append(element("strong","",id), element("small"));
        control.append(thumb,line);
        roster.append(control);
      }
      panel.append(roster);
      paintProgress();
      paintBoxes();
      if (focus) panel.querySelector('[data-focus="' + focus + '"]')?.focus({preventScroll:true});
    }

    function setDecision(id, value) {
      if (c.decisions[id] !== value) {
        c.decisions[id] = value;
        delete c.labels[id];
        delete c.confirmed[id];
      }
    }

    function decide(value) {
      const previous = current;
      const newDecision = c.decisions[current] !== value;
      setDecision(current,value);
      current = ids.find(id => !c.decisions[id]) || current;
      activeBox = 0;
      redraw(value);
      announce(previous + (value === "accept" ? " accepted." : " withheld.")
        + (current !== previous ? " Now inspecting " + current + "." : ""));
      if (newDecision) onChange("selection");
    }

    function paintProgress() {
      const s = summary(session);
      count.textContent = curating
        ? s.accepted + " accepted · " + s.withheld + " withheld · " + (8-s.accepted-s.withheld) + " awaiting a decision"
        : s.confirmed + " of " + s.accepted + " accepted images have confirmed labels";
      for (const tile of roster.children) {
        const id = tile.dataset.slot;
        const mark = curating ? {accept:"Accepted",withhold:"Withheld"}[c.decisions[id]] || "To decide"
          : completeLabel(c,id) ? "Confirmed" : "To check";
        tile.querySelector("small").textContent = mark;
        tile.setAttribute("aria-label", id + ", " + lookup[id].scene + ", " + mark);
      }
      if (confirm) {
        const boxes = c.labels[current];
        confirm.disabled = !boxes.length || !boxes.every(validBox);
      }
    }

    function paintBoxes() {
      overlays.replaceChildren();
      if (curating) return;
      const list = c.labels[current] || [];
      // Draw the selected box last so nested proposals can be inspected in either order.
      const ordered = list.map((box,i) => ({box,i})).sort((a,b) => Number(a.i === activeBox) - Number(b.i === activeBox));
      for (const {box,i} of ordered) {
        if (!validBox(box)) continue;
        const [l,t,r,b] = box;
        const attrs = {x:l,y:t,width:r-l,height:b-t,fill:"none","vector-effect":"non-scaling-stroke"};
        overlays.append(svgNode("rect", {...attrs,stroke:"#112319","stroke-width":5}));
        const active = !labelling || i === activeBox;
        overlays.append(svgNode("rect", {...attrs,stroke:active ? "#51ffd6" : "#ffe085",
          "stroke-width":active ? 2.2 : 2, "stroke-dasharray":active ? "none" : "4 3"}));
      }
    }

    function changedBoxes() {
      c.confirmed[current] = false;
      const option = panel.querySelector(".dc-select-label select")?.selectedOptions[0];
      if (option) option.textContent = boxOption(c.labels[current],activeBox,lookup[current].proposals);
      status.textContent = "";
      paintBoxes();paintProgress();onChange("annotation");
    }

    function attachDrawing() {
      let drag;
      const imagePoint = event => {
        const p = new DOMPoint(event.clientX,event.clientY).matrixTransform(canvas.getScreenCTM().inverse());
        return [Math.max(0,Math.min(768,Math.round(p.x))), Math.max(0,Math.min(768,Math.round(p.y)))];
      };
      canvas.addEventListener("pointerdown", e => {
        if (e.button !== 0 || drag) return;
        drag = {from:imagePoint(e),id:e.pointerId};
        canvas.setPointerCapture(e.pointerId);
      });
      canvas.addEventListener("pointermove", e => {
        if (!drag || drag.id !== e.pointerId) return;
        const [a,b] = drag.from, [x,y] = imagePoint(e);
        paintBoxes();
        overlays.append(svgNode("rect", {x:Math.min(x,a),y:Math.min(y,b),width:Math.abs(x-a),height:Math.abs(y-b),
          fill:"none",stroke:"#51ffd6","stroke-width":2.5,"stroke-dasharray":"5 3","vector-effect":"non-scaling-stroke"}));
      });
      canvas.addEventListener("pointerup", e => {
        if (!drag || drag.id !== e.pointerId) return;
        const [a,b] = drag.from, [x,y] = imagePoint(e);
        drag = null;
        const box = [Math.min(a,x),Math.min(b,y),Math.max(a,x),Math.max(b,y)];
        if (!validBox(box)) {paintBoxes();return;}
        c.labels[current][activeBox] = box;
        c.confirmed[current] = false;redraw();onChange("annotation");
      });
      canvas.addEventListener("pointercancel", () => {drag = null;paintBoxes();});
    }

    redraw();
  }

  window.DemoCuration = {mount, ready, summary, matchesRecorded};
})();
