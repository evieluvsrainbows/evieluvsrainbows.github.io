// Marks the release being read in the version list. The page works without it.
const links = new Map([...document.querySelectorAll(".versions a")].map((a) => [a.hash.slice(1), a]));
const releases = [...document.querySelectorAll(".release")];
let queued = false;

function mark() {
  queued = false;
  // The last release whose top has passed the upper third of the window.
  const atEnd = innerHeight + scrollY >= document.documentElement.scrollHeight - 2;
  const current = atEnd ? releases.at(-1) : releases.findLast((r) => r.getBoundingClientRect().top < innerHeight / 3) ?? releases[0];
  for (const [id, link] of links) {
    if (id !== current.id) link.removeAttribute("aria-current");
    else if (!link.hasAttribute("aria-current")) {
      link.setAttribute("aria-current", "true");
      reveal(link);
    }
  }
}

// Keeps the current version in view when the list scrolls: sideways on small screens, down on short ones.
function reveal(link) {
  const list = link.closest(".versions");
  const box = list.getBoundingClientRect(), item = link.getBoundingClientRect();
  if (item.left < box.left || item.right > box.right - 40) list.scrollLeft += item.left - box.left - 4;
  if (item.top < box.top) list.scrollTop += item.top - box.top - 4;
  else if (item.bottom > box.bottom) list.scrollTop += item.bottom - box.bottom + 4;
}

function queue() {
  if (!queued) requestAnimationFrame(mark);
  queued = true;
}

addEventListener("scroll", queue, { passive: true });
addEventListener("resize", queue);
// Opening or closing a group moves the releases below it.
new ResizeObserver(queue).observe(document.body);
mark();
