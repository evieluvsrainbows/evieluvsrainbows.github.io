// Copy buttons. They stay hidden when the clipboard isn't available.
for (const button of document.querySelectorAll("[data-copy]")) {
  if (!navigator.clipboard) continue;
  let reset;
  button.hidden = false;
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(document.getElementById(button.dataset.copy).textContent);
      button.textContent = "Copied";
    } catch {
      button.textContent = "Select and copy";
    }
    clearTimeout(reset);
    reset = setTimeout(() => (button.textContent = "Copy"), 2000);
  });
}

// The menu on small screens. It opens and closes without this; this also closes it when you'd expect.
const menu = document.querySelector(".menu");
document.addEventListener("click", (event) => {
  if (!event.target.closest(".menu summary")) menu.open = false;
});
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape" || !menu.open) return;
  menu.open = false;
  menu.querySelector("summary").focus();
});
menu.addEventListener("focusout", (event) => {
  if (event.relatedTarget && !menu.contains(event.relatedTarget)) menu.open = false;
});

// Holds the page still behind the open menu, so Safari's toolbar can't move underneath it. The menu itself can still scroll.
// Pinching on a trackpad arrives as a wheel event with ctrlKey set, and may still zoom.
const hold = (event) => {
  if (event.ctrlKey) return;
  const list = menu.querySelector("ul");
  const inList = list.contains(event.target) && list.scrollHeight > list.clientHeight;
  if (menu.open && getComputedStyle(menu).display !== "none" && !inList) event.preventDefault();
};
document.addEventListener("touchmove", hold, { passive: false });
document.addEventListener("wheel", hold, { passive: false });

// Phones and tablets can't use a Mac download, so they get a way to send themselves the page.
const share = document.querySelector(".share");
if (matchMedia("(hover: none) and (pointer: coarse)").matches && (navigator.share || navigator.clipboard)) {
  document.documentElement.classList.add("handheld");
  if (share) {
    const label = navigator.share ? "Share to your Mac" : share.textContent;
    const url = document.querySelector("link[rel=canonical]").href;
    let reset;
    share.textContent = label;
    share.hidden = false;
    share.addEventListener("click", async () => {
      try {
        if (navigator.share) return await navigator.share({ title: "Cirrus", url });
        await navigator.clipboard.writeText(url);
        share.textContent = "Link copied";
      } catch (error) {
        if (error.name === "AbortError") return;
        share.textContent = "Couldn’t share the link";
      }
      clearTimeout(reset);
      reset = setTimeout(() => (share.textContent = label), 2000);
    });
  }
}

// Marks the section being read in the navigation. Sections without a link there clear the mark.
const sections = [...document.querySelectorAll("main section")];
if (sections.length) {
  const links = [...document.querySelectorAll('.nav a[href^="#"]')];
  let queued = false;
  const mark = () => {
    queued = false;
    const current = sections.findLast((s) => s.getBoundingClientRect().top < innerHeight / 3);
    for (const link of links) {
      if (current && link.hash === `#${current.id}`) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    }
  };
  const queue = () => {
    if (!queued) requestAnimationFrame(mark);
    queued = true;
  };
  addEventListener("scroll", queue, { passive: true });
  // Also when a disclosure opens or closes, or the window is resized.
  new ResizeObserver(queue).observe(document.body);
  mark();
}
