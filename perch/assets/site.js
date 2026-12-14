// Small progressive enhancements. The site works fully without this file.
(() => {
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Mobile menu, built from the header's own links so every page's list stays in step with its nav.
  // Without this script, small screens keep showing the header links themselves.
  const nav = document.querySelector(".site-header .nav");
  if (nav) {
    const icons = {
      home: '<path d="M4 10.5L12 4l8 6.5V19a1 1 0 0 1-1 1h-4.5v-5.5h-5V20H5a1 1 0 0 1-1-1z"/>',
      features: '<path d="M10 2.5c.5 3.9 2.6 6 6.5 6.5-3.9.5-6 2.6-6.5 6.5-.5-3.9-2.6-6-6.5-6.5 3.9-.5 6-2.6 6.5-6.5z"/><path d="M18 13c.3 2.2 1.3 3.2 3.5 3.5-2.2.3-3.2 1.3-3.5 3.5-.3-2.2-1.3-3.2-3.5-3.5 2.2-.3 3.2-1.3 3.5-3.5z"/>',
      privacy: '<path d="M12 21.5s7.5-3.6 7.5-9.4V5.4L12 2.5 4.5 5.4v6.7c0 5.8 7.5 9.4 7.5 9.4z"/><path d="M9 12l2.2 2.2L15.5 10"/>',
      terms: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
      "whats-new": '<circle cx="12" cy="12" r="9"/><path d="M12 7.5V12l3 2"/>',
      support: '<path d="M5 4h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-8l-5 3.5V17H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z"/><path d="M8 9h8M8 12.5h5"/>',
    };
    const kindOf = (path) => (path.match(/\/(features|whats-new|privacy|terms|support)\/$/) || [, "home"])[1];
    const here = location.pathname.replace(/index\.html$/, "");
    const svg = (body, cls) => `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;

    const sources = [nav.querySelector(".brand"), ...nav.querySelectorAll(".nav-links a")].filter(Boolean);
    const items = sources.map((a, i) => {
      const url = new URL(a.href);
      const kind = kindOf(url.pathname);
      const label = a.classList.contains("brand") ? "Home" : a.textContent.trim();
      const current = url.pathname === here ? ' aria-current="page"' : "";
      return `<li style="--i:${i}"><a href="${a.getAttribute("href")}" data-kind="${kind}"${current}>` +
        `<span class="menu-tile">${svg(icons[kind], "")}</span><span class="menu-label">${label}</span>` +
        svg('<path d="M9 6l6 6-6 6"/>', "menu-chev") + "</a></li>";
    });

    const button = document.createElement("button");
    button.type = "button";
    button.className = "menu-btn";
    button.setAttribute("aria-expanded", "false");
    button.setAttribute("aria-controls", "site-menu");
    button.innerHTML = '<span class="visually-hidden">Menu</span><span class="menu-icon" aria-hidden="true"><span></span><span></span></span>';
    nav.append(button);

    const panel = document.createElement("div");
    panel.id = "site-menu";
    panel.className = "site-menu";
    panel.innerHTML = `<ul>${items.join("")}</ul>`;
    nav.parentElement.append(panel);

    const header = nav.closest(".site-header");
    // Gives Safari a dimmed colour for the status bar while the menu is open: see .menu-statusbar in style.css.
    const statusbar = document.createElement("div");
    statusbar.className = "menu-statusbar";
    statusbar.setAttribute("aria-hidden", "true");
    header.prepend(statusbar);
    let closingTimer;
    const setOpen = (open, { focusButton = false } = {}) => {
      button.setAttribute("aria-expanded", String(open));
      button.querySelector(".visually-hidden").textContent = open ? "Close menu" : "Menu";
      // On <html>: style.css dims the page and holds taps while it is set.
      const root = document.documentElement;
      const wasOpen = root.classList.contains("menu-open");
      root.classList.toggle("menu-open", open);
      // Keeps the status bar layer a moment after closing, so Safari re-tints the status bar (see style.css).
      clearTimeout(closingTimer);
      root.classList.toggle("menu-closing", wasOpen && !open);
      if (wasOpen && !open) closingTimer = setTimeout(() => root.classList.remove("menu-closing"), 600);
      if (!open) panel.classList.remove("settled");
      if (open) panel.querySelector("a")?.focus({ preventScroll: true });
      else if (focusButton) button.focus();
    };
    const isOpen = () => button.getAttribute("aria-expanded") === "true";

    button.addEventListener("click", () => setOpen(!isOpen()));
    // Once the panel has finished unrolling, drop its clip so its shadow shows.
    panel.addEventListener("transitionend", (e) => {
      if (e.target === panel && e.propertyName === "clip-path" && isOpen()) panel.classList.add("settled");
    });
    // The dimmed page ignores taps while the menu is open (see style.css); a tap anywhere outside the header closes it.
    document.addEventListener("click", (e) => {
      if (isOpen() && !header.contains(e.target)) { e.preventDefault(); setOpen(false); }
    }, true);
    // Hold the page still while the menu is open, so Safari's toolbar can't collapse or expand underneath it.
    // The panel itself may still scroll, on a short landscape screen.
    const holdScroll = (e) => { if (isOpen() && !panel.contains(e.target)) e.preventDefault(); };
    document.addEventListener("touchmove", holdScroll, { passive: false });
    document.addEventListener("wheel", holdScroll, { passive: false });
    panel.addEventListener("click", (e) => { if (e.target.closest("a")) setOpen(false); });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && isOpen()) { e.preventDefault(); setOpen(false, { focusButton: true }); }
    });
    // Close when focus moves out of the header, such as tabbing past the last link.
    header.addEventListener("focusout", (e) => {
      if (isOpen() && e.relatedTarget && !header.contains(e.relatedTarget)) setOpen(false);
    });
    // The button only shows on small screens; close the menu if the window grows past them.
    const small = window.matchMedia("(max-width: 760px)");
    small.addEventListener("change", () => { if (!small.matches) setOpen(false); });
  }

  // Fade sections in as they scroll into view.
  const reveals = document.querySelectorAll(".reveal");
  if (!reduce && "IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => {
      for (const e of entries) {
        if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
      }
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    reveals.forEach((el) => io.observe(el));
  } else {
    reveals.forEach((el) => el.classList.add("in"));
  }

  // Highlight the current section in the privacy policy's contents list.
  const links = [...document.querySelectorAll(".toc a[href^='#']")];
  if (links.length && "IntersectionObserver" in window) {
    const byId = new Map(links.map((a) => [a.getAttribute("href").slice(1), a]));
    const visible = new Set();
    const spy = new IntersectionObserver((entries) => {
      for (const e of entries) e.isIntersecting ? visible.add(e.target.id) : visible.delete(e.target.id);
      const current = [...byId.keys()].find((id) => visible.has(id));
      if (!current) return;
      links.forEach((a) => {
        const on = a === byId.get(current);
        a.classList.toggle("active", on);
        on ? a.setAttribute("aria-current", "location") : a.removeAttribute("aria-current");
      });
    }, { rootMargin: "-90px 0px -60% 0px" });
    byId.forEach((_, id) => { const h = document.getElementById(id); if (h) spy.observe(h); });
  }

  // Privacy page: reading progress bar.
  const bar = document.querySelector(".read-progress");
  const policy = document.getElementById("policy");
  if (bar && policy) {
    let ticking = false;
    const update = () => {
      const r = policy.getBoundingClientRect();
      const total = r.height - window.innerHeight * 0.6;
      const p = Math.min(1, Math.max(0, (window.innerHeight * 0.4 - r.top) / Math.max(1, total)));
      bar.style.setProperty("--progress", p.toFixed(4));
      ticking = false;
    };
    const onScroll = () => { if (!ticking) { ticking = true; requestAnimationFrame(update); } };
    addEventListener("scroll", onScroll, { passive: true });
    addEventListener("resize", onScroll);
    update();
  }

  // Print button.
  document.querySelectorAll("[data-print]").forEach((b) => b.addEventListener("click", () => window.print()));

  // Contents list: collapsed by default on narrow screens, and closes after picking a section there.
  const tocDetails = document.querySelector(".toc details");
  if (tocDetails) {
    const narrow = window.matchMedia("(max-width: 960px)");
    const sync = () => { tocDetails.open = !narrow.matches; };
    sync();
    narrow.addEventListener("change", sync);
    tocDetails.addEventListener("click", (e) => {
      if (narrow.matches && e.target.closest("a")) tocDetails.open = false;
    });
  }
})();
