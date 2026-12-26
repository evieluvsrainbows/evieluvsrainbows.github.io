#!/usr/bin/env python3
"""Build Cirrus's What's New page and Atom feed from its GitHub releases.

Usage:
    python3 cirrus/_tools/build_whats_new.py                 # fetch from GitHub
    python3 cirrus/_tools/build_whats_new.py releases.json   # use a saved API response

Writes cirrus/whats-new/index.html and cirrus/whats-new/feed.xml, and puts the newest
version number on cirrus/index.html. Release text is kept word for word (straight
quotes become typographic ones), except for what every release repeats: the build line (shown
beside the version), the system requirements, "What's missing", "Updates and
feedback" and the notarization warning. The page covers those once.

Only the Markdown that the notes use is understood (headings, paragraphs, "-"
lists, links, bold and code). Anything else stops the build, so that nothing is
published mangled. Standard library only.

This folder's name starts with an underscore, so GitHub Pages' default (Jekyll)
build doesn't publish it.
"""
import datetime
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

REPO = "evieluvsrainbows/Cirrus"
API = f"https://api.github.com/repos/{REPO}/releases?per_page=100"
GITHUB = f"https://github.com/{REPO}"
SITE = "https://evieluvsrainbows.github.io/cirrus/"
ROOT = Path(__file__).resolve().parent.parent
HOME = ROOT / "index.html"
OUT = ROOT / "whats-new"

# Alphas, betas, release candidates and stable releases. Nightlies are left out.
TAG = re.compile(r"v(\d{4}\.\d+(?:\.\d+)*)(?:-(alpha|beta|rc)\.(\d+(?:\.\d+)*))?")
SKIP_SECTIONS = {"What's missing", "Updates and feedback"}
# A few short highlights to show above a release's notes, written by hand. Releases without any just show their notes.
# (text, name) also shows that screenshot, which has to be on the main page: its picture and description come from there.
HIGHLIGHTS = {
    "v2027.1-alpha.4": [
        ("Notifications have their own page, and the sidebar counts what’s new.", "notifications"),
        ("The menu bar can do far more with posts and profiles.", "menu"),
        "You can report posts and accounts.",
        "You can drag photos and GIFs out of Cirrus, or save them.",
    ],
    "v2027.1-alpha.3": [
        "Your saved posts have their own page in the sidebar.",
        "Posts with several pictures use much less memory.",
        "You can open a post’s links from the keyboard.",
        "GIFs can pause while you’re using another app.",
    ],
}
KINDS = {"New features": "new", "Improvements": "better", "Bug fixes": "fixed"}
FILTERS = {"all": "All", "new": "New", "better": "Improved", "fixed": "Fixed"}
ICONS = {
    "new": '<path d="M12 5v14M5 12h14"/>',
    "better": '<path d="M12 19V5M6 11l6-6 6 6"/>',
    "fixed": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "try": '<path d="M8 5.5v13l10.5-6.5z"/>',
}


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def anchor(tag):
    """v2027.1-alpha.1.2 -> 2027-1-alpha-1-2"""
    return slug(tag.removeprefix("v"))


def smart_quotes(text):
    """Straight quotes to typographic ones. Code is set aside before this runs."""
    text = re.sub(r'(^|[\s(\[])"', "\\1\u201c", text).replace('"', "\u201d")
    return re.sub(r"(^|[\s(\[])'", "\\1\u2018", text).replace("'", "\u2019")


def inline(text):
    """Escape, then apply links, code and bold."""
    held = []

    def hold(markup):
        held.append(markup)
        return f"\x00{len(held) - 1}\x00"

    def code(m):
        return hold(f"<code>{html.escape(m[1])}</code>")

    def link(m):
        href = m[2]
        # Links to another release's notes stay on this page.
        other = re.fullmatch(re.escape(GITHUB) + r"/releases/tag/(\S+)", href)
        if other and TAG.fullmatch(other[1]):
            href = "#" + anchor(other[1])
        return hold(f'<a href="{html.escape(href)}">{inline(m[1])}</a>')

    text = re.sub(r"`([^`]+)`", code, text)
    text = re.sub(r"\[([^\]]+)\]\(((?:https?://|#)[^)\s]+)\)", link, text)
    text = html.escape(smart_quotes(text), quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: held[int(m[1])], text)


def blocks(body, tag):
    """Split Markdown into ("h", level, text), ("p", text) and ("ul", [items])."""
    out, open_block = [], False
    for line in body.replace("\r", "").split("\n"):
        line = line.rstrip()
        # The notarization warning, and the command after it, end every release.
        if line.startswith("**This build is not notarized.**"):
            break
        if not line:
            open_block = False
        elif m := re.fullmatch(r"(#{2,4}) (.+)", line):
            out.append(("h", len(m[1]), m[2]))
            open_block = False
        elif line.startswith("- "):
            if not (out and out[-1][0] == "ul"):
                out.append(("ul", []))
            out[-1][1].append(line[2:])
            open_block = False
        elif re.match(r"\s|#|>|\||```|\* |\d+\. ", line):
            sys.exit(f"{tag}: unsupported Markdown: {line!r}")
        elif open_block and out[-1][0] == "p":
            out[-1] = ("p", out[-1][1] + " " + line)
        else:
            out.append(("p", line))
            open_block = True
    return out


def parse(release):
    """Sort a release's notes into a summary, groups of changes and things to try."""
    tag = release["tag_name"]
    notes = {"summary": [], "changes": [], "try": [], "build": None}
    section = None
    for block in blocks(release["body"] or "", tag):
        if block[0] == "h" and block[1] == 2:
            section = block[2]
            if section not in SKIP_SECTIONS | {"What's changed", "What to try"}:
                sys.exit(f"{tag}: unknown section {section!r}")
        elif section is None:
            text = block[1] if block[0] == "p" else ""
            if m := re.fullmatch(r"Cirrus .+ \(build (\d+)\)\.", text):
                notes["build"] = m[1]
            elif not text.startswith("You need a Mac "):
                notes["summary"].append(block)
        elif section == "What's changed":
            if block[0] == "h" and block[1] == 3:
                notes["changes"].append((block[2], []))
            elif notes["changes"]:
                notes["changes"][-1][1].append(block)
            else:
                sys.exit(f"{tag}: text before the first group of changes")
        elif section == "What to try":
            notes["try"].append(block)
    return notes


def render(items):
    """Render paragraphs and lists."""
    return "\n".join(f"<p>{inline(b[1])}</p>" if b[0] == "p"
                     else "<ul>" + "".join(f"<li>{inline(i)}</li>" for i in b[1]) + "</ul>" for b in items)


def topics(items):
    """Render a group's changes, with each heading beside what comes under it."""
    found = []
    for block in items:
        if block[0] == "h":
            found.append((f"<h4>{inline(block[2])}</h4>", []))
        else:
            if not found:
                found.append(("", []))
            found[-1][1].append(block)
    return "\n".join(f'<div class="topic">{heading}<div class="changes">\n{render(under)}\n</div></div>' for heading, under in found)


def count(items):
    return sum(len(b[1]) for b in items if b[0] == "ul")


def disclosure(title, kind, items, is_open):
    n = count(items)
    total = f'<span class="count">{n} {"item" if n == 1 else "items"}</span>' if n else ""
    return (f'<details class="group {kind}" data-kind="{kind}"{" open" if is_open else ""}>\n'
            f'<summary><svg class="kind" viewBox="0 0 24 24" aria-hidden="true">{ICONS[kind]}</svg><h3>{inline(title)}</h3> {total}</summary>\n'
            f'<div class="notes">\n{topics(items)}\n</div>\n</details>')


def screenshot(name):
    """A screenshot from the main page, so its description is written in one place."""
    found = re.search(rf'<picture>(?:(?!</picture>).)*src="assets/{name}-light\.webp".*?</picture>', HOME.read_text(encoding="utf-8"), re.S)
    if not found:
        sys.exit(f"{HOME.name}: no {name} screenshot to copy")
    return f'<div class="stage">{found[0].replace("assets/", "../assets/")}</div>'


def highlight(item):
    text, picture = (item, "") if isinstance(item, str) else (item[0], screenshot(item[1]))
    return f'<li>{picture}<p>{inline(text)}</p></li>'


def article(release, latest):
    tag, notes = release["tag_name"], parse(release)
    ident = anchor(tag)
    date = datetime.date.fromisoformat(release["published_at"][:10])
    meta = [f'<time datetime="{date}">{date:%B} {date.day}, {date.year}</time>']
    if notes["build"]:
        meta.append(f'Build {notes["build"]}')
    links = [f'<a class="button quiet small" href="{html.escape(release["html_url"])}" aria-describedby="{ident}-h">View on GitHub</a>']
    for asset in release["assets"]:
        if asset["name"].endswith(".zip"):
            size = asset["size"] / 1_000_000
            look = "button small download" if latest else "button quiet small download"
            links.insert(0, f'<a class="{look}" href="{html.escape(asset["browser_download_url"])}" aria-describedby="{ident}-h">Download ({size:.1f} MB)</a>')

    parts = [f'<article class="release{" latest" if latest else ""}" id="{ident}" aria-labelledby="{ident}-h">',
             '<header>',
             '<div>',
             f'<h2><a id="{ident}-h" href="#{ident}">{html.escape(release["name"].removeprefix("Cirrus "))}</a>'
             + (' <span class="badge">Latest</span>' if latest else "") + '</h2>',
             f'<p class="meta">{" · ".join(meta)}</p>',
             '</div>',
             f'<p class="links">{" ".join(links)}</p>',
             '</header>',
             f'<div class="summary">\n{render(notes["summary"])}\n</div>']
    if tag in HIGHLIGHTS:
        parts.append(f'<ul class="highlights" role="list" aria-label="Highlights">{"".join(map(highlight, HIGHLIGHTS[tag]))}</ul>')
    # Only the newest release starts with its new features showing, so that the older ones are quick to scan.
    # A release with a single group of changes, such as a hotfix, shows it.
    only_group = len(notes["changes"]) == 1
    groups = []
    for title, items in notes["changes"]:
        kind = KINDS.get(title) or sys.exit(f"{tag}: unknown group {title!r}")
        groups.append(disclosure(title, kind, items, only_group or (latest and kind == "new")))
    if notes["try"]:
        groups.append(disclosure("What to try", "try", notes["try"], not notes["changes"]))
    if groups:
        parts += ['<div class="groups">', *groups, '</div>']
    parts.append('</article>')
    return "\n".join(parts)


def toc_item(release):
    date = datetime.date.fromisoformat(release["published_at"][:10])
    name = html.escape(release["name"].removeprefix("Cirrus "))
    return f'<li><a href="#{anchor(release["tag_name"])}">{name} <small><time datetime="{date}">{date:%b} {date.day}</time></small></a></li>'


def home_page(releases):
    """The main page, with the newest release's version number."""
    version = html.escape(releases[0]["name"].removeprefix("Cirrus "))
    text = HOME.read_text(encoding="utf-8")
    for pattern in (r'(<p class="meta">Version )[^<·]+?( ·)', r'("softwareVersion": ")[^"]+(")'):
        text, found = re.subn(pattern, lambda m: m[1] + version + m[2], text)
        if found != 1:
            sys.exit(f"{HOME.name}: expected one version number matching {pattern!r}, found {found}")
    return text


def sky():
    """The clouds from the main page, so they are drawn in one place."""
    found = re.search(r'<div class="sky".*?</div>', HOME.read_text(encoding="utf-8"), re.S)
    return found[0] if found else sys.exit(f"{HOME.name}: no sky to copy")


def page(releases):
    toc = "\n".join(toc_item(r) for r in releases)
    body = "\n".join(article(r, i == 0) for i, r in enumerate(releases))
    filters = "\n".join(f'<label><input type="radio" name="kind" value="{k}"{" checked" if k == "all" else ""}><span>{v}</span></label>' for k, v in FILTERS.items())
    title = "What’s New in Cirrus"
    description = "Release notes for Cirrus, the native Bluesky client for Mac: what’s new, improved and fixed in every version."
    return f'''<!DOCTYPE html>
<!-- Generated by cirrus/_tools/build_whats_new.py. Edit that, not this file. -->
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{title}</title>
  <meta name="description" content="{description}">
  <meta name="color-scheme" content="light dark">
  <meta name="theme-color" content="#8fc4fb" media="(prefers-color-scheme: light)">
  <meta name="theme-color" content="#0e2a5c" media="(prefers-color-scheme: dark)">
  <link rel="canonical" href="{SITE}whats-new/">
  <link rel="alternate" type="application/atom+xml" title="Cirrus releases" href="feed.xml">
  <link rel="icon" href="../assets/favicon.png" type="image/png">
  <link rel="apple-touch-icon" href="../assets/apple-touch-icon.png">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{description}">
  <meta property="og:url" content="{SITE}whats-new/">
  <meta property="og:image" content="{SITE}assets/og.png">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="stylesheet" href="../assets/style.css">
  <link rel="stylesheet" href="../assets/whats-new.css">
  <script src="../assets/site.js" defer></script>
  <script src="../assets/whats-new.js" defer></script>
</head>
<body>
  <a class="skip" href="#main">Skip to the release notes</a>
  <header class="nav">
    <nav class="wrap" aria-label="Main">
      <a class="brand" href="../"><img src="../assets/favicon.png" alt="" width="28" height="28">Cirrus</a>
      <ul>
        <li><a href="../#features">Features</a></li>
        <li><a href="../#shortcuts">Shortcuts</a></li>
        <li><a href="../#install">Install</a></li>
        <li><a href="../#missing">What’s missing</a></li>
        <li><a href="./" aria-current="page">What’s New</a></li>
      </ul>
      <div class="nav-end">
        <a class="button small get" href="{GITHUB}/releases/latest">Download</a>
        <details class="menu">
          <summary aria-label="Menu"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h16"/><path d="M4 16h16"/></svg></summary>
          <ul>
            <li><a href="../#features">Features</a></li>
            <li><a href="../#shortcuts">Shortcuts</a></li>
            <li><a href="../#install">Install</a></li>
            <li><a href="../#missing">What’s missing</a></li>
            <li><a href="./" aria-current="page">What’s New</a></li>
          </ul>
        </details>
      </div>
    </nav>
  </header>
  {sky()}

  <div class="wrap changelog">
    <header class="intro">
      <h1>What’s New</h1>
      <p class="lede">Every Cirrus release, newest first.</p>
      <p class="meta">Cirrus needs a Mac with Apple silicon and macOS 15 or later. Builds aren’t notarized yet, so see <a href="../#install">how to install</a>, and <a href="../#missing">what’s still missing</a>. Follow along with the <a href="feed.xml">Atom feed</a>.</p>
    </header>
    <div class="rail">
      <search>
        <form class="filter" autocomplete="off">
          <label class="find">
            <span class="unseen">Search the release notes</span>
            <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6"/><path d="M15 15l5 5"/></svg>
            <input type="search" name="find" placeholder="Search changes" enterkeyhint="search" spellcheck="false">
          </label>
          <fieldset>
            <legend class="unseen">Kind of change</legend>
{filters}
          </fieldset>
        </form>
      </search>
      <nav class="versions" aria-label="Versions">
        <ul>
{toc}
        </ul>
      </nav>
    </div>
    <main id="main">
      <div class="results">
        <p role="status"></p>
        <button class="button quiet small" type="button" hidden>Show everything</button>
      </div>
{body}
    </main>
  </div>

  <footer>
    <div class="wrap">
      <p>© 2026 Evelyn Rose. Cirrus is an independent project and isn’t affiliated with Bluesky.</p>
      <p>On iPhone or iPad? <a href="/perch/">Meet Perch</a> · <a href="/">More apps</a> · <a href="{GITHUB}">Cirrus on GitHub</a></p>
    </div>
  </footer>
</body>
</html>
'''


def feed(releases):
    entries = []
    for r in releases:
        url = f'{SITE}whats-new/#{anchor(r["tag_name"])}'
        summary = render(parse(r)["summary"]).replace('href="#', f'href="{SITE}whats-new/#')
        entries.append(f'''  <entry>
    <title>{html.escape(r["name"])}</title>
    <id>{url}</id>
    <link href="{url}"/>
    <updated>{r["published_at"]}</updated>
    <content type="html">{html.escape(summary)}</content>
  </entry>''')
    updated = max(r["published_at"] for r in releases)
    return f'''<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Cirrus releases</title>
  <id>{SITE}whats-new/</id>
  <link href="{SITE}whats-new/"/>
  <link rel="self" href="{SITE}whats-new/feed.xml"/>
  <updated>{updated}</updated>
  <author><name>Evelyn Rose</name></author>
{chr(10).join(entries)}
</feed>
'''


def main():
    if len(sys.argv) > 1:
        data = json.loads(Path(sys.argv[1]).read_text())
    else:
        request = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json", "User-Agent": "release-notes-builder"})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
    releases = sorted((r for r in data if not r["draft"] and TAG.fullmatch(r["tag_name"])),
                      key=lambda r: r["published_at"], reverse=True)
    if not releases:
        sys.exit("No releases found; leaving the page as it is.")
    # Build everything before writing anything, so a failure changes nothing.
    files = {OUT / "index.html": page(releases), OUT / "feed.xml": feed(releases), HOME: home_page(releases)}
    OUT.mkdir(exist_ok=True)
    for path, text in files.items():
        path.write_text(text, encoding="utf-8")
    print(f"Wrote {len(releases)} releases to {OUT} and set the version on {HOME.name}")


if __name__ == "__main__":
    main()
