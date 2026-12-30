(() => {
  const root = document.documentElement;
  const system = matchMedia("(prefers-color-scheme: dark)");
  const shared = location.protocol === "https:" && [
    "www.felipecustodio.dev",
    "cv.felipecustodio.dev",
    "blog.felipecustodio.dev",
    "design.felipecustodio.dev",
  ].includes(location.hostname);

  function readPreference() {
    if (shared) {
      try {
        const match = document.cookie.match(/(?:^|;\s*)fc_theme=(dark|light)(?:;|$)/);
        if (match) return match[1];
      } catch {}
    }
    try {
      const value = localStorage.getItem("theme");
      if (value === "light" || value === "dark") return value;
    } catch {}
    return null;
  }

  let stored = readPreference();
  let choice = stored;
  const current = () => choice ?? (system.matches ? "dark" : "light");
  root.dataset.theme = current();

  function initialize() {
    const controls = document.querySelectorAll('button.theme-toggle[type="button"]');

    function render() {
      root.dataset.theme = current();
      const dark = root.dataset.theme === "dark";
      for (const button of controls) {
        const pt = button.matches(":lang(pt)");
        const text = dark
          ? button.dataset.labelLight || (pt ? "Modo claro" : "Light mode")
          : button.dataset.labelDark || (pt ? "Modo escuro" : "Dark mode");
        const action = dark
          ? button.dataset.switchLight || (pt ? "Mudar para o modo claro" : "Switch to light mode")
          : button.dataset.switchDark || (pt ? "Mudar para o modo escuro" : "Switch to dark mode");
        button.setAttribute("aria-pressed", String(dark));
        button.setAttribute("aria-label", action);
        if (button.hasAttribute("title")) button.title = action;
        const label = button.querySelector(".theme-toggle__label");
        if (label) label.textContent = text;
        button.dataset.themeReady = "";
        button.hidden = false;
      }
    }

    function toggle() {
      choice = root.dataset.theme === "dark" ? "light" : "dark";
      render();
      try {
        localStorage.setItem("theme", choice);
      } catch {}
      if (shared) {
        try {
          document.cookie = `fc_theme=${choice}; Domain=felipecustodio.dev; Path=/; Max-Age=31536000; SameSite=Lax; Secure`;
        } catch {}
      }
      stored = readPreference();
    }

    function reconcile() {
      const next = readPreference();
      if (stored !== next) {
        stored = next;
        choice = next;
      }
      if (root.dataset.theme !== current()) render();
    }

    render();
    for (const button of controls) button.addEventListener("click", toggle);
    window.addEventListener("pageshow", reconcile);
    window.addEventListener("focus", reconcile);
    window.addEventListener("storage", reconcile);
    system.addEventListener("change", reconcile);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initialize, { once: true });
  } else {
    initialize();
  }
})();
