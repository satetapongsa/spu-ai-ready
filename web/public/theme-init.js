// Apply the saved or system theme before the app renders, so the page does not flash.
(function () {
  try {
    var t = localStorage.getItem("spu_theme");
    if (t !== "light" && t !== "dark") { t = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"; }
    document.documentElement.setAttribute("data-theme", t);
  } catch (e) { document.documentElement.setAttribute("data-theme", "light"); }
})();
