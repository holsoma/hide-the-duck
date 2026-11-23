"use strict";
(async function () {
  const byId = id => document.getElementById(id);
  const category = byId("gallery-category"), outcome = byId("gallery-outcome");
  const tiles = byId("gallery-items"), dialog = byId("gallery-detail"), more = byId("gallery-more");
  const label = key => ({"head-occluded":"Head obscured","body-occluded":"Body obscured","ordinary":"Ordinary","small-target":"Small target","multiple-ducks":"Multiple ducks","negative":"Duck-free","clutter":"Clutter","low-light":"Low light"}[key] || key);
  try {
    const response = await fetch("assets/diagnostic/summary.json", {cache: "no-cache"});
    if (!response.ok) throw Error();
    const data = await response.json();
    const edited = new Set(data.colour_edited_images || []);
    const {overall: counts, per_image: rows} = data.models.B1.fixed;
    byId("diagnostic-result").textContent = `At confidence ${data.settings.confidence}, B1 detected ${counts.tp} of ${counts.objects} labelled ducks, missed ${counts.fn} and returned ${counts.fp} false boxes. Precision was ${(100 * counts.precision).toFixed(1)}% and recall was ${(100 * counts.recall).toFixed(1)}%.`;
    const blue = rows.filter(row => edited.has(row.image_id));
    if (blue.length) {
      const detected = blue.reduce((sum, row) => sum + row.tp, 0);
      const labelled = blue.reduce((sum, row) => sum + row.objects, 0);
      byId("library-result").textContent = `B1 detected ${detected} of ${labelled} digitally recoloured blue ducks in Library 1.`;
    }
    if (data.report_url) byId("diagnostic-report").href = data.report_url;
    if (data.release_url) {
      const download = byId("diagnostic-download");
      download.querySelector("a").href = data.release_url;
      download.hidden = false;
    }
    const categories = new Set(rows.map(row => row.primary_category));
    for (const key of [...categories].sort()) category.add(new Option(label(key), key));
    const query = new URLSearchParams(location.search);
    if (categories.has(query.get("category"))) category.value = query.get("category");
    if (["misses","false","success"].includes(query.get("outcome"))) outcome.value = query.get("outcome");
    let limit = 12;
    function render() {
      const filtered = rows.filter(r => (category.value === "all" || r.primary_category === category.value) &&
        (outcome.value === "all" || (outcome.value === "misses" && r.fn > 0) ||
        (outcome.value === "false" && r.fp > 0) || (outcome.value === "success" && !r.fn && !r.fp)));
      const oldSize = tiles.children.length;
      tiles.replaceChildren();
      for (const row of filtered.slice(0, limit)) {
        const button = document.createElement("button"), photo = new Image(), caption = document.createElement("span");
        const title = label(row.primary_category) + (edited.has(row.image_id) ? " · Library 1 blue duck" : "");
        const detail = "B1 · " + row.tp + " detected · " + row.fn + " missed · " + row.fp + " false";
        photo.src = "assets/diagnostic/b1/" + row.image_id.slice(0,16) + ".jpg";
        photo.alt = title + " photograph with detector and annotation overlay";
        photo.loading = tiles.children.length < 4 ? "eager" : "lazy";
        const frame = document.createElement("span"); frame.className = "thumb-frame";
        const pending = document.createElement("small"); pending.textContent = "Loading photograph…";
        frame.append(photo, pending);
        photo.addEventListener("load", () => pending.remove());
        photo.addEventListener("error", () => { pending.textContent = "Photograph unavailable"; });
        if (photo.complete && photo.naturalWidth) pending.remove();
        caption.textContent = title;
        const counts = document.createElement("small"); counts.textContent = detail;
        button.type = "button"; button.append(frame, caption, counts);
        button.addEventListener("click", () => {
          byId("overlay-photo").src = photo.src; byId("overlay-photo").alt = photo.alt;
          byId("overlay-title").textContent = title; byId("overlay-caption").textContent = detail + " · Image " + row.image_id.slice(0,16);
          dialog.showModal();
        });
        tiles.append(button);
      }
      more.hidden = filtered.length <= limit;
      byId("gallery-count").textContent = "Showing " + tiles.children.length + " of " + filtered.length + " matching photos";
      return oldSize;
    }
    for (const input of [category, outcome]) input.addEventListener("change", () => { limit=12; render(); });
    more.addEventListener("click", () => { limit+=12; const oldSize=render(); tiles.children[oldSize]?.focus(); });
    byId("close-overlay").addEventListener("click", () => dialog.close());
    render();
  } catch { byId("gallery-count").textContent = "The diagnostic photos could not be loaded. Reload the page to try again."; }
})();
