// Light/dark theme: saved choice in localStorage, otherwise follows the system setting.
// Loaded in <head> (not deferred) so the page never flashes the wrong theme.
(function () {
  var KEY = "spu_theme";
  var root = document.documentElement;
  function saved() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function system() { return window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"; }
  function apply(t) { root.setAttribute("data-theme", t); }
  apply(saved() || system());

  function label(btn) {
    var dark = root.getAttribute("data-theme") === "dark";
    btn.textContent = dark ? "โหมดสว่าง" : "โหมดมืด";
    btn.setAttribute("aria-pressed", dark ? "true" : "false");
  }
  document.addEventListener("DOMContentLoaded", function () {
    var btn = document.getElementById("theme-toggle");
    if (!btn) return;
    btn.hidden = false;
    label(btn);
    btn.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      apply(next);
      try { localStorage.setItem(KEY, next); } catch (e) {}
      label(btn);
    });
  });
  if (window.matchMedia) {
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", function (e) {
      if (!saved()) apply(e.matches ? "dark" : "light");
    });
  }
})();
