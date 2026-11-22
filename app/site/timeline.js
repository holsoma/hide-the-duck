"use strict";
function openLinkedEntry() {
  const id = location.hash.slice(1);
  const entry = document.getElementById(id === "b0" ? "pilot" : id);
  if (entry instanceof HTMLDetailsElement) {
    entry.open = true;
    entry.scrollIntoView();
  }
}
openLinkedEntry();
window.addEventListener("hashchange", openLinkedEntry);
