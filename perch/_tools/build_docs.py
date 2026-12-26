#!/usr/bin/env python3
"""Build Perch's document pages from the Markdown files in the app's repository, keeping the text word for word.

Usage:
    python3 perch/_tools/build_docs.py            # build every page
    python3 perch/_tools/build_docs.py privacy    # build one page (privacy or terms)

Each page reads its source from ~/Documents/Projects/iOS/Perch (PRIVACY.md, TERMS.md) and writes
perch/<name>/index.html. Before writing, it checks that the page's text matches the Markdown exactly,
and stops if it doesn't.

This folder's name starts with an underscore, so GitHub Pages' default (Jekyll) build doesn't publish it.
"""
import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.normpath(os.path.join(HERE, ".."))
SRC_DIR = os.path.expanduser("~/Documents/Projects/iOS/Perch")

DOCS = {
    "privacy": {
        "src": "PRIVACY.md",
        "nav": "Privacy Policy",
        "title": "Privacy Policy — Perch",
        "description": "Perch doesn't collect your data. Read how Perch handles your information, in plain language.",
        "og_title": "Perch Privacy Policy",
        "og_description": "The short version: I don't collect your data.",
        "skip": "Skip to the policy",
    },
    "terms": {
        "src": "TERMS.md",
        "nav": "Terms of Use",
        "title": "Terms of Use — Perch",
        "description": "The terms for using Perch, in plain language: follow Bluesky's rules, and no tolerance for abuse.",
        "og_title": "Perch Terms of Use",
        "og_description": "Be decent, follow Bluesky's rules, and use Perch at your own risk.",
        "skip": "Skip to the terms",
    },
}

MONTHS = "January February March April May June July August September October November December".split()


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def inline(text):
    """Escape, then apply the small subset of Markdown the documents use."""
    links = []

    def keep_link(m):
        links.append((m.group(1), m.group(2)))
        return f"\x00{len(links) - 1}\x00"

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", keep_link, text)
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)

    def strong(m):
        inner = m.group(1)
        # Settings paths ("Settings › Advanced › Clear Cache") get their own style.
        cls = ' class="path"' if "›" in inner else ""
        return f"<strong{cls}>{inner}</strong>"

    text = re.sub(r"\*\*(.+?)\*\*", strong, text)
    text = re.sub(r"(?<![*\w])\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)

    def put_link(m):
        label, href = links[int(m.group(1))]
        return f'<a href="{html.escape(href)}" rel="noopener">{inline(label)}</a>'

    return re.sub(r"\x00(\d+)\x00", put_link, text)


def parse(md, src_name):
    """Return (title, effective, blocks, toc) for a document's Markdown."""
    title = None
    effective = None
    blocks = []      # rendered article HTML blocks
    toc = []         # (id, heading)
    para = []
    items = []

    def flush_para():
        if para:
            text = " ".join(para)
            cls = ""
            if text.startswith("The short version:"):
                cls = ' class="summary"'
            elif re.match(r"^\*\*[^*]+\.\*\*", text):
                cls = ' class="lead-in"'
            blocks.append(f"<p{cls}>{inline(text)}</p>")
            para.clear()

    def flush_items():
        if items:
            lis = "\n".join(f"          <li>{inline(t)}</li>" for t in items)
            blocks.append(f"<ul>\n{lis}\n        </ul>")
            items.clear()

    for line in md.splitlines():
        s = line.strip()
        if s.startswith("<!--"):
            flush_para(); flush_items()
            blocks.append(s)
            continue
        if s.startswith("# "):
            title = s[2:]
            continue
        m = re.fullmatch(r"\*\*(Effective [^*]+)\*\*", s)
        if m and effective is None:
            effective = m.group(1)
            continue
        if s.startswith("## "):
            flush_para(); flush_items()
            h = s[3:]
            hid = slug(h)
            toc.append((hid, h))
            blocks.append(
                f'<h2 id="{hid}">{inline(h)}'
                f'<a class="anchor" href="#{hid}" aria-hidden="true" tabindex="-1">#</a></h2>'
            )
            continue
        if s.startswith("- "):
            flush_para()
            items.append(s[2:])
            continue
        if not s:
            flush_para(); flush_items()
            continue
        if items:  # continuation of a list item
            items[-1] += " " + s
        else:
            para.append(s)
    flush_para(); flush_items()

    if not (title and effective):
        sys.exit(f"{src_name} is missing its title or effective date")
    return title, effective, blocks, toc


def nav_items(current, indent, header=False):
    """The header and footer links shared by every document page."""
    pad = " " * indent
    out = []
    for name, doc in DOCS.items():
        href = "./" if name == current else f"../{name}/"
        aria = ' aria-current="page"' if name == current else ""
        label = doc["nav"]
        if header:
            # On narrow screens the header shows just the first word, so it fits on one line.
            first, _, rest = label.partition(" ")
            label = f'{first}<span class="hide-sm"> {rest}</span>'
        out.append(f'{pad}<li><a href="{href}"{aria}>{label}</a></li>')
    # The support page is hand-written, not generated, but sits alongside the documents.
    out.append(f'{pad}<li><a href="../support/">Support</a></li>')
    return "\n".join(out)


def render(name, doc, title, effective, blocks, toc):
    words = len(re.sub(r"<[^>]+>", " ", " ".join(blocks)).split())
    minutes = max(1, round(words / 220))
    iso = None
    mm = re.search(r"(" + "|".join(MONTHS) + r") (\d{1,2}), (\d{4})", effective)
    if mm:
        iso = f"{mm.group(3)}-{MONTHS.index(mm.group(1)) + 1:02d}-{int(mm.group(2)):02d}"

    article = "\n\n        ".join(blocks)
    toc_html = "\n".join(f'            <li><a href="#{i}">{inline(h)}</a></li>' for i, h in toc)
    eff_html = f'<time datetime="{iso}">{html.escape(effective)}</time>' if iso else html.escape(effective)
    url = f"https://evieluvsrainbows.github.io/perch/{name}/"
    # Apostrophes stay readable; the attributes are double-quoted.
    esc = lambda s: html.escape(s, quote=False).replace('"', "&quot;")

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <script>document.documentElement.classList.add("js")</script>
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{esc(doc["title"])}</title>
  <meta name="description" content="{esc(doc["description"])}">
  <meta name="theme-color" content="#cce8ff" media="(prefers-color-scheme: light)">
  <meta name="theme-color" content="#0a1433" media="(prefers-color-scheme: dark)">
  <meta name="color-scheme" content="light dark">
  <link rel="canonical" href="{url}">
  <link rel="icon" href="../assets/icon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="../assets/apple-touch-icon.png">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{esc(doc["og_title"])}">
  <meta property="og:description" content="{esc(doc["og_description"])}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="https://evieluvsrainbows.github.io/perch/assets/og.png">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="stylesheet" href="../assets/style.css">
  <script src="../assets/site.js" defer onerror="document.documentElement.classList.remove('js')"></script>
</head>
<body class="doc-page">
  <!-- Generated from Perch's {doc["src"]} by perch/_tools/build_docs.py. Edit the text there and rebuild, rather than editing this file. -->
  <a class="skip-link" href="#policy">{esc(doc["skip"])}</a>
  <div class="read-progress" aria-hidden="true"><span></span></div>
  <div class="sky" aria-hidden="true"><span></span><span></span><span></span></div>

  <header class="site-header">
    <div class="container">
      <nav class="nav" aria-label="Main">
        <a class="brand" href="../"><img src="../assets/icon.svg" alt="" width="30" height="30">Perch</a>
        <ul class="nav-links">
          <li class="hide-sm"><a href="../features/">Features</a></li>
          <li class="hide-md"><a href="../whats-new/">What&rsquo;s new</a></li>
{nav_items(name, 10, header=True)}
        </ul>
      </nav>
    </div>
  </header>

  <main id="main">
    <header class="container doc-hero">
      <div class="doc-icon"><img src="../assets/icon.svg" alt="" width="64" height="64"></div>
      <h1>{inline(title)}</h1>
      <ul class="doc-meta">
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>{eff_html}</li>
        <li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>{minutes} min read</li>
        <li class="print-only-hide"><button class="link-btn" type="button" data-print><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9V3h12v6M6 18H4a1 1 0 0 1-1-1v-6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v6a1 1 0 0 1-1 1h-2"/><rect x="6" y="14" width="12" height="7" rx="1"/></svg>Print or save as PDF</button></li>
      </ul>
    </header>

    <div class="container doc-layout">
      <nav class="card toc" aria-label="On this page">
        <details open>
          <summary><h2>On this page</h2><svg viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg></summary>
          <ol>
{toc_html}
          </ol>
        </details>
      </nav>

      <article id="policy" class="card prose" tabindex="-1">
        {article}

        <a class="back-to-top" href="#main"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 19V5M6 11l6-6 6 6"/></svg>Back to top</a>
      </article>
    </div>
  </main>

  <footer class="site-footer">
    <div class="container">
      <div class="footer-inner">
        <div>
          <span>&copy; 2026 Evelyn Rose. Made with care for the open social web.</span>
          <p class="disclaimer">Perch is an independent app and isn&rsquo;t affiliated with or endorsed by Bluesky.</p>
        </div>
        <nav aria-label="Footer">
          <ul>
            <li><a href="../">Home</a></li>
            <li><a href="../features/">Features</a></li>
            <li><a href="../whats-new/">What&rsquo;s new</a></li>
{nav_items(name, 12)}
          </ul>
        </nav>
      </div>
    </div>
  </footer>
</body>
</html>
"""
    return page, article, words, minutes


def plain(text):
    return " ".join(text.split())


def check(md, src_name, title, effective, article):
    """Stop unless the page says exactly what the Markdown says."""
    expected = re.sub(r"<!--.*?-->", "", md, flags=re.S)
    expected = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", expected)
    expected = re.sub(r"[*`#]|^- ", "", expected, flags=re.M)
    body = re.sub(r'<a class="anchor".*?</a>', "", article)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    actual = html.unescape(re.sub(r"<[^>]+>", "", f"{inline(title)} {effective} {body}"))
    a, b = plain(expected), plain(actual)
    if a != b:
        at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        sys.exit(
            f"Page text doesn't match {src_name}, so nothing was written. First difference:\n"
            f"  {src_name}: ...{a[max(0, at - 60):at + 60]}...\n"
            f"  page:       ...{b[max(0, at - 60):at + 60]}..."
        )


def build(name):
    doc = DOCS[name]
    src = os.path.join(SRC_DIR, doc["src"])
    out = os.path.join(SITE, name, "index.html")
    md = open(src, encoding="utf-8").read()
    title, effective, blocks, toc = parse(md, doc["src"])
    page, article, words, minutes = render(name, doc, title, effective, blocks, toc)
    check(md, doc["src"], title, effective, article)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8").write(page)
    print(f"Wrote {out}: {len(toc)} sections, {words} words, ~{minutes} min read")


names = sys.argv[1:] or list(DOCS)
unknown = [n for n in names if n not in DOCS]
if unknown:
    sys.exit(f"Unknown page: {', '.join(unknown)}. Choose from: {', '.join(DOCS)}")
for n in names:
    build(n)
