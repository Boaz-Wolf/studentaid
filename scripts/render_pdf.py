#!/usr/bin/env python3
"""Render a summary HTML file to an A4 PDF with headless Google Chrome.

Usage:
    python3 scripts/render_pdf.py <summary.html> [<out.pdf>]

The HTML may reference the template assets by bare name ("summary.css", "watercolor.js").
A <base> tag pointing at the style's template folder is injected into a temporary copy, so the
summary can live anywhere (e.g. data/work/<course>/<lecture>/). The style comes from
<meta name="studentaid-style" content="tech|code"> (none = the notebook style, templates/summary/).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = {"notebook": ROOT / "templates" / "summary",
             "tech": ROOT / "templates" / "summary-tech",
             "code": ROOT / "templates" / "summary-code"}
def _win(*parts):
    return [str(Path(os.environ[v]) / p) for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")
            if v in os.environ for p in parts]


CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    *_win("Google/Chrome/Application/chrome.exe"),
    shutil.which("google-chrome") or "",
    shutil.which("chromium") or "",
    # fallbacks: Chromium-based Edge (always on Windows) and Brave render the same PDF
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    *_win("Microsoft/Edge/Application/msedge.exe"),
]


def find_chrome() -> str:
    for c in CHROME_CANDIDATES:
        if c and Path(c).exists():
            return c
    sys.exit("Google Chrome not found (Microsoft Edge also works). Run: python -m studio.doctor")


def main() -> None:
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    src = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]).resolve() if len(sys.argv) == 3 else src.with_suffix(".pdf")
    html = src.read_text(encoding="utf-8")
    inject = "<script>window.WC_RASTER = true;</script>"  # flatten watercolor figures (see watercolor.js)
    m = re.search(r'<meta\s+name="studentaid-style"\s+content="([\w-]+)"', html)
    template = TEMPLATES.get(m.group(1) if m else "notebook", TEMPLATES["notebook"])
    if "<base " not in html:
        inject = f'<base href="{template.as_uri()}/">\n' + inject
    html, n = re.subn(r"<head>", "<head>\n" + inject, html, count=1, flags=re.I)
    if not n:
        sys.exit("no <head> in HTML")

    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(html, encoding="utf-8")
        cmd = [
            find_chrome(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
            "--allow-file-access-from-files", "--virtual-time-budget=15000",
            "--enable-logging=stderr", "--v=0",
            f"--user-data-dir={tmp}/profile",
            f"--print-to-pdf={out}", page.as_uri(),
        ]
        started = time.time()
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        # Chrome sometimes crashes on shutdown ("Teardown watchdog expired") after the PDF is complete:
        # a fresh file it reported writing is a success
        written = out.exists() and out.stat().st_mtime >= started - 1 and "bytes written to file" in r.stderr
        if not written and (r.returncode != 0 or not out.exists()):
            sys.exit(f"chrome failed ({r.returncode}):\n{r.stderr[-2000:]}")
        # figure problems the page logged to its console (unknown figure, bad shape/label...): surface them
        for m in re.finditer(r'CONSOLE[^\n]*?"((?:watercolor|figure|math):[^\n]*?)", source', r.stderr):
            print("WARN " + m.group(1), file=sys.stderr)
    print(out)


if __name__ == "__main__":
    main()
