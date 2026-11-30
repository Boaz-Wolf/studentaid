---
name: summarize-code-en
description: Turn a lecture transcript (Hebrew or English) into a finished, designed English summary PDF in the studentaid code style (dark editor page, IBM Plex Sans Hebrew + JetBrains Mono, markdown-like headings, key–value blocks, LaTeX formulas), left to right. Input is a transcript file ([MM:SS] lines); output is an A4 PDF next to it. Use when the user asks for an English code-style summary ("/summarize-code-en").
argument-hint: "<transcript.txt> [<slides.pdf>]"
---

# /summarize-code-en — transcript → English summary, code style

The **code** style (סגנון קידוד) of `/summarize-en`: the same pipeline and content rules (§1–3, §5–6 and the illustration rules of §7 are shared with the notebook skills — a rule changed there is changed here too); the voice additions in §3, the design (§4) and the figure format (§7) are this style's. Section numbers are the same, because studentaid Studio reads §2–4 and §7 from the skill that matches the summary's style and language.

**Scope:** only writing and designing the summary. Input: a local transcript file. Output: a finished PDF.
**The summary is written in English**, also when the lecture and transcript are in Hebrew. Reply to the user in the
language they write in, short.
**Unattended runs** (studentaid Studio runs this with `claude -p`): nobody can answer, so never ask — decide and continue.

## Input / output
- `$ARGUMENTS`: path to the transcript (`[MM:SS] text` per line). Missing or not found → ask for the path.
- Optional second argument: slides PDF of the same lecture; if given, slides are the source of truth for terms.
- Output, in the transcript's folder: `<name> - Summary.html` (source) and `<name> - Summary.pdf` (the deliverable).
- Course name for the header/footer: as given in the prompt; else from the transcript's parent folder; else ask.

## 1. Read
Read the whole transcript (in chunks if long). Slides given → split long decks first with
`<python> scripts/pdf_pages.py text <deck>`, then `... split <deck> <from> <to> <out.pdf>` and Read the small PDF.

## 2. What goes in (accuracy)
- **Never invent.** Nothing that is not in the transcript (or the slides, if given).
- Whisper mangles foreign terms, drug and chemical names. Use a term only when its correct form is certain from context or
  the slides. A passage that can't be deciphered is **left out** — never shown with a question mark.
- A Hebrew transcript is translated, not transliterated: write the standard English term of the field (from the slides
  when given), never a literal rendering of the Hebrew phrase.
- With slides: terms, spellings, formulas and numbers come from the slides; the transcript supplies explanations, examples
  and emphasis.
- Drop small talk, logistics, jokes, student questions. Keep the good examples and analogies.
- Organize by topic (slide order when slides are given), not by time.

## 3. How it reads — a finished study text, no author's traces
**This style's voice — code ("lives in night mode and talks in code": mono, dark, shortcuts).**
The rules below hold; where they differ from these lines, these lines win:
- Dense, cheat-sheet reading: short paragraphs (2–4 sentences) that still say *why*, then the facts in compact form.
- Constants, parameters, typical values and rules of thumb go in `.kv` blocks (`key = value` with a short `#` comment);
  definitions in `ol.terms`; parallel facts may be bullets more often than in the notebook style (never a dump of the
  slide's bullets).
- Names of parameters, variables, abbreviations and units as the field writes them (`<code>Ks</code>` in prose when
  it is a name, LaTeX when it is math).
- Structure inside a section: 1–2 short paragraphs → `.kv` / `ol.terms` → formula → `Key points` box with the
  shortcuts to remember.

The PDF must read like a polished summary written by a strong student, not like notes about a lecture.
- **No meta-commentary at all:** no "the lecturer said/stressed/explained", "according to the lecturer", "in the lecture",
  "slide N shows", "this part is not in the slides", no notes about what was generalized, unclear or left out, no
  timestamps, no slide numbers, no "(?)". State the material directly ("A drug patent lasts 17 years").
- **Flowing prose is the spine** of every section. Each paragraph explains *why*, not just *what*: what problem the concept
  solves, what the curve shows, what changes when something changes. Join ideas with logical connectives (therefore, hence,
  but, that is, by contrast, in practice). Vary sentence length.
- Impersonal, textbook voice ("X is defined as", "the curve shows"); no "you", no "let's".
- Lists only for genuinely parallel items. A bulleted slide becomes prose.
- Abbreviations spelled out on first use, then the abbreviation or symbol. Numbers with units.
- Avoid the "generated" tells: "It is important to note that", "It is worth mentioning", "As we can see", "In general",
  "In summary," closing every section, "delve", "crucial", "plays a vital role", inflated adjectives, rhetorical-question
  headings, bolding half a paragraph (bold a term at its definition only), emoji, exclamation marks, arrow chains instead
  of sentences, every section shaped the same.
- Structure inside a section: prose → figure where it helps → formula/table if worth having on a formula sheet → a short
  `Key points` box with the 2–4 points to remember, phrased shorter and differently from the prose (only where it earns
  its place).
- `On the exam` box only when the lecture explicitly said the point is for the exam. "Not for the exam" statements go in a
  `Key points` box as plain fact.
- Examples and stories from the lecture → `Example` box, told as an example, not as "the lecturer told".
- Typical length 2–4 A4 pages (denser than the notebook style).

## 4. Design — build the HTML from the template
- `templates/summary-code/skeleton-en.html` is the component catalog (left to right). Copy its `<head>` exactly (its `studentaid-style` meta, the KaTeX links, `summary.css`, `math.js` and `linefig.js`; `render_pdf.py` resolves the paths), keep `<html lang="en" dir="ltr">`, set the footer `@page { @bottom-right { content: "<course> · <lecture>"; } }`, `doc-meta` (course · lecture | date if known), `doc-title` (the lecture's main topic).
- Use only catalog components: `h2.sec` / `h3.sub` (the stylesheet adds the `##` marks: write only the text), paragraphs, `.kv` (one `<div>` per `key = value` line, optional `<i>` comment), `ol.terms` (bold term + definition), `code` for names in prose, `ul.pts` / `.plus` / `.minus`, callouts (`Key points`, `exam` = On the exam, `example` = Example), `.formula` (display LaTeX + optional `.where`), `table.nb`, `.cols2`, figures.
- Hebrew words, if any must stay, go in `<span lang="he" dir="rtl">`. `.en` and `.ltr` are not needed on an English page.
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
- `figure.fig.side` floats beside text (right on an LTR page) → follow the related text with `<div class="clear"></div>`;
  `figure.fig.wide` spans the page; add `narrow` (72% width) for tall wide figures.

## 5. Render and check
```bash
python3 scripts/render_pdf.py "<dir>/<name> - Summary.html" "<dir>/<name> - Summary.pdf"
```
Read the PDF and check every page: nothing cut or overlapping, figures drawn, every formula typeset (no red KaTeX errors), every formula typeset (no red KaTeX errors), callout tabs readable, no heading stranded at
a page bottom, no nearly empty last page. Re-read the text once for meta-commentary and the "generated" tells; rewrite
those sentences. Fix and re-render until clean.

## 6. Report
2–4 lines to the user (in chat, never in the PDF): PDF path, page count, topics covered, and what was left out because
the transcript was unclear.

## 7. Illustration rules (figures)
A figure is there to make something understood that prose cannot carry as well. A wrong, vague or decorative figure is
worse than none.

**Before drawing, answer in one sentence: what will the reader understand from this figure that the text does not
already give them?** If there is no clear answer, no figure.

**Source and domain accuracy**
- Every `<figure>` carries `data-slides="12,13"`: the slide pages (1-based PDF pages) the drawing is based on, or
  `data-slides="none"` when it comes from the transcript alone.
- The slides are the source of truth. When a slide contains the diagram, rebuild that diagram (same parts, same order,
  same terms). Without a slide, draw only what the transcript states explicitly.
- Draw it the way the field draws it: conventional symbols, axes with names and units, structures in the right
  proportion and relationship. Never encode data with sizes or shapes that have no numbers behind them, and no abstract
  geometry standing for a concept without an explicit label.
- If you are not sure about a detail, leave the detail out; if the figure cannot be made correct, leave the figure out.

**When NOT to draw (decide this first)**
- The figure would only restate a sentence or numbers already in the text. A comparison figure is allowed only if the
  proportions are drawn to scale from the numbers in the source.
- It is a loose metaphor or decoration, or its meaning needs the text to be understood.
- The slides have no diagram for it and the transcript only describes it in words you cannot place correctly.

**Meaning and readability**
- Every element is identifiable: each part of the drawing has a label, or is explained by an arrow-and-label pair.
- Prefer **arrows with labels** (`lines: [{ x1, y1, x2, y2, arrow: true }]` plus a `labels` entry) to show which label
  belongs to which part, the direction of a process, cause → effect. A process of several steps gets numbered steps
  joined by arrows.
- Labels are short (1–3 words), real text, never overlapping each other or a shape, and large enough to read at print size
  (side figure: viewBox width ≤ 240; labels ≥ 10 units).
- No empty areas: every part of the viewBox is used.
- The caption states the take-away, not just the name ("A sub-clone emerges over time", not "Figure of growth").

**Size follows purpose, not a fixed limit**
- `side` (≈64 mm): one object, one curve, up to ~6 labels.
- `wide`: a multi-step process, a structure with many parts, a spatial/temporal relationship. Add `narrow` to a tall wide
  figure.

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
