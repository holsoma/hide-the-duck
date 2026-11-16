"use strict";
(() => {
  const category = document.getElementById("diagnostic-category");
  const outcome = document.getElementById("diagnostic-outcome");
  const count = document.getElementById("diagnostic-count");
  const images = [...document.querySelectorAll(".diagnostic-gallery figure")];
  function filter() {
    let visible = 0;
    for (const image of images) {
      const misses = Number(image.dataset.misses);
      const falseBoxes = Number(image.dataset.false);
      const matchCategory = category.value === "all" || category.value === image.dataset.category;
      const matchOutcome = outcome.value === "all" ||
        (outcome.value === "misses" && misses > 0) ||
        (outcome.value === "false" && falseBoxes > 0) ||
        (outcome.value === "success" && misses === 0 && falseBoxes === 0);
      image.hidden = !(matchCategory && matchOutcome);
      if (!image.hidden) visible += 1;
    }
    count.textContent = `${visible} of ${images.length} images shown`;
  }
  category.addEventListener("change", filter);
  outcome.addEventListener("change", filter);
})();
