// Runs in <head>, before the page paints: applies the light/dark choice saved by the toggle,
// so a visitor who picked a theme never sees the other one flash first.
(() => {
  try {
    const t = localStorage.getItem("pp_theme");
    if (t === "light" || t === "dark") document.documentElement.dataset.theme = t;
  } catch { /* storage blocked: follow the system setting */ }
})();
