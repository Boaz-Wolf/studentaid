"""Summary styles. Each style is its own skill (a Hebrew and an English one) plus a template folder:
a new style = a new skill pair + templates/summary-<id>/ + an entry here (and a UI skin in static/style.css).

The skill is the source of the writing and design rules (studio/summarize.py reads §2–4 and §7 from it);
the template folder holds summary.css and the component catalogs (skeleton.html / skeleton-en.html)."""
from pathlib import Path

from . import settings

SKILLS = settings.REPO / ".claude" / "skills"
TEMPLATES = settings.REPO / "templates"

STYLES = ("notebook", "tech", "code")
DEFAULT = "notebook"

# folder names: the notebook style predates styles and keeps its original paths
SKILL_NAME = {"notebook": "summarize", "tech": "summarize-tech", "code": "summarize-code"}
TEMPLATE_DIR = {"notebook": "summary", "tech": "summary-tech", "code": "summary-code"}

# how the prompts name the style (the model's view; the Studio shows its own labels)
DESCRIPTION = {
    "notebook": "studentaid notebook style (grid paper, watercolor illustrations)",
    "tech": "studentaid technical blueprint style (dark drafting-blue sheet, line drawings and plots, LaTeX formulas)",
    "code": "studentaid code style (dark editor page, monospace structure, key-value blocks, LaTeX formulas)",
}
LABEL = {"notebook": "מילולי", "tech": "טכני", "code": "קידוד"}   # Studio activity text (Hebrew)


def valid(style: str | None) -> str:
    return style if style in STYLES else DEFAULT


def skill(style: str, lang: str) -> Path:
    name = SKILL_NAME[valid(style)] + ("-en" if lang == "en" else "")
    return SKILLS / name / "SKILL.md"


def skeleton(style: str, lang: str) -> Path:
    return template_dir(style) / ("skeleton-en.html" if lang == "en" else "skeleton.html")


def template_dir(style: str) -> Path:
    return TEMPLATES / TEMPLATE_DIR[valid(style)]


def head_links(style: str) -> str:
    """The <head> asset links of a style's catalog (everything after <title> up to the footer <style>),
    reused by generated pages such as the glossary."""
    text = skeleton(style, "he").read_text(encoding="utf-8")
    start = text.index("</title>") + len("</title>")
    end = text.index("<!-- course + lecture", start)
    links = [l for l in text[start:end].splitlines() if l.strip().startswith(("<link", "<script"))]
    meta = f'<meta name="studentaid-style" content="{valid(style)}">'
    return "\n".join([meta, *links])
