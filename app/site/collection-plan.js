/* Personal planning notes. No server, shared database or automatic completion. */
(function () {
  "use strict";
  const key = "hide-duck-collection-plan-v1";
  if (document.documentElement.dataset.siteMode === "static") {
    document.querySelectorAll('a[href^="docs/"]').forEach(link => {
      link.setAttribute("href", "source-docs/" + link.getAttribute("href").slice(5) + ".txt");
    });
  }
  const statuses = ["not-started", "in-progress", "blocked", "complete"];
  const tasks = [...document.querySelectorAll("[data-task]")];
  const message = document.getElementById("plan-message");
  function report(text) { message.textContent = text; }
  function snapshot() {
    return { format: "hide-duck-team-plan", version: 1, exportedAt: new Date().toISOString(),
      tasks: tasks.map(task => ({ id: task.dataset.task,
        owner: task.querySelector('[data-field="owner"]').value.trim(),
        status: task.querySelector('[data-field="status"]').value,
        evidence: task.querySelector('[data-field="evidence"]').value.trim() })) };
  }
  function validate(value) {
    if (!value || value.format !== "hide-duck-team-plan" || value.version !== 1
      || !Array.isArray(value.tasks) || value.tasks.length !== tasks.length) throw new Error("Choose a complete version 1 team checklist JSON.");
    const ids = new Set();
    for (const item of value.tasks) {
      if (!item || !tasks.some(task => task.dataset.task === item.id) || ids.has(item.id)
        || !statuses.includes(item.status) || typeof item.owner !== "string" || item.owner.length > 120
        || typeof item.evidence !== "string" || item.evidence.length > 1000) throw new Error("The checklist contains an invalid task. Existing notes were kept.");
      ids.add(item.id);
    }
    return value;
  }
  function progress() {
    const complete = tasks.filter(task => task.querySelector('[data-field="status"]').value === "complete").length;
    document.getElementById("plan-progress").textContent = `${complete} of ${tasks.length} tasks marked complete in this browser`;
  }
  function restore(value) {
    validate(value);
    for (const item of value.tasks) {
      const task = tasks.find(element => element.dataset.task === item.id);
      for (const field of ["owner", "status", "evidence"]) task.querySelector(`[data-field="${field}"]`).value = item[field];
    }
    progress();
  }
  function save() {
    progress();
    try { localStorage.setItem(key, JSON.stringify(snapshot())); report("Saved in this browser. Export the checklist to share it with teammates."); }
    catch { report("Browser storage is unavailable. Export your checklist before leaving this page."); }
  }
  try { const saved = localStorage.getItem(key); if (saved) restore(JSON.parse(saved)); }
  catch { report("Saved notes could not be loaded. You can import a checklist backup."); }
  progress();
  tasks.forEach(task => task.querySelectorAll("input, select").forEach(field => field.addEventListener("input", save)));
  document.getElementById("plan-export").addEventListener("click", () => {
    const blob = new Blob([JSON.stringify(snapshot(), null, 2) + "\n"], {type: "application/json"});
    const url = URL.createObjectURL(blob), link = document.createElement("a");
    link.href = url; link.download = `hide-duck-checklist-${new Date().toISOString().slice(0, 10)}.json`;
    link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    report("Checklist exported. It contains task notes, not images or model results.");
  });
  document.getElementById("plan-import").addEventListener("change", async event => {
    const file = event.target.files[0]; if (!file) return;
    try {
      if (file.size > 100000) throw new Error("The checklist is too large. Choose a checklist JSON under 100 KB.");
      restore(JSON.parse(await file.text())); save();
      report("Imported checklist replaced your local task notes. It has not updated anyone else's browser.");
    } catch (error) { report(error instanceof SyntaxError ? "The file is not valid JSON. Existing notes were kept." : error.message); }
    event.target.value = "";
  });
})();
