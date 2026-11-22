"use strict";

const guide = document.querySelector(".guide-layout");
const entries = Array.from(guide.querySelectorAll("nav a[href^='#']"), link => ({
  link,
  section: document.getElementById(link.hash.slice(1))
})).filter(entry => entry.section);

// Several short sections can share the same final scroll position.
let requestedHash = location.hash;
let wasAtBottom = false;
let current;

function markReadingSection() {
  const root = document.documentElement;
  const anchorLine = parseFloat(getComputedStyle(root).scrollPaddingTop)
    + parseFloat(getComputedStyle(entries[0].section).scrollMarginTop) + 1;
  const remaining = Math.max(0, root.scrollHeight - root.clientHeight - window.scrollY);
  const atBottom = window.scrollY > 0 && remaining <= 1;
  if (wasAtBottom && !atBottom) requestedHash = "";
  wasAtBottom = atBottom;

  // Near the end, short sections may never reach the top of the viewport.
  const lastTopAtBottom = entries.at(-1).section.getBoundingClientRect().top - remaining;
  const progress = Math.max(0, 1 - remaining / root.clientHeight);
  const readingLine = anchorLine + progress * Math.max(0, lastTopAtBottom - anchorLine);
  let next = entries.find(({link, section}) => {
    if (link.hash !== requestedHash) return false;
    const offset = section.getBoundingClientRect().top - anchorLine;
    return Math.abs(offset) <= 2 || (atBottom && offset >= -2);
  });
  if (!next) {
    next = entries[0];
    for (const entry of entries) {
      if (entry.section.getBoundingClientRect().top > readingLine + 1) break;
      next = entry;
    }
  }
  if (next === current) return;
  current?.link.removeAttribute("aria-current");
  next.link.setAttribute("aria-current", "location");
  current = next;
}

for (const {link} of entries) {
  link.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    requestedHash = link.hash;
    markReadingSection();
  });
}
window.addEventListener("hashchange", () => {
  requestedHash = location.hash;
  markReadingSection();
});
window.addEventListener("scroll", markReadingSection, {passive:true});
window.addEventListener("resize", markReadingSection);
window.addEventListener("pageshow", markReadingSection);
new ResizeObserver(markReadingSection).observe(guide);
markReadingSection();
