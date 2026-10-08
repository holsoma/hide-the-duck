/* A photo carousel with automatic advance and controls for manual browsing. */
(function (scope) {
  "use strict";
  function mount(container, records, options = {}) {
    container._duckGalleryCleanup?.();
    const doc = container.ownerDocument;
    const get = id => doc.getElementById(id);
    const previous = get("gallery-previous"), next = get("gallery-next");
    const caption = get("gallery-caption"), status = get("gallery-status");
    const playback = get("gallery-playback");
    const carousel = container.closest?.(".training-carousel") || container;
    const entries = (Array.isArray(records) ? records : []).filter(entry => entry && entry.image
      && entry.split === "train" && entry.reviewStatus === "approved"
      && /^assets\/gallery\/[a-z0-9_-]+\.jpg$/.test(entry.image));
    const url = options.siteUrl || (path => path);
    const motion = scope.matchMedia?.("(prefers-reduced-motion: reduce)");
    const reduced = () => Boolean(motion?.matches);
    let active = 0;
    let enabled = !reduced(), hovered = false, focused = false, interacting = false;
    let visible = !scope.IntersectionObserver, timer = null;
    const cleanups = [];
    function on(target, name, callback) {
      target.addEventListener(name, callback);
      cleanups.push(() => target.removeEventListener?.(name, callback));
    }
    function schedule() {
      if (timer !== null) scope.clearTimeout(timer);
      timer = null;
      const playing = enabled && entries.length > 1 && visible && !doc.hidden
        && !hovered && !focused && !interacting;
      playback.disabled = entries.length < 2;
      playback.textContent = enabled && entries.length > 1 ? "Pause" : "Play";
      playback.setAttribute("aria-label", enabled && entries.length > 1 ? "Pause gallery" : "Play gallery");
      status.setAttribute("aria-live", playing ? "off" : "polite");
      if (playing) timer = scope.setTimeout(() => {
        timer = null;
        select(active + 1, {instant: active === entries.length - 1});
      }, 5000);
    }
    container._duckGalleryCleanup = () => {
      enabled = false;
      if (timer !== null) scope.clearTimeout(timer);
      cleanups.forEach(cleanup => cleanup());
      previous.onclick = next.onclick = playback.onclick = container.onkeydown = null;
    };
    const buttons = [];
    container.replaceChildren();
    caption.hidden = true;
    if (!entries.length) {
      container.textContent = "The reviewed photographs are unavailable. Download the annotated dataset below.";
      previous.disabled = next.disabled = true;
      status.textContent = "No photographs available";
      schedule();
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
      schedule();
    }
    previous.onclick = event => select(active - 1, {instant: event.detail === 0});
    next.onclick = event => select(active + 1, {instant: event.detail === 0});
    container.onkeydown = event => {
      const keys = {ArrowLeft: active - 1, ArrowRight: active + 1, Home: 0, End: entries.length - 1};
      if (!(event.key in keys) || event.altKey || event.ctrlKey || event.metaKey) return;
      event.preventDefault(); select(keys[event.key], {instant: true, focus: true});
    };
    playback.onclick = () => {
      enabled = !enabled;
      // Explicit Play resumes even when the playback control has focus or hover.
      if (enabled) hovered = focused = interacting = false;
      schedule();
    };
    on(carousel, "pointerenter", () => {hovered = true; schedule();});
    on(carousel, "pointerleave", () => {hovered = interacting = false; schedule();});
    on(carousel, "focusin", () => {focused = true; schedule();});
    on(carousel, "focusout", event => {focused = carousel.contains(event.relatedTarget); schedule();});
    on(carousel, "pointerdown", () => {interacting = true; schedule();});
    on(carousel, "pointerup", () => {interacting = false; schedule();});
    on(carousel, "pointercancel", () => {interacting = false; schedule();});
    on(carousel, "wheel", schedule);
    on(doc, "visibilitychange", schedule);
    if (motion?.addEventListener) {
      const change = () => {if (reduced()) enabled = false; schedule();};
      motion.addEventListener("change", change);
      cleanups.push(() => motion.removeEventListener?.("change", change));
    }
    if (scope.IntersectionObserver) {
      const observer = new scope.IntersectionObserver(([entry]) => {
        visible = entry.isIntersecting && entry.intersectionRatio >= .2;
        schedule();
      }, {threshold: .2});
      observer.observe(carousel);
      cleanups.push(() => observer.disconnect());
    }
    select(0, {instant: true});
    return {select, get activeIndex() {return active;}};
  }
  scope.DuckGallery = {mount};
  if (typeof module !== "undefined" && module.exports) module.exports = {mount};
})(typeof window !== "undefined" ? window : globalThis);
