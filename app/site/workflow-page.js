"use strict";

const chapterNav = document.querySelector(".chapter-index");
const chapters = [...document.querySelectorAll(".chapter")];
const chapterLinks = [...chapterNav.querySelectorAll("a")];
const previous = document.getElementById("previous-chapter");
const next = document.getElementById("next-chapter");
let position = 0;

function selectChapter(id) {
  const selected = chapters.find(chapter => chapter.id === id) || chapters[0];
  position = chapters.indexOf(selected);
  previous.disabled = position === 0;
  next.disabled = position === chapters.length - 1;
  document.getElementById("chapter-count").textContent = (position + 1) + " of " + chapters.length;
  for (const chapter of chapters) {
    chapter.hidden = chapter !== selected;
    if (chapter.hidden) chapter.querySelector("video")?.pause();
  }
  for (const link of chapterLinks) {
    if (link.hash === "#" + selected.id) link.setAttribute("aria-current", "step");
    else link.removeAttribute("aria-current");
  }
}

const archiveSections = {journal:"proposal", baseline:"pilot", process:"local-tools",
  "training-gallery":"pilot", documents:"pivot", collection:"capture", comparison:"pivot", delivery:"retraining"};
function followBookmark() {
  const id = location.hash.slice(1);
  if (Object.hasOwn(archiveSections, id)) {
    location.replace("timeline.html#" + archiveSections[id]);
    return;
  }
  selectChapter(id);
  // Keep the chapter list in view when opening a shared recording link.
  if (chapters.some(chapter => chapter.id === id)) chapterNav.closest("section").scrollIntoView();
}
chapterNav.addEventListener("click", event => {
  const link = event.target.closest("a");
  if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  if (location.hash !== link.hash) history.pushState(null, "", link.hash);
  selectChapter(link.hash.slice(1));
});
window.addEventListener("hashchange", followBookmark);
window.addEventListener("popstate", followBookmark);
document.querySelector(".chapter-controls").hidden = false;
for (const [button, direction] of [[previous, -1], [next, 1]]) {
  button.addEventListener("click", () => {
    const chapter = chapters[position + direction];
    if (!chapter) return;
    history.pushState(null, "", "#" + chapter.id);
    selectChapter(chapter.id);
    const heading = chapter.querySelector("h3");
    heading.tabIndex = -1;
    heading.focus({preventScroll:true});
    chapter.scrollIntoView({block:"start"});
  });
}
followBookmark();

const zoom = document.getElementById("detail-view");
zoom.hidden = false;
zoom.addEventListener("click", () => {
  const pair = zoom.previousElementSibling;
  const enlarged = pair.classList.toggle("enlarged");
  for (const image of pair.querySelectorAll("img")) {
    if (enlarged) {
      image.dataset.originalSizes = image.sizes;
      image.sizes = Math.ceil(image.clientWidth * 2.5) + "px";
    } else {
      image.sizes = image.dataset.originalSizes;
    }
  }
  zoom.setAttribute("aria-pressed", String(enlarged));
  zoom.title = enlarged ? "Restore the full views" : "Enlarge the ducks";
});
