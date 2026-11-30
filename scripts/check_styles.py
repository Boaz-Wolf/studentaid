#!/usr/bin/env python3
"""Check every summary style before a release: render each style's component catalog (Hebrew and English) with the real
renderer and fail on any problem the page reports (figure errors, LaTeX not typeset, an equation number on top of its
formula, overlapping figure labels). Then a self-test renders a deliberately broken page and confirms that every
detector still fires.

The same detectors run inside every Studio render (math.js, linefig.js, watercolor.js → render_pdf.py WARN lines →
the automatic checks the QA pass receives), so a bug found once becomes a check for every summary.

Usage:  python3 scripts/check_styles.py          (exit code 1 if anything is wrong)
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RENDER = ROOT / "scripts" / "render_pdf.py"
STYLES = {"notebook": "summary", "tech": "summary-tech", "code": "summary-code"}

BROKEN = r"""<!doctype html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="studentaid-style" content="tech">
<link rel="stylesheet" href="../shared/katex/katex.min.css">
<link rel="stylesheet" href="../shared/math.css">
<link rel="stylesheet" href="summary.css">
<script src="../shared/katex/katex.min.js"></script>
<script src="../shared/katex/auto-render.min.js"></script>
<script src="../shared/math.js"></script>
<script src="../shared/linefig.js"></script>
</head>
<body>
<p>סוגריים לא מאוזנים: \( \frac{a}{b \)</p>
<p>פקודה לא מוכרת: \( \notacommand{x} \)</p>
<div style="width: fit-content; direction: ltr">\[ \mu = \frac{\mu_{max} S}{K_s + S} \tag{1} \]</div>
<figure class="fig wide"><svg data-fig="clash"></svg></figure>
<script>Watercolor.FIGS.clash = { vb: "0 0 200 60", groups: [ { labels: [{ x: 100, y: 30, s: "תווית ארוכה" }, { x: 104, y: 31, s: "תווית אחרת" }] } ] };</script>
<svg data-fig="nosuchfigure"></svg>
</body>
</html>
"""
EXPECTED = {   # detector → a piece of its message
    "untypeset LaTeX": "math: not typeset",
    "LaTeX parse error": "math: cannot parse",
    "equation number on its formula": "overlaps its formula",
    "overlapping figure labels": "labels overlap",
    "unknown figure": "figure: unknown figure",
}


def render(html_path: Path) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        p = subprocess.run([sys.executable, str(RENDER), str(html_path), str(Path(tmp) / "out.pdf")],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
        if p.returncode != 0:
            return [f"render failed: {(p.stderr or p.stdout)[-300:]}"]
        return [l[5:].strip() for l in p.stderr.splitlines() if l.startswith("WARN ")]


def main() -> int:
    bad = 0
    for style, folder in STYLES.items():
        for name in ("skeleton.html", "skeleton-en.html"):
            warns = render(ROOT / "templates" / folder / name)
            print(f"{'FAIL' if warns else 'ok  '}  {style:9} {name}" + "".join(f"\n        {w}" for w in warns))
            bad += bool(warns)
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "broken.html"
        page.write_text(BROKEN, encoding="utf-8")
        warns = " | ".join(render(page))
    for what, needle in EXPECTED.items():
        found = needle in warns
        print(f"{'ok  ' if found else 'FAIL'}  self-test: detects {what}")
        bad += not found
    print("all clean" if not bad else f"{bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
