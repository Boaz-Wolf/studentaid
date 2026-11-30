"""Extra outputs built from the finished summary: glossary (PDF), flashcards (HTML), quiz (HTML).

One small `claude -p` call per output (same lean flags as the summary calls). The model gets only the summary's text
(not the slides or the transcript, to save tokens) and returns JSON; the Studio pours that JSON into fixed templates,
so the output is short and the interactive pages always work.
"""
import base64
import html as htmlmod
import json
import random
import re
import time

from . import settings, styles
from .summarize import add_usage, claude_call, extract_json

TEMPLATES = settings.REPO / "templates" / "extras"
SHARED = settings.REPO / "templates" / "shared"
MIME = {".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf"}
KINDS = ("glossary", "flashcards", "quiz")
LABEL = {"glossary": "מילון מושגים", "flashcards": "כרטיסיות", "quiz": "מבחן"}       # Studio activity text
FILE_LABEL = {"he": LABEL, "en": {"glossary": "Glossary", "flashcards": "Flashcards", "quiz": "Quiz"}}
EXT = {"glossary": ".pdf", "flashcards": ".html", "quiz": ".html"}


def path(j, kind: str):
    return j.folder / f"{j.name} - {FILE_LABEL[j.out_lang][kind]}{EXT[kind]}"


# ---------- the summary as plain text ----------
def summary_text(html: str) -> str:
    """The summary HTML as light markdown: headings, lists, tables and prose; no figures, scripts or styling."""
    s = re.sub(r"(?is)<head>.*?</head>|<script\b.*?</script>|<style\b.*?</style>|<figure\b.*?</figure>|<!--.*?-->", "", html)
    s = re.sub(r"(?i)<h1[^>]*>", "\n# ", s)
    s = re.sub(r"(?i)<h2[^>]*>", "\n## ", s)
    s = re.sub(r"(?i)<h3[^>]*>", "\n### ", s)
    s = re.sub(r"(?i)<li[^>]*>", "\n- ", s)
    s = re.sub(r"(?i)<t[hd][^>]*>", " | ", s)
    s = re.sub(r"(?i)<(?:/p|/tr|br\s*/?|/div|/h[1-6]|/ol|/ul)>", "\n", s)
    s = re.sub(r"(?i)<span class=\"tab\"[^>]*>", "\n[", s)
    s = htmlmod.unescape(re.sub(r"<[^>]+>", "", s))
    s = re.sub(r"[ \t]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n\n", s).strip()


# ---------- prompts ----------
COMMON = """You turn a finished lecture summary into study material. The summary is your only source: do not add facts,
numbers or terms that are not in it. Write in the summary's language; keep technical terms as they appear in the summary.
Math stays LaTeX exactly as the summary writes it: inline \\( ... \\) (the page typesets it); never rewrite a formula as plain text.
Reply with JSON only (no markdown fences, no text before or after)."""

SYSTEM = {
    "glossary": COMMON + """
Build a glossary of every technical term, abbreviation, named process, law or formula symbol the summary defines or uses
in a way a student must know (usually 15–40 entries; fewer for a short summary). Skip everyday words.
{"terms": [{"term": "the term as the summary writes it (Hebrew in a Hebrew summary, English in an English one)",
            "en": "the English term or abbreviation (in an English summary: only an abbreviation, else empty)",
            "def": "one or two sentences, from the summary",
            "topic": "the summary section it belongs to (short)"}]}""",
    "flashcards": COMMON + """
Build 15–30 flashcards that cover the summary's important points in its order: definitions, mechanisms, cause and effect,
formulas and what each symbol means, numbers worth remembering, and the points the summary marks for the exam.
The front is a short question or a term; the back is a short, complete answer (one to three lines).
Words and formulas do not mix in one line: when the answer is a formula, put it alone as display math \\[ ... \\] and explain it
in a short sentence before or after it (what each symbol is, when it holds). Use inline \\( ... \\) only for a single short
symbol inside a sentence (e.g. \\( \\mu \\)); never thread a whole formula through a sentence, and keep Hebrew words out of \\text{} inside a formula.
{"cards": [{"front": "...", "back": "...", "topic": "the summary section (short)"}]}""",
    "quiz": COMMON + """
Write exactly 10 multiple-choice questions that check understanding (not trivia), spread over the whole summary, with
more weight on what it marks for the exam. Each question has 4 options, exactly one correct; wrong options are plausible
mistakes a student would make. Vary the position of the correct answer.
The right option must not be recognisable by its length or detail (models tend to make it the longest and most detailed):
- The user message gives, per question, the length rank the right option must have among the 4 options by character count
  (1 = longest, 4 = shortest). Follow it exactly: write the three wrong options first, then size the right one to its rank.
- Wrong options are as specific as the right one: same structure, real terms, numbers or reasons from the summary, just wrong.
  A wrong option may be long and detailed; the right one may be short and plain.
- Put justifications in "explain", not in the option. Do not give only the right option a "because…" or a qualifier.
"explain" says why the correct answer is right (one or two sentences, from the summary).
{"questions": [{"q": "...", "options": ["...", "...", "...", "..."], "answer": 0, "explain": "...",
                "topic": "the summary section (short)"}]}""",
}


FIX_QUIZ = COMMON + """
You get multiple-choice questions whose correct option gives itself away by its length. For each listed question you get the
current option lengths in characters, the index of the correct option, and the length rank the correct option must have
(1 = longest, 4 = shortest of the 4). Rewrite that question's options so the correct option has exactly that rank:
lengthen the wrong options with specific, plausible but wrong content from the same topic (real terms, numbers, mechanisms
from the summary), and/or tighten the correct one without losing what makes it correct. Rank 4 needs the three wrong options
clearly longer (at least 15%) than the right one; rank 3 or 2 needs it clearly between them. Keep the correct option's index
and meaning. Do not change the question text.
Reply with JSON only: {"questions": [{"i": <the question number you were given>, "options": ["...", "...", "...", "..."]}]}"""

RANK_PLAN = [1, 1, 2, 2, 2, 3, 3, 3, 4, 4]       # 10 questions: the right option is the longest in only 2 of them (chance is 2.5)


def rank_plan(n: int = 10) -> list[int]:
    plan = (RANK_PLAN * (n // len(RANK_PLAN) + 1))[:n]
    random.shuffle(plan)
    return plan


def shown_len(option: str) -> int:
    """Length as the student sees it: LaTeX markup (\\( \\), \\mathrm, braces, thin spaces) does not count."""
    return len(re.sub(r"\\[()\[\]]|\\[a-zA-Z]+|\\.|[{}]", "", option).strip())


def length_info(q: dict) -> tuple[bool, float]:
    """(is the correct option strictly the longest, its length relative to the average of the wrong ones)."""
    lens = [shown_len(o) for o in q["options"]]
    right = lens[q["answer"]]
    others = [l for k, l in enumerate(lens) if k != q["answer"]]
    return right > max(others), right / (sum(others) / len(others) or 1)


def length_bias(questions: list) -> list[int]:
    """Indexes of questions to rewrite: the correct option is clearly longer than the wrong ones (>20% over their average),
    or is the longest one beyond the 2 questions where that is left alone."""
    info = [length_info(q) for q in questions]
    bad = [n for n, (_, r) in enumerate(info) if r > 1.2]
    barely = [n for n, (top, r) in enumerate(info) if top and r <= 1.2]
    return sorted(bad + barely[2:])


def validate(kind: str, data: dict) -> list:
    s = lambda x: isinstance(x, str) and x.strip()
    if kind == "glossary":
        items = [t for t in data.get("terms") or [] if s(t.get("term")) and s(t.get("def"))]
    elif kind == "flashcards":
        items = [c for c in data.get("cards") or [] if s(c.get("front")) and s(c.get("back"))]
    else:
        items = [q for q in data.get("questions") or []
                 if s(q.get("q")) and isinstance(q.get("options"), list) and len(q["options"]) >= 2
                 and all(s(o) for o in q["options"]) and isinstance(q.get("answer"), int)
                 and 0 <= q["answer"] < len(q["options"])]
    if not items:
        raise RuntimeError("המודל לא החזיר פריטים תקינים")
    return items


# ---------- builders ----------
HEB_FINALS = str.maketrans("ךםןףץ", "כמנפצ")


def sort_key(term: str) -> str:
    """Hebrew terms first (final letters sort as their regular form), then English ones."""
    t = term.strip().translate(HEB_FINALS).lower()
    return ("0" if re.match(r"[\u0590-\u05ff]", t) else "1") + t


def build_glossary(j, terms: list) -> None:
    from .summarize import render_html_to_pdf
    esc = htmlmod.escape
    terms = sorted(terms, key=lambda t: sort_key(t["term"]))   # alphabetical, no letter headings (owner's decision)
    def item(t):
        en = f' <span class="en">({esc(t["en"])})</span>' if (t.get("en") or "").strip() and t["en"].strip() != t["term"].strip() else ""
        topic = f' <span class="gl-topic">{esc(t["topic"])}</span>' if (t.get("topic") or "").strip() else ""
        return f'  <li><b>{esc(t["term"])}</b>{en}: {esc(t["def"])}{topic}</li>'

    body = ['<ol class="terms gl">\n' + "\n".join(item(t) for t in terms) + "\n</ol>"]
    meta = f"{esc(j.d['course'])} · {esc(j.name)}"
    en = j.out_lang == "en"
    pad = "ol.terms.gl > li { padding-inline: 3mm; }" if j.style == "code" else ""
    title, count = ("Glossary", f"{len(terms)} terms") if en else ("מילון מושגים", f"{len(terms)} מונחים")
    doc = f"""<!doctype html>
<html lang="{'en' if en else 'he'}" dir="{'ltr' if en else 'rtl'}">
<head>
<meta charset="utf-8">
<title>{meta} – {title}</title>
{styles.head_links(j.style)}
<style>
@page {{ @bottom-right {{ content: "{meta} · {title}"; }} }}
ol.gl {{ list-style: none; padding: 0; counter-reset: none; }}
ol.terms.gl > li {{ padding-right: 0; padding-left: 0; margin-bottom: 1.6mm; }}
ol.terms.gl > li::before {{ content: none; }}
.gl-topic {{ font-size: 8pt; color: var(--ink-soft); white-space: nowrap; }}
.gl-topic::before {{ content: "· "; }}
{pad}
</style>
</head>
<body>
<div class="doc-meta"><span>{meta}</span><span>{count}</span></div>
<div class="doc-title"><h1>{title}</h1></div>
{chr(10).join(body)}
</body>
</html>
"""
    src = path(j, "glossary").with_suffix(".html")
    src.write_text(doc, encoding="utf-8")
    try:
        render_html_to_pdf(src, path(j, "glossary"))
    finally:
        src.unlink(missing_ok=True)


def inline_css(css_path) -> str:
    """A stylesheet with its relative url(...) files (fonts) embedded as data URIs: the page is one self-contained file."""
    def embed(m):
        f = (css_path.parent / m.group(2)).resolve()
        if not f.exists():
            return m.group(0)
        return f'url("data:{MIME.get(f.suffix, "application/octet-stream")};base64,{base64.b64encode(f.read_bytes()).decode()}")'
    return re.sub(r"""url\((["']?)(?!data:|https?:)([^"')]+)\1\)""", embed, css_path.read_text(encoding="utf-8"))


def math_block() -> str:
    """KaTeX + the shared math setup, embedded (only for pages whose items contain LaTeX)."""
    js = lambda p: "<script>" + p.read_text(encoding="utf-8").replace("</script", "<\\/script") + "</script>"
    return ("<style>" + inline_css(SHARED / "katex" / "katex.min.css") + "\n" + inline_css(SHARED / "math.css") + "</style>\n"
            "<script>window.MATH_MANUAL = true;</script>\n"     # the page typesets each card/question as it shows it
            + js(SHARED / "katex" / "katex.min.js") + "\n" + js(SHARED / "katex" / "auto-render.min.js") + "\n"
            + js(SHARED / "math.js"))


def build_page(j, kind: str, items: list) -> None:
    tpl = (TEMPLATES / f"{kind}.html").read_text(encoding="utf-8")
    data = json.dumps({"course": j.d["course"], "lecture": j.name, "lang": j.out_lang, "items": items}, ensure_ascii=False)
    data = data.replace("</", "<\\/")  # keep the JSON from closing the <script>
    has_math = bool(re.search(r"\\\(|\\\[", json.dumps(items, ensure_ascii=False)))
    en = j.out_lang == "en"
    out = (tpl.replace("__TITLE__", htmlmod.escape(f"{j.name} – {FILE_LABEL[j.out_lang][kind]}"))
              .replace("__LANG__", "en" if en else "he").replace("__DIR__", "ltr" if en else "rtl")
              .replace("__DATA__", data))
    style = "<style>\n" + inline_css(TEMPLATES / f"style-{j.style}.css") + "\n</style>"
    out = out.replace("__STYLE__", style, 1).replace("__MATH__", math_block() if has_math else "", 1)
    path(j, kind).write_text(out, encoding="utf-8")


def build(j, kind: str, items: list) -> None:
    build_glossary(j, items) if kind == "glossary" else build_page(j, kind, items)


def rebuild(j, kind: str) -> None:
    """Re-pour saved model data into the current template (no model call)."""
    build(j, kind, json.loads((j.folder / f".{kind}.json").read_text(encoding="utf-8")))


def balance_quiz(items: list, ask) -> list:
    """Up to 3 repair rounds: the questions whose right option gives itself away by length get their options rewritten to a
    given length rank. `ask(prompt)` is one model call returning the parsed JSON. A rewrite is kept only when it improves
    that question (and keeps its answer index); the question text is never touched."""
    items = [dict(q, options=list(q["options"])) for q in items]
    for _ in range(3):
        bad = length_bias(items)
        if not bad:
            break
        ranks = rank_plan(len(bad))
        ranks = [max(2, r) for r in ranks]          # a rewritten question never ends up with the longest right option
        lines = []
        for n, rk in zip(bad, ranks):
            q = items[n]
            lens = [shown_len(o) for o in q["options"]]
            lines.append({"i": n, "question": q["q"], "options": q["options"], "correct_index": q["answer"],
                          "option_lengths": lens, "correct_option_length_rank": rk})
        try:
            got = ask(json.dumps({"questions": lines}, ensure_ascii=False))
        except Exception:  # noqa: BLE001 — a failed repair keeps the quiz as it is
            break
        for r in got.get("questions") or []:
            n, opts = r.get("i"), r.get("options")
            if not (isinstance(n, int) and n in bad and isinstance(opts, list) and len(opts) == len(items[n]["options"])
                    and all(isinstance(o, str) and o.strip() for o in opts)):
                continue
            new = dict(items[n], options=opts)
            if length_info(new)[1] < length_info(items[n])[1]:
                items[n] = new
    return items


# ---------- the stage ----------
def run(store, j) -> None:
    todo = [k for k in j.d.get("extras_todo") or [] if k in KINDS]
    j.set(stage="extras", progress=0, extras_errors=None)
    log_path = j.folder / "summary.log"
    usage = dict(j.d.get("usage") or {})
    timeout = settings.load()["summary_timeout_min"] * 60
    text = summary_text(j.html.read_text(encoding="utf-8"))
    prompt = f"Course: {j.d['course']}\nLecture: {j.name}\n\nThe summary:\n{text}"
    errors = []
    for i, kind in enumerate(todo):
        j.set(progress=int(i / len(todo) * 100), activity=f"מכין {LABEL[kind]}")
        try:
            ask_text = prompt
            if kind == "quiz":
                plan = ", ".join(f"q{n}: {r}" for n, r in enumerate(rank_plan(10), 1))
                ask_text += f"\n\nLength rank of the right option per question (1 = longest of the 4 options, 4 = shortest): {plan}"
            out, u = claude_call(j, SYSTEM[kind], [{"type": "text", "text": ask_text}], log_path, timeout)
            add_usage(usage, u)
            if j.id not in store.jobs:
                return
            items = validate(kind, extract_json(out))
            if kind == "quiz":
                items = items[:10]
                if length_bias(items):  # the right option can be guessed by its length: rewrite those options (up to 3 rounds)
                    j.set(activity="מאזן את אורך התשובות במבחן")

                    def ask(text):
                        o, u = claude_call(j, FIX_QUIZ, [{"type": "text", "text": text}], log_path, timeout)
                        add_usage(usage, u)
                        return extract_json(o)
                    items = balance_quiz(items, ask)
            # keep the model's data: a template change can rebuild the output without a new call (rebuild())
            (j.folder / f".{kind}.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
            build(j, kind, items)
        except Exception as e:  # noqa: BLE001 — one failed output must not fail the others or the summary
            if j.id not in store.jobs:
                return
            errors.append(f"{LABEL[kind]}: {e}")
        j.set(usage=usage)
    j.set(stage="done", progress=100, activity=None, extras_todo=None, extras_errors=errors or None,
          updated=time.time())
