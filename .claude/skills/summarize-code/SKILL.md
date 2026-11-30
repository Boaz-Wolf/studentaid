---
name: summarize-code
description: Turn a lecture transcript into a finished, designed summary PDF in the studentaid code style (dark editor page, IBM Plex Sans Hebrew + JetBrains Mono, markdown-like headings, key–value blocks, LaTeX formulas), written as Hebrew study material. Input is a transcript file ([MM:SS] lines); output is an A4 PDF next to it. Use when the user asks for a code-style summary ("סיכום קידוד", "/summarize-code").
argument-hint: "<transcript.txt> [<slides.pdf>]"
---

# /summarize-code — תמליל → סיכום בסגנון קידוד

The **code** style (סגנון קידוד) of `/summarize`: the same pipeline and content rules (§1–3, §5–6 and the illustration rules of §7 are shared with the notebook skills — a rule changed there is changed here too); the voice additions in §3, the design (§4) and the figure format (§7) are this style's. Section numbers are the same, because studentaid Studio reads §2–4 and §7 from the skill that matches the summary's style and language.

**Scope:** only writing and designing the summary. Input: a local transcript file. Output: a finished PDF.
Getting the transcript (Drive, Colab) and uploading the result are **not** part of this skill.
The skill text is in English; **the summary itself is written in Hebrew**. Reply to the user in Hebrew (masculine form unless they say otherwise), short.
**Unattended runs** (studentaid Studio runs this skill with `claude -p`): nobody can answer, so never ask — decide and continue; the course name and the Python to use are given in the system prompt.

## Input / output
- `$ARGUMENTS`: path to the transcript (`[MM:SS] text` per line, as written by the Colab notebook / `scripts/transcribe.py`). Missing or not found → ask for the path.
- Optional second argument: slides PDF of the same lecture. If given, slides are the source of truth for terms. Not given → work from the transcript alone; don't go looking for slides.
- Output, in the transcript's folder: `<name> - סיכום.html` (source) and `<name> - סיכום.pdf` (the deliverable). Name = transcript file name without extension.
- Course name for the header/footer: as given in the prompt; else from the transcript's parent folder if it is a course folder; else ask.

## 1. Read
Read the whole transcript (in chunks if long). Slides given → split long decks first:
`<python> scripts/pdf_pages.py text <deck>` (`<python>` = a Python with pypdf: the one named in the prompt, else `.venv/bin/python` from `studio/setup.sh`, else `~/.venvs/studentaid/bin/python`) (find the lecture's range), then
`... split <deck> <from> <to> <out.pdf>` and Read the small PDF (≤10 pages per Read).

## 2. What goes in (accuracy)
- **Never invent.** Nothing that is not in the transcript (or the slides, if given).
- Whisper mangles foreign terms, drug and chemical names ("אדריל" = Advil, "איבו פרופן" = Ibuprofen). Use a term only when its correct form is certain from context or the slides. A passage that can't be deciphered is **left out** — never shown with a question mark.
- With slides: terms, spellings, formulas and numbers come from the slides; the transcript supplies explanations, examples and emphasis.
- Drop small talk, logistics, jokes, student questions. Keep the good examples and analogies — they are the value of the recording.
- Organize by topic (slide order when slides are given), not by time.

## 3. How it reads — a finished study text, no author's traces
**This style's voice — קידוד ("lives in night mode and talks in code": mono, dark, shortcuts).**
The rules below hold; where they differ from these lines, these lines win:
- Dense, cheat-sheet reading: short paragraphs (2–4 sentences) that still say *why*, then the facts in compact form.
- Constants, parameters, typical values and rules of thumb go in `.kv` blocks (`key = value` with a short `#` comment
  in Hebrew); definitions in `ol.terms`; parallel facts may be bullets more often than in the notebook style (never a
  dump of the slide's bullets).
- Names of parameters, variables, abbreviations and units as the field writes them (`<code>Ks</code>` in prose when
  it is a name, LaTeX when it is math).
- Structure inside a section: 1–2 short paragraphs → `.kv` / `ol.terms` → formula → `חשוב לזכור` box with the
  shortcuts to remember.

The PDF must read like a polished summary written by a strong student, not like notes about a lecture.
- **No meta-commentary at all:** no "המרצה אמר/הדגיש/הסביר", "לפי המרצה", "בהרצאה", "בשקף N מוצג", "החלק הזה לא במצגת", no notes about what was generalized, unclear or left out, no timestamps, no slide numbers, no "(?)". State the material directly ("פטנט על תרופה תקף ל-17 שנה", not "לפי המרצה, פטנט…").
- **Flowing prose is the spine** of every section. Each paragraph explains *why*, not just *what*: what problem the concept solves, what the curve shows, what changes when something changes. Join ideas with logical connectives (לכן, מכאן ש, אבל, כלומר, לעומת זאת, בפועל). Vary sentence length.
- Impersonal voice ("נגדיר", "רואים ש"); no "אתה", no "בואו נ…".
- Lists only for genuinely parallel items (a list of factors, advantages/disadvantages). A bulleted slide becomes prose.
- Hebrew first; an English term once in parentheses on first use, then Hebrew or the symbol.
- Numbers with units.
- Avoid the "generated" tells: "חשוב לציין ש", "ראוי לציין", "כפי שניתן לראות", "באופן כללי", "לסיכום," closing every section, inflated adjectives, rhetorical-question headings, bolding half a paragraph (bold a term at its definition only), emoji, "מעניין לציין ש", exclamation marks, arrow chains instead of sentences, every section shaped the same.
- Structure inside a section: prose → figure where it helps → formula/table if worth having on a formula sheet → a short `חשוב לזכור` box with the 2–4 points to remember, phrased shorter and differently from the prose (not in every section — only where it earns its place).
- `יופיע במבחן` box only when the lecture explicitly said the point is for the exam. "Not for the exam" statements (e.g. "no need to memorize chemical names") go in a `חשוב לזכור` box as plain fact.
- Examples and stories from the lecture → `דוגמה` box, told as an example, not as "the lecturer told".
- No nested quotation marks inside Hebrew sentences (one level only; rephrase instead) — they break the right-to-left rendering of the line.
- Typical length 2–4 A4 pages (denser than the notebook style).

## 4. Design — build the HTML from the template
- `templates/summary-code/skeleton.html` is the component catalog. Copy its `<head>` exactly (its `studentaid-style` meta, the KaTeX links, `summary.css`, `math.js` and `linefig.js`; `render_pdf.py` resolves the paths), set the footer `@page { @bottom-right { content: "<קורס> · <שם>"; } }`, `doc-meta` (course · lecture | date if known), `doc-title` (the lecture's main topic).
- Use only catalog components: `h2.sec` / `h3.sub` (the stylesheet adds the `##` marks: write only the text), paragraphs, `.kv` (one `<div>` per `key = value` line, optional `<i>` comment), `ol.terms` (bold term + `<span class="en">English</span>` + definition), `code` for names in prose, `ul.pts` / `.plus` / `.minus`, callouts (`חשוב לזכור`, `exam` = יופיע במבחן, `example` = דוגמה), `.formula` (display LaTeX + optional `.where`), `table.nb`, `.cols2`, figures.
- English inside Hebrew → `<span class="en">`; number/arrow sequences → `<span class="ltr">`.
- **Math is LaTeX** (KaTeX typesets it when the PDF is rendered): every formula, every symbol with a sub- or superscript
  and every equation. Inline in prose: `\( K_s \)`; on its own line: `<div class="formula">\[ ... \]</div>`. Number an
  equation the text refers back to with `\tag{1}` and refer to it as (1). Inside math write `<` `>` `&` as `\lt` `\gt` `\&`;
  units upright (`\mathrm{g/L}`); several lines with `\begin{aligned} ... \end{aligned}`. Never HTML `<sub>`/`<sup>` or
  Unicode look-alikes for math. Standard LaTeX only (no custom macros): a formula KaTeX cannot parse shows red in the PDF
  and is reported to the quality check.
- **Illustrations** (`templates/shared/linefig.js`, clean line drawings in the style's colours): 0–3 per summary, only where a drawing or a plot carries what text and `.kv` cannot. Every figure
  is defined inline (format in §7); there are no built-in figures in this style. Labels are always real text. A figure must
  be correct — if unsure, leave it out. Each figure is referred to in the prose. **Follow §7 for every figure.**
- **Figure placement (decide while writing):** a `side` figure goes right after a heading or the first sentence of the
  paragraph it illustrates, and that paragraph must be long enough (≥ 450 characters, ≈ 6 lines) to wrap beside it; boxes,
  tables, formulas and headings always start below a figure (the stylesheet clears them). If the paragraph is short, use
  `wide` or no figure.
- `figure.fig.side` floats beside text (left on an RTL page) → follow the related text with `<div class="clear"></div>`;
  `figure.fig.wide` spans the page; add `narrow` (72% width) for tall wide figures.

## 5. Render and check
```bash
python3 scripts/render_pdf.py "<dir>/<name> - סיכום.html" "<dir>/<name> - סיכום.pdf"
```
Read the PDF and check every page: Hebrew/English direction, nothing cut or overlapping, figures drawn, every formula typeset (no red KaTeX errors), every formula typeset (no red KaTeX errors), callout tabs readable, no heading stranded at a page bottom, no nearly empty last page (tighten or move a table if so). Re-read the text once for meta-commentary and the "generated" tells; rewrite those sentences. Fix and re-render until clean.

## 6. Report
2–4 lines in Hebrew to the user (in chat, never in the PDF): PDF path, page count, topics covered, and what was left out because the transcript was unclear.

## 7. Illustration rules (figures)
A figure is there to make something understood that prose cannot carry as well. A wrong, vague or decorative figure is worse than none. The figure pass of the quality control rejects figures that break these rules, so get them right at the first draft.

**Before drawing, answer in one sentence: what will the reader understand from this figure that the text does not already give them?** If there is no clear answer, no figure. Typical good answers: the order and direction of a process, the structure of a molecule/cell/device and which part is which, a curve and what its axes and points mean, a comparison of two states.

**Source and domain accuracy**
- Every `<figure>` carries `data-slides="12,13"`: the numbers of the slide pages (1-based PDF pages) the drawing is based on, or `data-slides="none"` when it comes from the transcript alone. The figure review uses this to look at exactly those slides.
- The slides are the source of truth. When a slide contains the diagram, rebuild that diagram (same parts, same order, same terms) instead of inventing one. Without a slide, draw only what the transcript states explicitly.
- Draw it the way the field draws it: conventional symbols, axes with names and units, structures in the right proportion and relationship (e.g. a mechanism in the order the steps happen, anatomy in correct relative position, a graph with the correct shape of curve). Never encode data with sizes or shapes that have no numbers behind them, and no abstract geometry (triangles, blobs) standing for a concept without an explicit label of what it is.
- If you are not sure about a detail, leave the detail out; if the figure cannot be made correct, leave the figure out.

**When NOT to draw (decide this first)**
- The figure would only restate a sentence or numbers already in the text (two circles for "carcinoma vs sarcoma", a bar for "99.9%", icons next to a list). A comparison figure is allowed only if the proportions are drawn to scale from the numbers in the source.
- It is a loose metaphor or decoration, or its meaning needs the text to be understood.
- The slides have no diagram for it and the transcript only describes it in words you cannot place correctly (unclear → leave it out).
- Good figures, for contrast: a process in its real order with arrows, a labelled structure (anatomy, molecule, device), a curve with named axes and marked points, a timeline whose events and durations come from the source.

**Meaning and readability**
- Every element is identifiable: each part of the drawing has a label, or is explained by an arrow-and-label pair. Nothing in the figure is unexplained.
- Prefer **arrows with labels** (`lines: [{ x1, y1, x2, y2, arrow: true }]` plus a `labels` entry next to the arrow) to show: which label belongs to which part, the direction of a process, cause → effect. A process of several steps gets numbered steps joined by arrows. State the direction once and keep it.
- Labels are short (1–3 words), real text, never overlapping each other or a shape, and large enough to read at print size (side figure: viewBox width ≤ 240; labels ≥ 10 units). English terms get `cls: "en"`.
- No empty areas: every part of the viewBox is used. The figure's proportions are what you intend (check `vb`).
- The caption states the take-away, not just the name ("בזמן מסוים נוצר שבט-משנה", not "איור של גידול"). The prose refers to the figure at the point where it helps.

**Size follows purpose, not a fixed limit**
- `side` (≈64 mm): one object, one curve, up to ~6 labels.
- `wide`: a multi-step process, a structure with many parts, a spatial/temporal relationship — large is fine when every part is labelled and the text relies on it. Add `narrow` to a tall wide figure. A big figure that explains little is the failure; a big figure that carries a process is intended.

**Figure data format** (`linefig.js`; anything else is logged as an error and the figure may come out empty)
- Define every figure inline (this style has no built-in figures):
  `<script>Watercolor.FIGS.myfig = { vb: "0 0 230 170", groups: [ { ... } ] };</script>` after the `linefig.js` script.
- `shapes`: `{ d: "<svg path>", c: "<colour>", dash? }` (outlined, lightly tinted); `strokes`: `{ d, c, w? }`
- `lines`: a path string, or `{ x1, y1, x2, y2, arrow?, dash? }`
- `dots`: `[x, y]` or `{ x, y, r?, c? }`
- `labels`: `{ x, y, s, cls? }`; `cls`: `"en"` for Latin text and symbols, `"big"` for a title, `"start"`/`"end"` to anchor
  the text at x instead of centring it.
- `plot`: a graph drawn from **data coordinates** (the renderer scales them, so the curve is exact):
  `plot: { box: [x, y, w, h], x: [min, max], y: [min, max], xl: "S (g/L)", yl: "μ (1/h)", xticks: [0, 5, 10],
  yticks: [0, 0.5, 1], grid: true, curves: [{ pts: [[x, y], ...], c: "blue", label?, at?, dash? }],
  hlines: [{ v, s?, dash? }], vlines: [{ v, s?, dash? }], marks: [{ x, y, s? }] }`.
  Leave ~34 units left of the box for the y ticks and ~26 below it for the x ticks and title. Take the curve's points from
  the slides' numbers or compute them from the lecture's formula (enough points for a smooth shape, 8–20); never sketch a
  curve whose shape the sources do not give. The x axis runs left to right also on a Hebrew page.
- Colours: `blue` (main), `mint green yellow peach pink lav glass`; each style maps them to its own palette.
- Check before finishing: list every element of the figure and what it stands for; if one has no label or explanation,
  add it or remove the element.
