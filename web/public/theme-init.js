// Apply the saved theme before the app renders, so the page does not flash. Light until the visitor picks dark.
(function () {
  try {
    var t = localStorage.getItem("spu_theme");
    if (t !== "light" && t !== "dark") { t = "light"; }
    document.documentElement.setAttribute("data-theme", t);
  } catch (e) { document.documentElement.setAttribute("data-theme", "light"); }
})();
