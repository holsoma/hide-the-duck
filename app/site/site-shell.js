/* Shared navigation and theme preferences for every project page. */
(function () {
  "use strict";
  const toggle = document.getElementById("theme-toggle");
  const menu = document.getElementById("nav-menu");
  const navigation = document.getElementById("navigation");
  const themeKey = "hide-duck-theme";
  function setTheme(theme, persist = true) {
    const chosen = theme === "light" ? "light" : "dark";
    document.documentElement.dataset.theme = chosen;
    const label = `Switch to ${chosen === "dark" ? "light" : "dark"} mode`;
    toggle.setAttribute("aria-label", label);
    toggle.setAttribute("title", label);
    document.querySelector('meta[name="theme-color"]').content = chosen === "dark" ? "#13221c" : "#f0f1e8";
    if (persist) {
      try { localStorage.setItem(themeKey, JSON.stringify(chosen)); } catch { /* Optional preference. */ }
    }
  }
  let theme = "dark";
  try { theme = JSON.parse(localStorage.getItem(themeKey)) || theme; } catch { /* Optional preference. */ }
  setTheme(theme);
  toggle.addEventListener("click", () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
  window.addEventListener("storage", event => {
    if (event.key !== themeKey) return;
    try { setTheme(JSON.parse(event.newValue), false); } catch { /* Ignore invalid preferences. */ }
  });

  function setMenu(open, returnFocus = false) {
    menu.setAttribute("aria-expanded", String(open));
    menu.setAttribute("aria-label", open ? "Close navigation menu" : "Open navigation menu");
    navigation.classList.toggle("is-open", open);
    if (returnFocus) menu.focus();
  }
  const toolsMenu = navigation.querySelector?.(".tools-menu");
  if (toolsMenu) {
    toolsMenu.addEventListener("keydown", event => {
      if (event.key === "Escape" && toolsMenu.open) {
        event.preventDefault(); event.stopPropagation();
        toolsMenu.open = false; toolsMenu.querySelector("summary").focus();
      }
    });
    document.addEventListener("click", event => {
      if (!toolsMenu.contains(event.target)) toolsMenu.open = false;
    });
  }
  menu.addEventListener("click", () => setMenu(menu.getAttribute("aria-expanded") !== "true"));
  navigation.querySelectorAll("a").forEach(link => link.addEventListener("click", () => setMenu(false)));
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && menu.getAttribute("aria-expanded") === "true") {
      event.preventDefault(); setMenu(false, true);
    }
  });
  document.addEventListener("click", event => {
    if (menu.getAttribute("aria-expanded") === "true" && !navigation.contains(event.target) && !menu.contains(event.target)) {
      setMenu(false);
    }
  });
  window.matchMedia("(min-width: 961px)").addEventListener("change", event => {
    if (event.matches) setMenu(false);
  });
})();
