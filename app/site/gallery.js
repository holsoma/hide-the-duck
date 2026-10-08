/* One shared, gently moving grid of reviewed training photographs. */
(function (scope) {
  "use strict";
  function mount(container, records, options = {}) {
    container._duckGalleryCleanup?.();
    const doc = container.ownerDocument;
    const status = doc.getElementById("gallery-status");
    const playback = doc.getElementById("gallery-playback");
    const localImage = path => /^assets\/gallery\/[a-z0-9_-]+\.jpg$/.test(path);
    const seen = new Set();
    const entries = (Array.isArray(records) ? records : []).filter(entry => {
      if (!entry || entry.split !== "train" || entry.reviewStatus !== "approved"
        || !localImage(entry.image) || seen.has(entry.image)) return false;
      seen.add(entry.image);
      return true;
    });
    const url = options.siteUrl || (path => path);
    const motion = scope.matchMedia?.("(prefers-reduced-motion: reduce)");
    const reduced = () => Boolean(motion?.matches);
    const cleanups = [], images = [];
    let primed = false;
    let enabled = !reduced(), focused = false;
    let visible = !scope.IntersectionObserver;
    const track = doc.createElement("div");
    track.className = "gallery-moving-grid";
    // Each column passes in eight seconds, with every row moving together.
    track.style.setProperty("--gallery-duration", `${Math.ceil(entries.length / 3) * 8}s`);
    // Nine columns cover the site's widest gallery, including the loop boundary.
    const canLoop = entries.length > 24;

    function on(target, name, callback) {
      target.addEventListener(name, callback);
      cleanups.push(() => target.removeEventListener(name, callback));
    }
    function sync() {
      if (visible && !primed) {
        // Prepare the full loop before it drifts into view. Native lazy loading
        // may not fetch far-off tiles moved only by a CSS transform in time.
        images.forEach(image => { image.loading = "eager"; });
        primed = true;
      }
      const isStatic = reduced() || !canLoop;
      container.dataset.static = String(isStatic);
      container.dataset.playing = String(!isStatic && enabled && visible && !doc.hidden && !focused);
      playback.hidden = isStatic;
      playback.disabled = isStatic;
      playback.dataset.state = enabled ? "playing" : "paused";
      playback.setAttribute("aria-label", enabled ? "Pause gallery" : "Play gallery");
      playback.setAttribute("title", enabled ? "Pause gallery" : "Play gallery");
      container.tabIndex = entries.length ? 0 : -1;
    }
    function makeGrid(duplicate) {
      const grid = doc.createElement("div");
      grid.className = "gallery-photo-grid";
      if (duplicate) {
        grid.setAttribute("aria-hidden", "true");
        grid.setAttribute("inert", "");
      }
      entries.forEach((entry, index) => {
        const tile = doc.createElement("div"), image = doc.createElement("img");
        tile.className = "gallery-photo";
        image.src = url(localImage(entry.thumbnail) ? entry.thumbnail : entry.image);
        image.alt = duplicate ? "" : (entry.description || entry.condition || "Reviewed training photograph");
        image.width = 360; image.height = 480;
        image.loading = !duplicate && index < 24 ? "eager" : "lazy";
        images.push(image);
        image.decoding = "async";
        image.addEventListener("error", () => {
          const fallback = doc.createElement("span");
          fallback.className = "gallery-image-missing";
          fallback.textContent = "Photograph unavailable";
          image.replaceWith(fallback);
        }, {once: true});
        tile.append(image); grid.append(tile);
      });
      return grid;
    }

    container.replaceChildren();
    status.textContent = entries.length ? `${entries.length} photographs` : "No photographs available";
    if (entries.length) {
      track.append(makeGrid(false));
      if (canLoop) track.append(makeGrid(true));
      container.append(track);
    } else {
      container.textContent = "The reviewed photographs are unavailable. Download the annotated dataset below.";
    }
    playback.onclick = () => { enabled = !enabled; sync(); };
    on(container, "focusin", () => { focused = true; sync(); });
    on(container, "focusout", event => { focused = container.contains(event.relatedTarget); sync(); });
    on(doc, "visibilitychange", sync);
    if (motion?.addEventListener) {
      on(motion, "change", () => {
        // A changed system preference never starts motion without another Play action.
        if (reduced()) enabled = false;
        sync();
      });
    }
    if (scope.IntersectionObserver) {
      const observer = new scope.IntersectionObserver(([entry]) => {
        visible = entry.isIntersecting;
        sync();
      }, {threshold: 0});
      observer.observe(container);
      cleanups.push(() => observer.disconnect());
    }
    container._duckGalleryCleanup = () => {
      enabled = false;
      sync();
      cleanups.forEach(cleanup => cleanup());
      playback.onclick = null;
    };
    sync();
  }
  scope.DuckGallery = {mount};
  if (typeof module !== "undefined" && module.exports) module.exports = {mount};
})(typeof window !== "undefined" ? window : globalThis);
