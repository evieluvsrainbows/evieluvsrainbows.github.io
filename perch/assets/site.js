// Small progressive enhancements. The site works fully without this file.
(() => {
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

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
