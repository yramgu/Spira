"""
# Name:        build_manual
# Purpose:     build the user manual web pages from their markdown source:
#                  ui/manual/manuel.md    -> manuel.html     (French, screenshots in img/)
#                  ui/manual/manual_en.md -> manual_en.html  (English, screenshots in img_en/)
#
# Usage (from the project folder, conda env venv-shellfish):
#     python tools/build_manual.py
#
# Edit the .md files, then run this script. Screenshots: tools/manual_screenshots.py
# The application opens the manual of its language (i18n.MANUALS).
# Each page has a table of contents pinned on the left (built from the ## and ### titles)
# that highlights the section being read.
"""

import os
import re
import sys
from string import Template

import markdown

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = os.path.join(ROOT, "ui", "manual")
sys.path.insert(0, ROOT)
import theme   # same colours as the application  # noqa: E402
import i18n    # which page the application opens for each language  # noqa: E402

# texts of the page around the manual itself, per language
PAGE_TEXTS = {
    "fr": {"title": "Manuel d'utilisation - Spira", "sub": "Manuel d'utilisation", "contents": "Sommaire"},
    "en": {"title": "User manual - Spira", "sub": "User manual", "contents": "Contents"},
}

# $name placeholders (string.Template), so CSS and JavaScript braces need no escaping
TEMPLATE = Template("""<!doctype html>
<html lang="$lang">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$title</title>
<style>
:root {
  --accent: $accent;
  --accent-dark: $accent_dark;
  --tint: $tint;
  --ink: $ink;
  --muted: $muted;
  --ground: $ground;
  --surface: $surface;
  --border: $border;
  --sidebar: 300px;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0; background: var(--ground); color: var(--ink);
  font-family: "Segoe UI", system-ui, sans-serif; font-size: 19px; line-height: 1.6;
}
.layout { display: flex; align-items: flex-start; max-width: 1320px; margin: 0 auto; }

/* ---------- pinned table of contents ---------- */
.sidebar {
  position: sticky; top: 0; flex: 0 0 var(--sidebar); height: 100vh; overflow-y: auto;
  padding: 22px 16px 28px 22px; background: var(--surface); border-right: 1px solid var(--border);
}
.brand { display: flex; align-items: center; gap: 12px; margin: 0 0 22px 6px; text-decoration: none; color: var(--ink); }
.brand .logo {
  width: 42px; height: 42px; border-radius: 11px; background: var(--accent); color: #fff; flex: 0 0 auto;
  display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: 22px;
}
.brand .name { font-weight: 700; font-size: 22px; line-height: 1.1; }
.brand .sub { color: var(--muted); font-size: 15px; }
.navtitle { font-size: 14px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); margin: 0 0 8px 12px; }
.sidebar ul { list-style: none; margin: 0; padding: 0; }
.sidebar a {
  display: block; padding: 9px 12px; border-radius: 9px; text-decoration: none;
  color: var(--ink); font-size: 17px; line-height: 1.3;
}
.sidebar a:hover { background: var(--ground); }
.sidebar li.active > a { background: var(--tint); color: var(--accent-dark); font-weight: 700; }
.sidebar ul.sub { display: none; margin: 2px 0 6px 14px; padding-left: 8px; border-left: 2px solid var(--border); }
.sidebar li.open > ul.sub { display: block; }
.sidebar ul.sub a { font-size: 15.5px; padding: 6px 10px; color: var(--muted); }
.sidebar ul.sub li.active > a { background: transparent; color: var(--accent-dark); font-weight: 700; }

/* ---------- content ---------- */
main {
  flex: 1 1 auto; min-width: 0; max-width: 980px; margin: 24px 28px 80px; padding: 32px 44px 48px;
  background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
}
h1 { font-size: 34px; line-height: 1.2; margin: 0 0 12px; }
h2 { font-size: 28px; color: var(--accent); margin: 48px 0 16px; padding-top: 8px; scroll-margin-top: 16px; }
h3 { font-size: 22px; margin: 32px 0 10px; scroll-margin-top: 16px; }
hr { border: none; border-top: 1px solid var(--border); margin: 40px 0 0; }
p { margin: 0 0 14px; }
a { color: var(--accent-dark); }
strong { font-weight: 650; }
img {
  display: block; max-width: 100%; height: auto; margin: 14px 0 22px;
  border: 1px solid var(--border); border-radius: 10px; box-shadow: 0 4px 14px rgba(18, 32, 31, 0.10);
}
code { font-family: inherit; background: var(--tint); padding: 1px 6px; border-radius: 5px; }

/* numbered steps: big round numbers */
main ol { list-style: none; counter-reset: step; padding-left: 0; margin: 0 0 18px; }
main ol > li { counter-increment: step; position: relative; padding-left: 52px; margin: 0 0 14px; min-height: 36px; }
main ol > li::before {
  content: counter(step); position: absolute; left: 0; top: 0;
  width: 36px; height: 36px; border-radius: 50%; background: var(--accent); color: #fff;
  display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: 18px;
}
main ul { padding-left: 26px; margin: 0 0 18px; }
main ul li { margin: 0 0 8px; }

/* tip and note boxes */
.admonition { border-radius: 12px; padding: 16px 22px; margin: 18px 0 24px; background: var(--tint); }
.admonition.note { background: #EAF2F8; }
.admonition-title { font-weight: 700; margin-bottom: 6px; }
.admonition.tip .admonition-title::before { content: "\\2605  "; color: var(--accent); }
.admonition.note .admonition-title::before { content: "\\2139  "; color: #3F6C88; }
.admonition p:last-child { margin-bottom: 0; }

/* questions */
dl { margin: 0; }
dt { font-weight: 700; margin-top: 22px; }
dd { margin: 6px 0 0 0; padding-left: 18px; border-left: 3px solid var(--border); }

/* back to top: only useful on small screens, where the table of contents is not pinned */
.top { display: none; }

@media (max-width: 900px) {
  .layout { display: block; }
  .sidebar { position: static; height: auto; border-right: none; border-bottom: 1px solid var(--border); }
  .sidebar ul.sub { display: none !important; }
  main { margin: 0; border-radius: 0; border: none; padding: 20px 16px 40px; }
  h1 { font-size: 28px; }
  .top {
    display: block; position: fixed; right: 16px; bottom: 16px; background: var(--accent); color: #fff;
    text-decoration: none; font-weight: 700; padding: 12px 18px; border-radius: 999px;
    box-shadow: 0 4px 14px rgba(18, 32, 31, 0.25);
  }
}
@media print {
  body { background: #fff; font-size: 12pt; }
  .sidebar, .top { display: none; }
  .layout { display: block; }
  main { border: none; margin: 0; padding: 0; max-width: none; }
  img, .admonition, li { break-inside: avoid; }
  img { box-shadow: none; max-height: 14cm; width: auto; }
  h2 { break-before: page; }
}
</style>
</head>
<body id="haut">
<div class="layout">
  <nav class="sidebar" aria-label="$contents">
    <a class="brand" href="#haut">
      <span class="logo" aria-hidden="true">S</span>
      <span><span class="name">Spira</span><br><span class="sub">$sub</span></span>
    </a>
    <p class="navtitle">$contents</p>
    $nav
  </nav>
  <main>
$body
  </main>
</div>
<a class="top" href="#haut">&uarr; $contents</a>
<script>
// Highlight, in the table of contents, the section being read
(function () {
  var links = {};
  document.querySelectorAll(".sidebar a[href^='#']").forEach(function (a) {
    links[a.getAttribute("href").slice(1)] = a;
  });
  var headings = Array.prototype.filter.call(document.querySelectorAll("main h2[id], main h3[id]"),
                                             function (h) { return links[h.id]; });
  var current = null;
  function update() {
    var found = headings.length ? headings[0] : null;
    for (var i = 0; i < headings.length; i++) {
      if (headings[i].getBoundingClientRect().top <= 140) { found = headings[i]; } else { break; }
    }
    if (window.innerHeight + window.scrollY >= document.body.scrollHeight - 4 && headings.length) {
      found = headings[headings.length - 1];        // bottom of the page: last section
    }
    if (!found || found === current) { return; }
    current = found;
    document.querySelectorAll(".sidebar li.active, .sidebar li.open").forEach(function (li) {
      li.classList.remove("active", "open");
    });
    var item = links[found.id].parentElement;
    item.classList.add("active");
    var section = item.parentElement.closest("li");      // h3: its h2 is active and open too
    (section || item).classList.add("active", "open");
    links[found.id].scrollIntoView({ block: "nearest" });
  }
  var waiting = false;
  window.addEventListener("scroll", function () {
    if (!waiting) { waiting = true; requestAnimationFrame(function () { waiting = false; update(); }); }
  });
  window.addEventListener("resize", update);
  update();
})();
</script>
</body>
</html>
""")


def nav_html(tokens):
    """
    Table of contents (## titles, with their ### titles as a sub-list) from markdown's toc_tokens
    """
    items = []
    for token in tokens:
        sub = ""
        if token.get("children"):
            sub = '<ul class="sub">' + "".join(f'<li><a href="#{child["id"]}">{child["name"]}</a></li>'
                                               for child in token["children"]) + "</ul>"
        items.append(f'<li><a href="#{token["id"]}">{token["name"]}</a>{sub}</li>')
    return "<ul>" + "".join(items) + "</ul>"


def build(lang):
    """
    Build the manual of language `lang`; returns False if an image or a link is missing
    """
    target = os.path.join(FOLDER, i18n.MANUALS[lang])
    source = os.path.splitext(target)[0] + ".md"
    with open(source, encoding="utf-8") as f:
        text = f.read()
    converter = markdown.Markdown(
        extensions=["toc", "admonition", "attr_list", "def_list", "sane_lists"],
        extension_configs={"toc": {"toc_depth": "2-3", "permalink": False}},
        output_format="html5",
    )
    body = converter.convert(text)
    page = TEMPLATE.safe_substitute(
        body=body, nav=nav_html(converter.toc_tokens), lang=lang, **PAGE_TEXTS[lang],
        accent=theme.ACCENT, accent_dark=theme.ACCENT_HOVER, tint=theme.ACCENT_TINT, ink=theme.INK,
        muted=theme.MUTED, ground=theme.GROUND, surface=theme.SURFACE, border=theme.BORDER)
    with open(target, "w", encoding="utf-8") as f:
        f.write(page)

    # every screenshot and every link of the table of contents must exist
    missing = [src for src in re.findall(r'src="([^"]+)"', page) if not os.path.isfile(os.path.join(FOLDER, src))]
    ids = set(re.findall(r'id="([^"]+)"', page))
    broken = [href for href in set(re.findall(r'href="#([^"]+)"', page)) if href not in ids]
    print(f"Manual written: {target}")
    if missing or broken:
        print("  Missing images:", ", ".join(missing) or "-")
        print("  Broken links:", ", ".join(broken) or "-")
        return False
    return True


if __name__ == "__main__":
    results = [build(lang) for lang in i18n.MANUALS]
    if not all(results):
        sys.exit(1)
