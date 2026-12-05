"""Genera le guide in PDF dai file Markdown: docs/Labellula-Guida.pdf (italiano) e docs/Labellula-Guide.pdf (inglese).

    python tools/guida_pdf.py

Serve la libreria `markdown` (python -m pip install markdown: solo per chi prepara i rilasci) e Google Chrome,
Chromium, Brave o Microsoft Edge, usato senza finestra per stampare in PDF. Le immagini e i link relativi
(es. ../CHANGELOG.md) diventano link a GitHub, così il PDF funziona anche fuori dal repository.
"""
from __future__ import annotations

import base64
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
DOCS = RADICE / "docs"
GITHUB = "https://github.com/dinobaldi/labellula/blob/main/"
GUIDE = [("GUIDA.md", "Labellula-Guida.pdf", "it", "Guida di Labellula"),
         ("GUIDE.md", "Labellula-Guide.pdf", "en", "Labellula guide")]
BROWSER = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
           "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
           "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
           r"C:\Program Files\Google\Chrome\Application\chrome.exe",
           r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
           "google-chrome", "chromium", "chromium-browser", "microsoft-edge"]

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font-family: "Helvetica Neue", Arial, sans-serif; font-size: 10.2pt; line-height: 1.45; color: #1f2328; }
h1 { font-size: 22pt; color: #0b7a75; margin: 0 0 4pt; }
h2 { font-size: 14pt; color: #0b7a75; border-bottom: 1px solid #cfe5e3; padding-bottom: 3pt; margin-top: 20pt;
     page-break-after: avoid; }
h3 { font-size: 11.5pt; margin-top: 14pt; page-break-after: avoid; }
code { font-family: Menlo, Consolas, monospace; font-size: 8.8pt; background: #f2f4f5; padding: 0 2pt; border-radius: 2pt; }
pre { background: #f6f8f9; border: 1px solid #e1e5e8; border-radius: 4pt; padding: 6pt 8pt; white-space: pre-wrap;
      word-break: break-word; page-break-inside: avoid; }
pre code { background: none; padding: 0; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 9pt; page-break-inside: auto; }
th, td { border: 1px solid #d8dde1; padding: 3pt 5pt; vertical-align: top; text-align: left; }
th { background: #eef6f5; }
tr { page-break-inside: avoid; }
a { color: #0b7a75; text-decoration: none; }
hr { border: none; border-top: 1px solid #d8dde1; }
.copertina { display: flex; align-items: center; gap: 14pt; margin-bottom: 10pt; }
.copertina img { width: 54pt; height: 54pt; }
.copertina .sotto { color: #5d6670; font-size: 10pt; }
"""


def trova_browser() -> str:
    for b in BROWSER:
        if Path(b).exists() or shutil.which(b):
            return shutil.which(b) or b
    raise SystemExit("Serve Google Chrome, Chromium, Brave o Edge per creare il PDF.")


def html(md_file: Path, lingua: str, titolo: str) -> str:
    import markdown
    testo = md_file.read_text(encoding="utf-8")
    testo = re.sub(r"^# .*\n", "", testo, count=1)                       # il titolo va nella copertina
    # link relativi: i .md del repository diventano link a GitHub; le ancore restano interne
    testo = re.sub(r"\]\((\.\./)?([A-Za-z0-9_./-]+\.md)(#[^)]*)?\)",
                   lambda m: f"]({GITHUB}{'' if m.group(1) else 'docs/'}{m.group(2)}{m.group(3) or ''})", testo)
    corpo = markdown.markdown(testo, extensions=["tables", "fenced_code", "toc", "sane_lists"],
                              extension_configs={"toc": {"slugify": _slug}})
    logo = DOCS / "logo" / "labellula-marchio-512.png"
    img = f'<img src="data:image/png;base64,{base64.b64encode(logo.read_bytes()).decode()}" alt="">' if logo.exists() else ""
    versione = re.search(r'__version__ = "([^"]+)"', (RADICE / "labellula" / "__init__.py").read_text()).group(1)
    sotto = {"it": f"Versione {versione} · {time.strftime('%d/%m/%Y')} · github.com/dinobaldi/labellula",
             "en": f"Version {versione} · {time.strftime('%Y-%m-%d')} · github.com/dinobaldi/labellula"}[lingua]
    return (f'<!doctype html><html lang="{lingua}"><head><meta charset="utf-8"><title>{titolo}</title>'
            f"<style>{CSS}</style></head><body><div class=\"copertina\">{img}<div><h1>{titolo}</h1>"
            f'<div class="sotto">{sotto}</div></div></div>{corpo}</body></html>')


def _slug(testo: str, sep: str) -> str:
    """Come GitHub: minuscole, spazi → trattini, senza punteggiatura (così i link dell'indice funzionano)."""
    s = re.sub(r"[^\w\- ]", "", testo.strip().lower(), flags=re.U)
    return s.replace(" ", sep)


def main() -> int:
    browser = trova_browser()
    with tempfile.TemporaryDirectory() as tmp:
        for md, pdf, lingua, titolo in GUIDE:
            pagina = Path(tmp) / f"{lingua}.html"
            pagina.write_text(html(DOCS / md, lingua, titolo), encoding="utf-8")
            dest = DOCS / pdf
            r = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                                f"--user-data-dir={Path(tmp) / 'profilo'}", f"--print-to-pdf={dest}",
                                pagina.as_uri()], capture_output=True, text=True, timeout=180)
            if r.returncode != 0 or not dest.exists():
                print(r.stderr[-1500:], file=sys.stderr)
                raise SystemExit(f"PDF non creato: {dest}")
            print(f"{dest.relative_to(RADICE)}: {dest.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
