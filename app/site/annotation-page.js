/* Resolve the annotation guide in local and exported site copies. */
(function () {
  "use strict";
  if (document.documentElement.dataset.siteMode === "static") {
    document.querySelector("[data-guide-link]").href = "source-docs/data-guide.md.txt";
    document.querySelector("[data-experiment-link]").href = "source-docs/occlusion-experiment.md.txt";
  }
})();
