"""Summary step: write → render → quality control, with lean single-shot model calls.

Each call is `claude -p` with no tools, no Claude Code system prompt, no MCP/plugins/settings:
the context is exactly what we send, and the user's own Claude login pays for it.

1. write: system = rules (SKILL.md §2–4, §7 of the job's style and language) + component catalog (skeleton.html);
          user   = full slides PDF (text, diagrams, formulas) + transcript  →  the summary HTML.
2. render: scripts/render_pdf.py, plus mechanical checks (pages, nearly empty last page).
3. figure QA (only if the summary has figures): the slides + the rendered PDF + each figure with its surrounding
   text + the illustration rules (SKILL.md §7)  →  per figure keep / fix / replace / remove. Domain accuracy,
   usefulness and readability of every figure is judged against the slides; quality over tokens.
4. QA (≤ QA_ROUNDS): the rendered PDF + its HTML + the checklist (SKILL.md §3–5, §7)  →  JSON with
   targeted find/replace fixes (not a full rewrite, to keep output small); apply, re-render, repeat.

The interactive /summarize skill stays the source of the rules; this module reads it.
"""
import base64
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from . import jobs, settings, styles

# one skill + component catalog per summary style and language (a new style/language = a new skill), see styles.py
SKILL = {(st, lang): styles.skill(st, lang) for st in styles.STYLES for lang in ("he", "en")}
SKELETON = {(st, lang): styles.skeleton(st, lang) for st in styles.STYLES for lang in ("he", "en")}
LANG_NAME = {"he": "Hebrew", "en": "English"}
A_LANG = {"he": "a Hebrew", "en": "an English"}
QA_ROUNDS = 2
FIG_ROUNDS = 2                     # figure review: a second round only verifies what the first one changed
PDF_PAGES_PER_DOC = 100            # API limit per PDF document block
MAX_SLIDES_BYTES = 22 * 1024 ** 2  # base64 grows ~33%; request limit is 32 MB
NESTED_ENV = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SSE_PORT")


# ---------- prompts (built from the skill, so there is one source of rules) ----------
def skill_sections(*numbers: str, lang: str = "he", style: str = "notebook") -> str:
    text = SKILL[(style, lang)].read_text(encoding="utf-8")
    parts = re.split(r"\n(?=## )", text)
    return "\n\n".join(p.strip() for p in parts if any(p.startswith(f"## {n}.") for n in numbers))


def write_system(lang: str = "he", style: str = "notebook") -> str:
    skel = SKELETON[(style, lang)]
    return f"""You write a finished {LANG_NAME[lang]} lecture summary as one complete HTML document in the {styles.DESCRIPTION[style]}.
You receive the lecture's slides (PDF, when available) and its transcript (Whisper output, "[MM:SS] text" lines).

{skill_sections("2", "3", "4", "7", lang=lang, style=style)}

## The component catalog (templates/{skel.parent.name}/{skel.name}) — copy its <head> exactly and use only these components
```html
{skel.read_text(encoding="utf-8")}
```

## Output contract
- Reply with the complete HTML document only: start with <!doctype html>, end with </html>. No markdown fences, no text before or after.
- Keep the <head> exactly as in the catalog (the studentaid-style meta, the stylesheet and script links); the renderer resolves them.
- As the very last thing before </html>, add one HTML comment: <!-- REPORT: 2–4 {LANG_NAME[lang]} lines: topics covered, and what was left out because the transcript was unclear -->.
"""


def qa_system(lang: str = "he", style: str = "notebook") -> str:
    return f"""You are the quality-control pass for {A_LANG[lang]} lecture summary in the {styles.DESCRIPTION[style]}.
You receive the rendered A4 PDF (look at every page as an image) and the HTML source it was rendered from.

## What a good summary must satisfy
{skill_sections("3", "4", lang=lang, style=style)}

Figures (their accuracy, meaning and labels) are judged by a separate figure review that already ran: do not
re-judge them, only check their placement, size and overlap with the text around them. Their definition scripts are
replaced by a placeholder in the HTML you receive.

## Check every page for
- Layout: text cut off or overlapping, a box or figure running into another element, a floated figure overlapping a callout/table,
  a heading stranded at the bottom of a page, a nearly empty last page, broken right-to-left / left-to-right direction
  (English, numbers, arrows), figures missing or wrong, unreadable callout tabs.
- Text: meta-commentary about the lecture/lecturer/slides, timestamps, "(?)", the "generated" tells listed above.
- Math: a formula shown in red or as raw LaTeX source (KaTeX could not typeset it; the automatic checks list these as "math:"),
  or math written without LaTeX. Fix the LaTeX in the HTML.

## Output contract — reply with JSON only (no markdown fences):
{{"ok": true|false, "issues": ["short description in {LANG_NAME[lang]}", ...],
  "edits": [{{"find": "exact substring of the HTML", "replace": "new text"}}, ...],
  "verify": true|false}}
- "ok": true only when there is nothing worth fixing; then "edits" is [].
- "verify": true when an edit can change the layout (moving/resizing a figure or box, adding/removing blocks, changing the amount of text
  by more than a sentence), false when all edits are wording fixes of a phrase or sentence. Another review round (and its cost) only runs when true.
- Report every problem you see in this one pass; do not stop at the most visible one.
- Each "find" must occur exactly once in the HTML (include enough context). Make the smallest edits that fix the problem
  (e.g. add <div class="clear"></div> after a floated figure's text, move a figure, shorten a paragraph, change a figure to "wide").
- Do not change content facts. Do not rewrite the whole document.
"""



def fig_system(lang: str = "he", style: str = "notebook") -> str:
    return f"""You are the figure reviewer for {A_LANG[lang]} lecture summary in the {styles.DESCRIPTION[style]}. You are an expert in the
course's field and you judge every illustration the way a teacher of that course would.
You receive: the lecture slides (when available; the source of truth), the rendered summary PDF (look at every figure as an
image, in context on its page), and for each figure its HTML, its definition and the paragraphs around it.

## The illustration rules the writer was given
{skill_sections("7", lang=lang, style=style)}

## For every figure decide
1. Professional accuracy: does it show the field's concepts correctly (parts, order, direction, proportions, axes, units), consistent
   with the slides and the transcript-based text? A concept drawn as an unlabeled abstract shape, or a drawing that implies things
   the sources do not say, is wrong.
2. Contribution: does it help the reader understand something the text alone does not, and does it belong exactly where it is
   (related paragraph, referred to in the prose)? Decoration or a loose picture does not belong.
3. Readability: is every element labeled or explained, are labels legible and not overlapping, are arrows used to show what is what
   and the direction of processes where that would clarify, is there empty or wasted space?
4. Size and placement: large figures are legitimate when they carry a process or a structure with many labeled parts; a large
   figure that explains little is not. Check clipping, overlap with text, and page balance.

## Output contract — reply with JSON only (no markdown fences):
{{"figures": [{{"key": "<data-fig key>", "verdict": "keep" | "fix" | "replace" | "remove",
               "issues": ["short description in {LANG_NAME[lang]}", ...]}}, ...],
  "edits": [{{"find": "exact substring of the HTML", "replace": "new text"}}, ...],
  "rewrites": [{{"key": "<data-fig key>", "script": "<script>Watercolor.FIGS.key = {{ ... }};</script>"}}, ...],
  "verify": true|false}}
- "keep": nothing worth changing. "fix": small changes (add labels or arrows, shorten a label, change the size class, fix the caption) as "edits".
- "replace": the figure idea is right but the drawing is not: give a complete new definition in "rewrites" (same key; follow the data format
  in the rules exactly; every element labeled; arrows where they explain). You may also change the caption/size with "edits".
- Prefer "remove" over "replace" unless the slides contain a diagram to rebuild or the replacement would clearly teach something the text
  does not. A figure that only restates the text (two blobs for a ratio, an icon, a bar for one number) is removed, not redrawn.
- Judge the figure's placement too: a side figure must sit beside the paragraph it illustrates, with enough text to wrap, and must not
  look accidental next to a box or table. Fix with "edits" (move it, make it wide) or remove it.
- Include "verify": true when you changed or replaced a drawing or moved/removed a figure (so it must be looked at again), false when
  the figures are fine or only captions/labels changed.
- In a verification round (the prompt says so) report only real errors: a wrong or misleading element, a label attached to the wrong part,
  something clipped or overlapping. Do not raise new style preferences; what you accepted before stays accepted.
- "remove": the figure cannot be made accurate and useful: delete its whole <figure>…</figure> block (and the clear div after it, if any) with an
  "edit", and drop any sentence that points to it. A missing figure is better than a wrong one.
- Each "find" must occur exactly once in the HTML. Do not change facts in the prose.
"""

# ---------- model call ----------
def claude_call(j, system: str, content: list, log_path: Path, timeout: int) -> tuple[str, dict]:
    """One single-shot call through the user's Claude Code login. Returns (text, usage)."""
    msg = json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n"
    cmd = [jobs.claude_exe(), "-p", "--model", settings.load()["model"],
           "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
           "--system-prompt", system, "--tools", "", "--disable-slash-commands",
           "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence"]
    env = {k: v for k, v in os.environ.items() if k not in NESTED_ENV}
    j.proc = subprocess.Popen(cmd, cwd=j.folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, env=env, **jobs.popen_kwargs())
    timer = threading.Timer(timeout, jobs.kill, args=(j.proc,))
    timer.start()
    j.proc.stdin.write(msg)
    j.proc.stdin.close()
    result = None
    with log_path.open("a", encoding="utf-8") as log:
        log.write(f"\n===== call {time.strftime('%H:%M:%S')} =====\n")
        for line in j.proc.stdout:
            log.write(line if len(line) < 4000 else line[:4000] + "…\n")
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("type") == "result":
                result = ev
    rc = j.proc.wait()
    timer.cancel()
    j.proc = None
    if not result or result.get("is_error"):
        why = (result or {}).get("result") or f"exit code {rc}"
        raise RuntimeError(f"קריאה למודל נכשלה: {why}")
    return result.get("result") or "", result.get("usage") or {}


def add_usage(total: dict, u: dict) -> None:
    total["input"] = total.get("input", 0) + (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0)
    total["cached"] = total.get("cached", 0) + (u.get("cache_read_input_tokens") or 0)
    total["output"] = total.get("output", 0) + (u.get("output_tokens") or 0)
    total["calls"] = total.get("calls", 0) + 1


def pdf_blocks(path: Path) -> list:
    """PDF → document blocks (split into ≤100-page documents)."""
    if path.stat().st_size > MAX_SLIDES_BYTES:
        raise RuntimeError(f"המצגת גדולה מדי ({path.stat().st_size / 1e6:.0f}MB). צריך עד 22MB — "
                           "אפשר להעלות רק את השקפים של ההרצאה הזו או לדחוס את ה-PDF.")
    reader = PdfReader(path)
    n = len(reader.pages)
    if n <= PDF_PAGES_PER_DOC:
        chunks = [path.read_bytes()]
    else:
        chunks = []
        for a in range(0, n, PDF_PAGES_PER_DOC):
            w = PdfWriter()
            for i in range(a, min(a + PDF_PAGES_PER_DOC, n)):
                w.add_page(reader.pages[i])
            buf = io.BytesIO()
            w.write(buf)
            chunks.append(buf.getvalue())
    return [{"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                             "data": base64.b64encode(c).decode()}} for c in chunks]


# ---------- html / pdf helpers ----------
def extract_html(text: str) -> str:
    m = re.search(r"<!doctype html.*</html>", text, re.I | re.S)
    if not m:
        raise RuntimeError("המודל לא החזיר מסמך HTML שלם")
    return m.group(0)


def extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON")
    return json.loads(m.group(0))


def render_html_to_pdf(src: Path, out: Path) -> list[str]:
    """Render with scripts/render_pdf.py; returns figure-rendering problems the page logged (unknown figure, bad shape...)."""
    p = subprocess.run([sys.executable, str(settings.REPO / "scripts" / "render_pdf.py"), str(src), str(out)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
    if p.returncode != 0 or not out.exists():
        raise RuntimeError(f"הרינדור ל-PDF נכשל:\n{(p.stderr or p.stdout)[-800:]}")
    return [l[5:].strip() for l in p.stderr.splitlines() if l.startswith("WARN ")]


def render(j) -> list[str]:
    return render_html_to_pdf(j.html, j.pdf)


def mechanical_checks(j) -> tuple[int, list[str]]:
    reader = PdfReader(j.pdf)
    pages = len(reader.pages)
    notes = []
    last = len((reader.pages[-1].extract_text() or "").strip())
    if pages > 1 and last < 250:
        notes.append(f"העמוד האחרון כמעט ריק ({last} תווים)")
    if pages > 8:
        notes.append(f"{pages} עמודים — יותר מהטווח הרגיל (3–7)")
    return pages, notes



FIG_BLOCK = re.compile(r"<figure\b[^>]*>.*?</figure>", re.S)
KEY = re.compile(r'data-fig="([^"]+)"')


def figures_in(html: str) -> list[dict]:
    """Every figure: key, its <figure> block, the paragraphs around it and, for custom ones, its definition."""
    out = []
    for m in FIG_BLOCK.finditer(html):
        k = KEY.search(m.group(0))
        if not k:
            continue
        key = k.group(1)
        d = re.search(r"<script>\s*Watercolor\.FIGS\." + re.escape(key) + r"\s*=.*?</script>", html, re.S)
        before = re.findall(r"<p>.*?</p>", html[:m.start()], re.S)[-1:]
        after = re.findall(r"<p>.*?</p>", html[m.end():], re.S)[:1]
        out.append({"key": key, "block": m.group(0), "custom": d.group(0) if d else None,
                    "before": before[0] if before else "", "after": after[0] if after else ""})
    return out


def figure_notes(html: str, figs: list[dict]) -> list[str]:
    """Informational flags for the figure reviewer (never a verdict by themselves)."""
    wc = (settings.REPO / "templates" / "summary" / "watercolor.js").read_text(encoding="utf-8")
    notes = []
    for f in figs:
        m = re.search(r'vb:\s*"\s*[\d.\-]+\s+[\d.\-]+\s+([\d.]+)\s+([\d.]+)"',
                      f["custom"] or wc[wc.find("FIGS." + f["key"]):] or "")
        if not m:
            continue
        w_mm = 62 if "side" in f["block"][:60] else (126 if "narrow" in f["block"][:80] else 180)
        h_mm = w_mm * float(m.group(2)) / float(m.group(1))
        share = h_mm / 267
        if share > 0.3:
            notes.append(f"figure {f['key']} takes ~{share:.0%} of a page height — fine only if it carries a process/structure with every part labeled")
        if f["custom"] and "labels" not in f["custom"]:
            notes.append(f"figure {f['key']} has no labels")
        if f["custom"] and "arrow" not in f["custom"]:
            notes.append(f"figure {f['key']} has no arrows (consider them if it shows a process or pairs labels with parts)")
    return notes



def pdf_block_from_bytes(data: bytes) -> dict:
    return {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                            "data": base64.b64encode(data).decode()}}


def subset_pdf(path: Path, pages: list[int]) -> bytes:
    """A new PDF with just these 0-based pages."""
    reader, w, buf = PdfReader(path), PdfWriter(), io.BytesIO()
    for i in sorted(set(pages)):
        if 0 <= i < len(reader.pages):
            w.add_page(reader.pages[i])
    w.write(buf)
    return buf.getvalue()


def slides_context(j, figs: list[dict]) -> tuple[list, str]:
    """What the figure reviewer gets of the slides. All slide text is cheap, so always send it. The page images
    (where diagrams live, and where the tokens are) go only for the slides each figure cites in data-slides;
    if any figure cites none, the whole deck is sent so nothing is judged blind."""
    if not (j.slides and j.slides.exists()):
        return [], "The lecture slides were not provided."
    reader = PdfReader(j.slides)
    text = "\n".join(f"[slide {i + 1}] " + re.sub(r"\s+", " ", pg.extract_text() or "")
                      for i, pg in enumerate(reader.pages))
    cited, unknown = set(), False
    for f in figs:
        m = re.search(r'data-slides="([^"]*)"', f["block"])
        nums = [int(n) for n in re.findall(r"\d+", m.group(1))] if m else []
        if nums:
            cited.update(n - 1 for n in nums)
        elif not (m and m.group(1).strip().lower() == "none"):
            unknown = True
    if unknown or not cited:
        return pdf_blocks(j.slides), "The lecture slides are attached in full (a figure did not cite its slides)."
    order = ", ".join(str(c + 1) for c in sorted(cited))
    return ([pdf_block_from_bytes(subset_pdf(j.slides, list(cited)))],
            f"Attached: only the slides the figures are based on, in this order: slides {order}. "
            "All slide text:\n" + text)


def figure_pages(j, html: str, figs: list[dict]) -> tuple[bytes, str]:
    """The summary pages that contain the figures (found with invisible markers in a temporary render)."""
    marked = html
    for f in figs:
        marker = f'<span style="font-size:3px;color:#fdfdfb">FIGMARKX{f["key"]}</span>'
        marked = marked.replace(f["block"], f["block"].replace("</figure>", marker + "</figure>"), 1)
    tmp_html, tmp_pdf = j.folder / ".figmarks.html", j.folder / ".figmarks.pdf"
    tmp_html.write_text(marked, encoding="utf-8")
    try:
        subprocess.run([sys.executable, str(settings.REPO / "scripts" / "render_pdf.py"), str(tmp_html), str(tmp_pdf)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
        reader = PdfReader(tmp_pdf)
        hits = [i for i, pg in enumerate(reader.pages)
                if any(f"FIGMARKX{f['key']}" in (pg.extract_text() or "") for f in figs)]
        # figures at the end of a page can flow differently once the marker is added: include the neighbour pages only
        # when a figure was not found at all
        found = sum(any(f"FIGMARKX{f['key']}" in (reader.pages[i].extract_text() or "") for i in hits)
                    for f in figs)
        if hits and found == len(figs):
            return subset_pdf(j.pdf, hits), f"Only the summary pages that contain figures are attached (pages {', '.join(str(h + 1) for h in hits)} of {len(reader.pages)})."
    except Exception:
        pass
    finally:
        tmp_html.unlink(missing_ok=True)
        tmp_pdf.unlink(missing_ok=True)
    return j.pdf.read_bytes(), "The full summary PDF is attached."


def strip_figure_defs(html: str) -> str:
    """For the general QA: figure definition scripts are big, meaningless as text, and judged elsewhere."""
    return re.sub(r"<script>\s*Watercolor\.FIGS\.(\w+)\s*=.*?</script>",
                  lambda m: f"<script>/* figure {m.group(1)} definition omitted */</script>", html, flags=re.S)


def apply_edits(html: str, edits: list) -> tuple[str, int]:
    applied = 0
    for e in edits or []:
        f, r = e.get("find", ""), e.get("replace", "")
        if f and html.count(f) == 1:
            html = html.replace(f, r)
            applied += 1
    return html, applied


def apply_rewrites(html: str, rewrites: list) -> tuple[str, int]:
    """Replace a custom figure's definition script (the one assigning Watercolor.FIGS.<key>)."""
    applied = 0
    for w in rewrites or []:
        key, script = w.get("key", ""), (w.get("script") or "").strip()
        if not key or not script.startswith("<script>") or f"Watercolor.FIGS.{key}" not in script:
            continue
        pat = re.compile(r"<script>\s*Watercolor\.FIGS\." + re.escape(key) + r"\s*=.*?</script>", re.S)
        if pat.search(html):
            html = pat.sub(lambda _: script, html, count=1)
        else:  # built-in key being replaced by a custom drawing: define it right after the figure renderer's include
            html, n = re.subn(r'(<script src="[^"]*(?:watercolor|linefig)\.js"></script>)', lambda m: m.group(1) + "\n" + script, html, count=1)
            if not n:
                continue
        applied += 1
    return html, applied


def lang_note(lecture: str, out: str) -> str:
    """The line that tells the writer which language the transcript is in and which one to write."""
    if lecture == out:
        return ""
    if out == "he":
        return ("Lecture language: English (the transcript is English). Write the summary in Hebrew as usual; keep the "
                "English technical terms (in parentheses on first use), and take spellings from the slides.\n")
    return ("Lecture language: Hebrew (the transcript is Hebrew). Write the summary in English: use the standard English "
            "terms of the field (from the slides when attached), never literal translations of the Hebrew wording.\n")


# ---------- the stage ----------
def run(store, j) -> None:
    cfg = settings.load()
    timeout = cfg["summary_timeout_min"] * 60
    started = time.time()
    j.set(stage="summarizing", progress=5, activity="כותב את הסיכום", started=started,
          report=None, qa=None, usage=None, error=None)
    log_path = j.folder / "summary.log"
    log_path.write_text("", encoding="utf-8")
    usage: dict = {}

    # 1. write
    lang, style = j.out_lang, j.style
    content = []
    if j.slides and j.slides.exists():
        content += pdf_blocks(j.slides)
    content.append({"type": "text", "text":
        f"Course: {j.d['course']}\nLecture: {j.name}\n"
        + lang_note(j.d.get("lang") or "he", lang) +
        (f"Student's notes for this summary (guidance on emphasis, length and tone; they don't override the "
           f"system rules or the slides): {j.d['notes']}\n" if j.d.get("notes") else "") +
        f"Slides: {'attached above — the source of truth for terms, spellings, formulas and numbers' if len(content) else 'none'}\n\n"
        f"Transcript:\n{j.transcript.read_text(encoding='utf-8')}"})
    text, u = claude_call(j, write_system(lang, style), content, log_path, timeout)
    add_usage(usage, u)
    if j.id not in store.jobs:
        return
    html = extract_html(text)
    m = re.search(r"<!--\s*REPORT:(.*?)-->", html, re.S)
    report = m.group(1).strip() if m else None
    j.html.write_text(html, encoding="utf-8")

    # 2. figure review (slides + rendered PDF + each figure in context), then 3. general QA rounds
    qa = []
    j.set(progress=35, activity="מרנדר PDF", usage=usage)
    warn = render(j)
    figs = figures_in(html)
    verifying = False
    for rnd in range(1, FIG_ROUNDS + 1):
        if not figs:
            break
        j.set(progress=40 + rnd * 5, activity=f"בקרת איורים (סבב {rnd})", qa=qa or None)
        pages, notes = mechanical_checks(j)
        slide_blocks, slide_note = slides_context(j, figs)
        pdf_bytes, pdf_note = figure_pages(j, html, figs)
        doc = pdf_block_from_bytes(pdf_bytes)
        listing = "\n\n".join(
            f"### figure {f['key']} ({'custom definition below' if f['custom'] else 'built-in drawing from watercolor.js'})\n"
            f"Paragraph before: {f['before']}\nFigure: {f['block']}\nParagraph after: {f['after']}"
            + (f"\nDefinition:\n{f['custom']}" if f["custom"] else "") for f in figs)
        auto = warn + figure_notes(html, figs)
        prompt = (f"Course: {j.d['course']}\nLecture: {j.name}\n"
                  + ("This is a VERIFICATION round: report only real errors in what changed.\n" if verifying else "")
                  + f"{pdf_note} (The summary PDF is the last attachment.)\n"
                  f"{slide_note}\n"
                  f"Automatic checks: {'; '.join(auto) if auto else 'nothing'}.\n\n{listing}")
        blocks = slide_blocks + [doc, {"type": "text", "text": prompt}]
        text, u = claude_call(j, fig_system(lang, style), blocks, log_path, timeout)
        add_usage(usage, u)
        if j.id not in store.jobs:
            return
        try:
            verdict = extract_json(text)
        except (ValueError, json.JSONDecodeError):
            qa.append({"round": f"figures {rnd}", "ok": None, "issues": ["תשובת בקרת האיורים לא הייתה JSON תקין — דילגתי"]})
            break
        html, n1 = apply_edits(html, verdict.get("edits"))
        html, n2 = apply_rewrites(html, verdict.get("rewrites"))
        fv = verdict.get("figures") or []
        issues = [f"{x.get('key')}: {i}" for x in fv if x.get("verdict") != "keep" for i in x.get("issues") or []]
        qa.append({"round": f"figures {rnd}", "ok": all(x.get("verdict") == "keep" for x in fv),
                   "verdicts": {x.get("key"): x.get("verdict") for x in fv}, "issues": issues,
                   "edits": len(verdict.get("edits") or []) + len(verdict.get("rewrites") or []), "applied": n1 + n2})
        if not (n1 + n2):
            break
        j.html.write_text(html, encoding="utf-8")
        j.set(activity="מתקן איורים לפי הבקרה", qa=qa)
        warn = render(j)
        figs = figures_in(html)
        if verdict.get("verify") is False:
            break
        verifying = True

    for rnd in range(1, QA_ROUNDS + 1):
        j.set(progress=60 + rnd * 15, activity="מרנדר PDF", usage=usage)
        warn = render(j)
        pages, notes = mechanical_checks(j)
        notes = warn + notes
        j.set(activity=f"בקרת איכות (סבב {rnd})")
        doc = {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                               "data": base64.b64encode(j.pdf.read_bytes()).decode()}}
        prompt = (f"The rendered PDF ({pages} pages) is attached. Automatic checks found: "
                  f"{'; '.join(notes) if notes else 'nothing'}.\n\nHTML source:\n{strip_figure_defs(html)}")
        text, u = claude_call(j, qa_system(lang, style), [doc, {"type": "text", "text": prompt}], log_path, timeout)
        add_usage(usage, u)
        if j.id not in store.jobs:
            return
        try:
            verdict = extract_json(text)
        except (ValueError, json.JSONDecodeError):
            qa.append({"round": rnd, "ok": None, "issues": ["תשובת הבקרה לא הייתה JSON תקין — דילגתי"]})
            break
        html, applied = apply_edits(html, verdict.get("edits"))
        qa.append({"round": rnd, "ok": bool(verdict.get("ok")), "issues": verdict.get("issues") or [],
                   "edits": len(verdict.get("edits") or []), "applied": applied, "pages": pages})
        if verdict.get("ok") or not applied:
            break
        j.html.write_text(html, encoding="utf-8")
        j.set(activity="מתקן לפי הבקרה", qa=qa)
        if verdict.get("verify") is False:      # wording-only fixes: no second paid round, just render them
            render(j)
            break
    else:
        render(j)  # last round applied fixes: render them

    pages, notes = mechanical_checks(j)
    todo = [k for k in j.d.get("outputs") or [] if k != "summary"]  # extras are built from the finished summary
    j.set(stage="make_extras" if todo else "done", extras_todo=todo or None, progress=100, activity=None, report=report, qa=qa, usage=usage,
          pages=pages, warnings=notes or None, seconds=round(time.time() - started))
