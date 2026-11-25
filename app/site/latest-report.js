"use strict";
(async () => {
  try {
    const response = await fetch("assets/reports.json");
    if (!response.ok) return;
    const reports = await response.json();
    const latest = reports.filter(r => Number.isFinite(Date.parse(r.published))).sort((a,b) => Date.parse(b.published) - Date.parse(a.published))[0];
    if (!latest) return;
    const url = new URL(latest.url);
    if (url.protocol !== "https:" || !["wandb.ai","forge.coreweave.com"].includes(url.host) || !url.pathname.includes("/reports/") || url.username || url.password) return;
    document.getElementById("report-title").textContent = latest.title;
    const reportDate = document.getElementById("report-date");
    reportDate.dateTime = latest.published;
    reportDate.textContent = new Intl.DateTimeFormat("en-GB", {
      day: "numeric", month: "long", year: "numeric", timeZone: "Asia/Singapore"
    }).format(new Date(latest.published));
    document.getElementById("report-link").href = url.href;
    url.searchParams.set("view","embed");
    const details = document.getElementById("latest-report-disclosure");
    function toggleReport() {
      if (!details.open) {
        details.querySelector("iframe")?.remove();
      } else if (!details.querySelector("iframe")) {
        const frame = document.createElement("iframe");
        frame.title = latest.title;
        frame.referrerPolicy = "no-referrer";
        frame.src = url.href;
        details.append(frame);
      }
    }
    details.addEventListener("toggle", toggleReport);
    toggleReport();
  } catch { /* The page already includes the published report link. */ }
})();
