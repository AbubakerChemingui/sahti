"""Build docs/submission/Sahti_submission.pdf: every document of the course's list in one file, in the order of the list.

The course asks for "repo + PDF". The Markdown files stay the source: run this again after changing one of them.
It is printed twice: the first time to learn on which page each part and each diagram is, the second time with these numbers.
Needs pandoc, pdftotext (poppler) and Chrome or Chromium (set CHROME to its path if it is not on PATH). From the repo root:

    python scripts/build_submission_pdf.py
"""
from __future__ import annotations

import html
import re
import subprocess
import tempfile
from datetime import date
from pathlib import Path

from build_proposal_pdf import chrome

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "submission" / "Sahti_submission.pdf"
REPO = "https://github.com/AbubakerChemingui/sahti"
FONTS = (ROOT / "backend" / "web" / "fonts").as_uri()

# Title of the part, what the course calls it, and its documents. "UML" stands for one page per diagram; a document with
# "+" goes on under the one before it instead of beginning a page.
PARTS = [
    ("Project proposal", "User stories, acceptance criteria, methodology", ["docs/submission/proposal.md"]),
    ("Requirements", "Prioritised backlog, and the tests of each requirement", ["docs/backlog.md", "+docs/traceability.md"]),
    ("Design", "UML diagrams and architecture rationale", ["docs/architecture.md", "UML", "docs/diagrams/README.md"]),
    ("Code, API, tests and CI", "How to run it, every API request, deployment, code style, tests, CI",
     ["docs/setup.md", "+docs/api/README.md", "+docs/deployment.md", "+docs/developer-guide.md"]),
    ("Refactoring and optimization", "Before and after, measured", ["docs/refactor-optimization-report.md"]),
    ("User guide", "Every screen, in French and Arabic", ["docs/user-guide.md"]),
    ("AI: use, ethics, responsibility", "AI usage log, reflection, model card, licences",
     ["docs/ai-usage-log.md", "docs/ethics-ai-reflection.md", "docs/responsible-ai.md", "docs/third-party-licences.md"]),
    ("Academic honesty statement", "To sign", ["docs/submission/academic-honesty-statement.md"]),
]

CSS = f"""
@font-face {{ font-family: Plex; font-weight: 400; src: url({FONTS}/ibm-plex-sans-arabic-latin-400-normal.woff2); }}
@font-face {{ font-family: Plex; font-weight: 600; src: url({FONTS}/ibm-plex-sans-arabic-latin-600-normal.woff2); }}
@font-face {{ font-family: Plex; font-weight: 700; src: url({FONTS}/ibm-plex-sans-arabic-latin-700-normal.woff2); }}
@font-face {{ font-family: PlexAr; font-weight: 400; src: url({FONTS}/ibm-plex-sans-arabic-arabic-400-normal.woff2); }}
@font-face {{ font-family: PlexAr; font-weight: 700; src: url({FONTS}/ibm-plex-sans-arabic-arabic-700-normal.woff2); }}
@font-face {{ font-family: PlexMono; font-weight: 400; src: url({FONTS}/ibm-plex-mono-latin-400-normal.woff2); }}
@page {{ size: A4; margin: 17mm 15mm 18mm;
  @bottom-left {{ content: "Sahti · CS 488 · Abubaker Chemingui"; font: 8pt Plex, sans-serif; color: #56655F; }}
  @bottom-right {{ content: counter(page) " / " counter(pages); font: 8pt Plex, sans-serif; color: #56655F; }} }}
@page wide {{ size: A4 landscape; margin: 10mm 10mm 13mm; }} @page tall {{ margin: 10mm 10mm 13mm; }}
* {{ box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ margin: 0; font: 10pt/1.45 Plex, PlexAr, 'DejaVu Sans', 'Noto Color Emoji', sans-serif; color: #0F1F1A; }}
h1, h2, h3, h4 {{ line-height: 1.2; break-after: avoid; }}
h1 {{ font-size: 19pt; margin: 0 0 8pt; }} h2 {{ font-size: 13.5pt; margin: 16pt 0 6pt; padding-bottom: 2pt; border-bottom: 1.5px solid #007A3C; }}
h3 {{ font-size: 11.5pt; margin: 12pt 0 4pt; }} h4 {{ font-size: 10.5pt; margin: 10pt 0 3pt; }}
p, ul, ol {{ margin: 5pt 0; }} p:has(+ pre), p:has(+ .sourceCode) {{ break-after: avoid; }} li {{ margin: 2pt 0; }} a {{ color: #00632F; text-decoration: none; }}
table {{ border-collapse: collapse; width: 100%; margin: 7pt 0; font-size: 8.4pt; line-height: 1.35; }}
th, td {{ border: 1px solid #BFCAC4; padding: 3pt 5pt; vertical-align: top; text-align: left; overflow-wrap: break-word; }}
th {{ background: #EAEFEB; }} tr {{ break-inside: avoid; }} thead {{ display: table-header-group; }}
code {{ font: 8pt PlexMono, monospace; background: #F0F3F1; padding: 0 2pt; overflow-wrap: anywhere; }}
pre {{ background: #F0F3F1; padding: 6pt 9pt; white-space: pre-wrap; break-inside: avoid; line-height: 1.25; }} pre code {{ padding: 0; }}
blockquote {{ margin: 7pt 0; padding: 4pt 10pt; background: #F3F5F2; border-left: 3px solid #007A3C; }}
img {{ max-width: 100%; max-height: 120mm; }} td img {{ max-height: 92mm; display: block; margin: 0 auto; }}
.user-guide p > img {{ max-height: 80mm; display: block; margin: 5pt auto; }}
figure {{ margin: 9pt 0; break-inside: avoid; }} figcaption {{ font-weight: 600; margin-bottom: 3pt; }} figure div {{ display: flex; gap: 4mm; }}
figure img {{ width: 57mm; max-height: none; object-fit: cover; border: 1px solid #BFCAC4; }}
.new-page {{ break-before: page; }} .doc:not(.new-page) {{ margin-top: 26pt; }} .path {{ font: 8pt PlexMono, monospace; color: #56655F; margin: 0 0 10pt; break-after: avoid; }}
.part {{ background: #0B3328; color: #fff; padding: 12pt 14pt; margin: 0 0 14pt; display: grid; grid-template-columns: auto 1fr; gap: 0 14pt; align-items: center; }}
.part b {{ font-size: 30pt; line-height: 1; grid-row: 1 / 3; }} .part strong {{ font-size: 15pt; }} .part span {{ color: #CFE3D8; }}
.cover {{ height: 258mm; display: grid; grid-template-rows: auto 1fr auto; }}
.cover .cross {{ width: 46pt; height: 46pt; background: linear-gradient(#00A651,#00A651) center/100% 33% no-repeat, linear-gradient(#00A651,#00A651) center/33% 100% no-repeat; }}
.cover h1 {{ font-size: 54pt; margin: 14pt 0 0; line-height: 1; }} .cover .sub {{ font-size: 15pt; margin: 8pt 0 0; }}
.cover .who {{ font-size: 11pt; color: #56655F; margin-top: 12pt; line-height: 1.6; }} .cover td {{ padding: 5pt 6pt; }} .cover table {{ font-size: 9.5pt; }}
.uml {{ break-before: page; text-align: center; page: tall; }} .uml header {{ text-align: left; height: 13mm; }} .uml.wide {{ page: wide; }}
.uml h3 {{ margin: 0 0 2pt; font-size: 13pt; }} .uml p {{ margin: 0; font-size: 8.5pt; color: #56655F; }}
.uml img {{ max-width: 100%; max-height: 257mm; }} .uml.wide img {{ max-height: 171mm; }}
.traceability table, .third-party-licences table, .api-README table, .diagrams-README h2 ~ table {{ table-layout: fixed; }}
.traceability td code, .backlog h2 ~ h2 ~ table td code, .api-README td code {{ font-size: 7pt; background: none; padding: 0; }}
.traceability th:nth-child(1) {{ width: 15mm; }} .traceability th:nth-child(2) {{ width: 33mm; }} .traceability th:nth-child(3) {{ width: 13mm; }} .traceability th:nth-child(5) {{ width: 34mm; }}
.backlog h2 ~ h2 ~ table {{ table-layout: fixed; }} .backlog h2 ~ h2 ~ table th:nth-child(1) {{ width: 34mm; }} .backlog h2 ~ h2 ~ table th:nth-child(2) {{ width: 16mm; }} .backlog h2 ~ h2 ~ table th:nth-child(4) {{ width: 66mm; }}
.third-party-licences th:last-child {{ width: 40mm; }} .api-README th:first-child {{ width: 76mm; }} .api-README th:last-child {{ width: 18mm; }} .api-README td, .traceability td:first-child {{ hyphens: none; }}
.api-README h2:first-of-type + table td:first-child {{ width: 28mm; }} .api-README pre, .deployment pre {{ break-inside: auto; }}
.developer-guide table:nth-of-type(2) {{ table-layout: fixed; }} .developer-guide table:nth-of-type(2) th:nth-child(1) {{ width: 64mm; }} .developer-guide table:nth-of-type(2) th:nth-child(2) {{ width: 34mm; }}
.developer-guide table:nth-of-type(4) th:nth-child(1) {{ width: 66mm; }} .developer-guide table:nth-of-type(4) th:nth-child(3) {{ width: 33mm; }}
.diagrams-README h2 ~ table {{ font-size: 8pt; line-height: 1.3; }} .diagrams-README h2 ~ table th:first-child {{ width: 53mm; }} .diagrams-README h2 ~ table th:last-child {{ width: 42mm; }}
.academic-honesty-statement > p:nth-last-of-type(2) {{ margin-top: 24mm; }} .academic-honesty-statement > p:last-of-type {{ margin-top: 14mm; }}
"""

# A screenshot of a long page is cut into pieces as tall as a phone, side by side. In one piece, nobody could read it.
CUT = """addEventListener("load", () => {
  for (const table of document.querySelectorAll(".user-guide table")) {
    const pictures = [...table.querySelectorAll("td img")], ratio = (p) => p.naturalHeight / p.naturalWidth;
    if (!pictures.some((p) => ratio(p) > 4)) continue;
    const titles = [...table.querySelectorAll("th")].map((th) => th.innerHTML);
    table.replaceWith(...pictures.map((p, i) => {
      const count = Math.ceil(ratio(p) / 2.2), figure = document.createElement("figure");
      const piece = (_, k) => `<img src="${p.src}" style="aspect-ratio:${count / ratio(p)};object-position:0 ${(100 * k) / Math.max(1, count - 1)}%">`;
      figure.innerHTML = `<figcaption>${titles[i]}</figcaption><div>${Array.from({ length: count }, piece).join("")}</div>`;
      return figure;
    }));
  }
});"""


def png_size(path: Path) -> tuple[int, int]:
    head = path.read_bytes()[:24]
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def fragment(path: str, number: int, banner: str, new_page: bool) -> str:
    """One Markdown document as HTML, with links that work outside the repository."""
    source = ROOT / path

    def link(m: re.Match) -> str:
        mark, label, target = m.group(1), m.group(2), m.group(3)
        if re.match(r"(https?:|mailto:|file:|#)", target):
            return f"{mark}[{label}](<{target}>)"   # pandoc 3.1 misses a `code word` after "(https://…);" without the < >
        name, _, anchor = target.partition("#")
        full = (source.parent / name).resolve()
        if full.parent == ROOT / "docs/diagrams" and full.suffix == ".png":   # each diagram has its own page here
            return f"→ [{label}, page @@uml-{full.stem}@@](#uml-{full.stem})" if mark else f"[page&nbsp;@@uml-{full.stem}@@](#uml-{full.stem})"
        if mark:
            return f"![{label}]({full.as_uri()})"
        kind = "tree" if full.is_dir() else "blob"
        return f"[{label}](<{REPO}/{kind}/main/{full.relative_to(ROOT).as_posix()}{'#' + anchor if anchor else ''}>)"

    text = re.sub(r"\A---\n.*?\n---\n", "", source.read_text(encoding="utf-8"), flags=re.S)
    text = re.sub(r"(!?)\[([^\[\]]*(?:\[[^\]]*\][^\[\]]*)*)\]\(([^()\s]+)\)", link, text)
    page = subprocess.run(["pandoc", "-f", "gfm", "-t", "html5", "--wrap=none", f"--id-prefix=d{number}-"],
                          input=text, capture_output=True, text=True, encoding="utf-8", check=True).stdout
    page = page.replace(f'href="#d{number}-uml-', 'href="#uml-')
    name = f"doc {source.parent.name + '-' if source.stem == 'README' else ''}{source.stem}{' new-page' if new_page else ''}"
    return f'<article class="{name}">{banner}<p class="path"><a href="{REPO}/blob/main/{path}">{path}</a></p>{page}</article>'


def diagrams() -> str:
    """One page for each diagram of docs/diagrams/README.md, in its order."""
    rows = re.findall(r"^\| (.+?) \| \[(\w+\.png)\]\(\2\) \|", (ROOT / "docs/diagrams/README.md").read_text(encoding="utf-8"), flags=re.M)
    pages = ""
    for title, name in rows:
        path = ROOT / "docs/diagrams" / name
        width, height = png_size(path)
        shown, _, note = re.sub(r"\*\*(.+?)\*\*", r"\1", title).partition(". ")
        source = next((ROOT / "docs/diagrams/src").glob(path.stem + ".*")).relative_to(ROOT).as_posix()
        pages += (f'<section class="uml{" wide" if width > 1.15 * height else ""}" id="uml-{path.stem}"><header><h3>{html.escape(shown)}</h3>'
                  f'<p>Source text: <a href="{REPO}/blob/main/{source}">{source}</a>{" · " + html.escape(note) if note else ""}</p></header>'
                  f'<img src="{path.as_uri()}" alt="{html.escape(shown)}"></section>')
    return pages


def cover() -> str:
    rows = "".join(f'<tr><td>{n}</td><td><a href="#part{n}"><strong>{t}</strong></a></td><td>{what}</td><td>@@part{n}@@</td></tr>'
                   for n, (t, what, _) in enumerate(PARTS, 1))
    today = date.today()
    return f"""<section class="cover"><div><div class="cross"></div><h1>SAHTI</h1>
<p class="sub">Natural remedies first, then the right dose: a health assistant for 20 common illnesses</p>
<p class="who"><strong>Abubaker Chemingui</strong><br>CS 488 AI-First Software Engineering · MUST University<br>{today.day} {today:%B %Y}</p></div>
<div style="align-self:center"><p><strong>Repository:</strong> <a href="{REPO}">{REPO}</a> (public, with every commit and pull request)<br>
<strong>Slides:</strong> <a href="{REPO}/blob/main/docs/submission/slides.pdf">docs/submission/slides.pdf</a> ·
<strong>Where each point of the grading is:</strong> <a href="{REPO}/blob/main/docs/submission/README.md">docs/submission/README.md</a></p>
<table><thead><tr><th></th><th>In this file</th><th></th><th>Page</th></tr></thead><tbody>{rows}</tbody></table></div>
<p>The clinical data is a <strong>draft that no pharmacist has reviewed</strong>. It must not be used for real care.</p></section>"""


def pages_of(pdf: Path) -> dict:
    """The page of each part and of each diagram, found by the line that only its first page holds."""
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    found = {}
    for number, page in enumerate(text.split("\f"), 1):
        for n, (title, what, _) in enumerate(PARTS, 1):
            if number > 1 and title in page and what in page:
                found.setdefault(f"part{n}", number)
        for name in re.findall(r"Source text: docs/diagrams/src/(\w+)\.", page):
            found.setdefault(f"uml-{name}", number)
    return found


def main() -> None:
    body, number = cover(), 0
    for n, (title, what, documents) in enumerate(PARTS, 1):
        banner = f'<div class="part" id="part{n}"><b>{n}</b><strong>{title}</strong><span>{what}</span></div>'
        for path in documents:
            number += 1
            body += diagrams() if path == "UML" else fragment(path.lstrip("+"), number, banner, not path.startswith("+"))
            banner = ""
    pages: dict = {}
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "submission.html"
        for _ in range(2):
            shown = re.sub(r"@@([\w-]+)@@", lambda m, known=pages: str(known.get(m.group(1), 10)), body)
            source.write_text(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Sahti — Final submission</title>'
                              f"<style>{CSS}</style><script>{CUT}</script></head><body>{shown}</body></html>", encoding="utf-8")
            subprocess.run([chrome(), "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                            "--generate-pdf-document-outline", "--virtual-time-budget=20000", f"--print-to-pdf={OUT}", source.as_uri()],
                           check=True, capture_output=True)
            before, pages = pages, pages_of(OUT)
    wanted = set(re.findall(r"@@([\w-]+)@@", body))
    if pages != before or wanted - set(pages):
        raise SystemExit(f"the page numbers are not right: {sorted(wanted - set(pages)) or 'the pages moved'}")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
