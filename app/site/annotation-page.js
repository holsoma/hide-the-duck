/* Navigation and theme controls for the separate browser annotation page. */
(function () {
  "use strict";
  const toggle = document.getElementById("theme-toggle");
  function setTheme(theme) {
    const chosen = theme === "light" ? "light" : "dark";
    document.documentElement.dataset.theme = chosen;
    toggle.textContent = chosen === "dark" ? "Light mode" : "Dark mode";
    toggle.setAttribute("aria-label", `Switch to ${chosen === "dark" ? "light" : "dark"} mode`);
    document.querySelector('meta[name="theme-color"]').content = chosen === "dark" ? "#13221c" : "#f0f1e8";
    try { localStorage.setItem("hide-duck-theme", JSON.stringify(chosen)); } catch { /* Storage is optional. */ }
  }
  let theme = "dark";
  try { theme = JSON.parse(localStorage.getItem("hide-duck-theme")) || theme; } catch { /* Storage is optional. */ }
  setTheme(theme);
  toggle.addEventListener("click", () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));

  const menu = document.querySelector(".menu-button");
  const navigation = document.getElementById("navigation");
  function closeMenu() {
    menu.setAttribute("aria-expanded", "false");
    navigation.classList.remove("is-open");
  }
  menu.addEventListener("click", () => {
    const open = menu.getAttribute("aria-expanded") !== "true";
    menu.setAttribute("aria-expanded", String(open));
    navigation.classList.toggle("is-open", open);
  });
  navigation.querySelectorAll("a").forEach(link => link.addEventListener("click", closeMenu));
  document.addEventListener("keydown", event => { if (event.key === "Escape") closeMenu(); });

  if (document.documentElement.dataset.siteMode === "static") {
    document.querySelector("[data-guide-link]").href = "source-docs/data-guide.md.txt";
  }
})();
