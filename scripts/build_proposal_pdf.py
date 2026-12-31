"""Build docs/submission/proposal.pdf from proposal.md, with the backlog (docs/backlog.md) as an appendix.

Needs pandoc and Chrome or Chromium (set CHROME to its path if it is not on PATH). Usage, from the repo root:

    python scripts/build_proposal_pdf.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "submission" / "proposal.md"
BACKLOG = ROOT / "docs" / "backlog.md"
OUT = ROOT / "docs" / "submission" / "proposal.pdf"
REPO = "https://github.com/AbubakerChemingui/sahti/blob/main/docs/"

# The fonts of the app, so that the PDFs look the same on every computer that builds them.
FACES = "".join(
    f"@font-face {{ font-family: {name}; font-weight: {weight}; src: url({(ROOT / 'backend/web/fonts').as_uri()}/{file}-{weight}-normal.woff2); }}\n"
    for name, file, weights in (("Plex", "ibm-plex-sans-arabic-latin", (400, 600, 700)), ("PlexAr", "ibm-plex-sans-arabic-arabic", (400, 700)),
                                ("PlexMono", "ibm-plex-mono-latin", (400,)))
    for weight in weights)
CSS = FACES + """
@page { size: A4; margin: 18mm 16mm;
  @bottom-left { content: "Sahti · Project proposal · Abubaker Chemingui"; font: 8pt Plex, sans-serif; color: #56655F; }
  @bottom-right { content: counter(page) " / " counter(pages); font: 8pt Plex, sans-serif; color: #56655F; } }
body { font-family: Plex, PlexAr, 'DejaVu Sans', 'Noto Color Emoji', sans-serif; font-size: 10.5pt; line-height: 1.45; color: #111; }
h1 { font-size: 20pt; margin: 0 0 4pt; } h2 { font-size: 13.5pt; margin-top: 16pt; border-bottom: 1.5px solid #0a7d3b;
padding-bottom: 2pt; } h1, h2, h3 { color: #0d1f17; page-break-after: avoid; }
table { border-collapse: collapse; width: 100%; table-layout: fixed; margin: 6pt 0; font-size: 9.2pt; page-break-inside: auto; }
th, td { border: 1px solid #bbb; padding: 3pt 5pt; vertical-align: top; text-align: left; } th { background: #eef5f0; }
tr { page-break-inside: avoid; } blockquote { margin: 6pt 0; padding: 4pt 10pt; background: #f4f6f5; border-left: 3px solid #0a7d3b; }
code { font-family: PlexMono, monospace; font-size: 8.4pt; background: #f1f1f1; padding: 0 2pt; overflow-wrap: anywhere; } td code { font-size: 7.6pt; } a { color: #0a5e2e; text-decoration: none; }
header#title-block-header { display: none; } .appendix { page-break-before: always; }
"""


def chrome() -> str:
    for name in (os.environ.get("CHROME"), "google-chrome", "chromium", "chromium-browser", "chrome"):
        if name and shutil.which(name):
            return shutil.which(name)
    raise SystemExit("Chrome or Chromium not found: set CHROME to its path")


def main() -> None:
    # Relative links point into the repo; in a PDF they must be absolute to work.
    text = SRC.read_text(encoding="utf-8").replace("](../", f"]({REPO}")
    backlog = BACKLOG.read_text(encoding="utf-8").replace("](reference/", f"]({REPO}reference/")
    backlog = backlog.replace("](decisions/", f"]({REPO}decisions/").replace("# Product backlog", "# Appendix — Product backlog", 1)
    with tempfile.TemporaryDirectory() as tmp:
        md = Path(tmp) / "proposal.md"
        md.write_text(text + '\n\n<div class="appendix"></div>\n\n' + backlog, encoding="utf-8")
        css = Path(tmp) / "style.css"
        css.write_text(CSS, encoding="utf-8")
        html = Path(tmp) / "proposal.html"
        subprocess.run(["pandoc", str(md), "-s", "--embed-resources", "-c", str(css), "-o", str(html),
                        "--metadata", "pagetitle=Sahti — Project proposal"], check=True)
        subprocess.run([chrome(), "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={OUT}", html.as_uri()], check=True, capture_output=True)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
