"use strict";

const chapterNav = document.querySelector(".chapter-index");
const chapters = [...document.querySelectorAll(".chapter")];
const chapterLinks = [...chapterNav.querySelectorAll("a")];

function selectChapter(id) {
  const selected = chapters.find(chapter => chapter.id === id) || chapters[0];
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

for (const clip of document.querySelectorAll(".clip[data-workflow-clip]")) {
  if (!clip.dataset.workflowClip || !clip.dataset.captions) continue;
  const video = document.createElement("video");
  video.controls = true;
  video.playsInline = true;
  video.preload = "none";
  video.src = clip.dataset.workflowClip;
  video.poster = clip.dataset.poster;
  const track = document.createElement("track");
  track.kind = "captions";
  track.srclang = "en";
  track.label = "English";
  track.src = clip.dataset.captions;
  video.append(track);
  clip.querySelector(".clip-frame").replaceChildren(video);
  clip.querySelector(".clip-status").textContent = "Guided video";
}
