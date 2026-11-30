/*
 * LaTeX math for studentaid summaries (all styles), typeset with KaTeX before printing.
 *   inline:  \( \mu = \frac{\mu_{max} S}{K_s + S} \)
 *   display: \[ ... \tag{1} \]   (a numbered equation; refer to it in the text as (1))
 * Needs katex/katex.min.js + katex/contrib auto-render (loaded before this file) and math.css.
 * A formula KaTeX cannot parse is shown in red and logged as "math: ..." (render_pdf.py reports it).
 */
(function () {
  const OPTS = {
    delimiters: [
      { left: "\\[", right: "\\]", display: true },
      { left: "\\(", right: "\\)", display: false },
    ],
    ignoredTags: ["script", "noscript", "style", "textarea", "pre", "code", "svg"],
    throwOnError: false,
    errorColor: "#e5484d",
    strict: "ignore",
    trust: false,
    errorCallback: (msg, err) => console.error("math: " + msg + " " + (err && err.message ? err.message : err)),
  };

  function typeset(el) {
    if (!window.renderMathInElement) {
      console.error("math: KaTeX not loaded");
      return;
    }
    renderMathInElement(el || document.body, OPTS);
    // KaTeX renders bad input in red without throwing: report those too
    for (const e of (el || document.body).querySelectorAll(".katex-error")) {
      console.error("math: cannot parse " + (e.getAttribute("title") || e.textContent).slice(0, 160));
    }
    // an unknown command (a typo, a custom macro) is drawn inside the formula in the error colour, without an error element
    for (const e of (el || document.body).querySelectorAll('.katex [style*="color"]')) {
      if (e.style.color === "rgb(229, 72, 77)" && !e.parentElement.closest('[style*="color: rgb(229, 72, 77)"]'))
        console.error("math: cannot parse: unknown command " + e.textContent.slice(0, 60));
    }
    // a formula whose braces don't balance is never matched to its closing delimiter: it stays as raw LaTeX source
    const walker = document.createTreeWalker(el || document.body, NodeFilter.SHOW_TEXT);
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      if (n.parentElement.closest("script, style, .katex, svg")) continue;
      const m = n.nodeValue.match(/\\[\(\[][\s\S]{0,120}/);
      if (m) console.error("math: not typeset (check its braces and closing delimiter): " + m[0].replace(/\s+/g, " "));
    }
  }

  // layout check (after the fonts load): an equation number (\tag) drawn on top of its formula, e.g. in a box too narrow for both
  const hit = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
  function checkLayout(root) {
    for (const tag of (root || document.body).querySelectorAll(".katex-display .tag")) {
      const t = tag.getBoundingClientRect();
      const bases = [...tag.closest(".katex-html").querySelectorAll(":scope > .base")];
      const box = tag.closest(".katex-display").parentElement.closest("div, p, li, td, th, figure, body").getBoundingClientRect();
      if (bases.some((b) => hit(t, b.getBoundingClientRect())))
        console.error("math: the equation number " + tag.textContent.trim() + " overlaps its formula (the box is too narrow)");
      else if ([t, ...bases.map((b) => b.getBoundingClientRect())].some((r) => r.right > box.right + 1 || r.left < box.left - 1))
        console.error("math: the equation " + tag.textContent.trim() + " sticks out of its box (the box is too narrow)");
    }
  }

  window.StudentaidMath = { typeset, checkLayout };
  if (!window.MATH_MANUAL) document.addEventListener("DOMContentLoaded", () => {
    typeset(document.body);
    document.fonts.ready.then(() => checkLayout(document.body));
  });
})();
