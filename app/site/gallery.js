/* A manual photo carousel. Only the selected photograph is shown at full size. */
(function (scope) {
  "use strict";
  function mount(container, records, options = {}) {
    const doc = container.ownerDocument;
    const get = id => doc.getElementById(id);
    const previous = get("gallery-previous"), next = get("gallery-next");
    const caption = get("gallery-caption"), status = get("gallery-status");
    const entries = (Array.isArray(records) ? records : []).filter(entry => entry && entry.image
      && entry.split === "train" && entry.reviewStatus === "approved"
      && /^assets\/gallery\/[a-z0-9_-]+\.jpg$/.test(entry.image));
    const url = options.siteUrl || (path => path);
    const reduced = () => scope.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    let active = 0;
    const buttons = [];
    container.replaceChildren();
    caption.hidden = true;
    if (!entries.length) {
      container.textContent = "The reviewed photographs are unavailable. Download the annotated dataset below.";
      previous.disabled = next.disabled = true;
      status.textContent = "No photographs available";
      return {select() {}};
    }
    entries.forEach((entry, index) => {
      const button = doc.createElement("button"), image = doc.createElement("img");
      button.type = "button"; button.className = "gallery-slide";
      button.setAttribute("aria-label", `Select photograph ${index + 1} of ${entries.length}: ${entry.condition}. ${entry.description}`);
      image.src = url(entry.image); image.alt = "";
      image.loading = index < 4 ? "eager" : "lazy"; image.decoding = "async";
      image.addEventListener("error", () => {
        const fallback = doc.createElement("span"); fallback.className = "gallery-image-missing";
        fallback.textContent = "Photograph unavailable"; image.replaceWith(fallback);
      }, {once: true});
      button.append(image); container.append(button); buttons.push(button);
      button.addEventListener("click", event => select(index, {instant: event.detail === 0}));
    });
    function select(index, {instant = false, focus = false} = {}) {
      active = ((index % entries.length) + entries.length) % entries.length;
      const entry = entries[active];
      container.dataset.instant = String(instant || Boolean(reduced()));
      buttons.forEach((button, position) => {
        const selected = position === active;
        button.setAttribute("aria-pressed", String(selected)); button.tabIndex = selected ? 0 : -1;
      });
      get("gallery-condition").textContent = entry.condition;
      get("gallery-description").textContent = entry.description;
      get("gallery-preset-link").href = `detector.html?preset=${encodeURIComponent(entry.id)}`;
      status.textContent = `${String(active + 1).padStart(2, "0")} / ${String(entries.length).padStart(2, "0")} · ${entry.condition}`;
      caption.hidden = false; previous.disabled = next.disabled = entries.length < 2;
      const selected = buttons[active];
      if (focus) selected.focus({preventScroll: true});
      container.scrollTo({left: selected.offsetLeft - container.offsetLeft - (container.clientWidth - selected.offsetWidth) / 2,
        behavior: instant || reduced() ? "auto" : "smooth"});
    }
    previous.onclick = event => select(active - 1, {instant: event.detail === 0});
    next.onclick = event => select(active + 1, {instant: event.detail === 0});
    container.onkeydown = event => {
      const keys = {ArrowLeft: active - 1, ArrowRight: active + 1, Home: 0, End: entries.length - 1};
      if (!(event.key in keys) || event.altKey || event.ctrlKey || event.metaKey) return;
      event.preventDefault(); select(keys[event.key], {instant: true, focus: true});
    };
    select(0, {instant: true});
    return {select, get activeIndex() {return active;}};
  }
  scope.DuckGallery = {mount};
  if (typeof module !== "undefined" && module.exports) module.exports = {mount};
})(typeof window !== "undefined" ? window : globalThis);
