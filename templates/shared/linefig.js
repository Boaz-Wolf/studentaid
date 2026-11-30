/*
 * Line-drawing figures for the technical (blueprint) and code (terminal) summary styles.
 *
 * Same data format as watercolor.js (so the Studio's figure review works unchanged) and the same global API,
 * window.Watercolor = { render, FIGS }, but drawn as clean vector lines. All colours come from the style's
 * summary.css (classes lf-*, c-<colour>), so one renderer serves every dark style.
 *
 * A figure is { vb, groups: [...] }. Each group may hold:
 *   t       – SVG transform for the group
 *   shapes  – [{ d, c, o?, dash? }]   outlined areas with a light tint
 *   strokes – [{ d, c, w? }]          thick coloured strokes
 *   lines   – [d] or [{ x1, y1, x2, y2, arrow?, dash? }]   thin lines
 *   dots    – [[x, y]] or [{ x, y, r?, c? }]
 *   labels  – [{ x, y, s, cls? }]     real text; cls "en" for Latin, "big" for a title, "start"/"end" to anchor
 *   plot    – a graph drawn from data coordinates (see below)
 * plot = { box: [x, y, w, h],          where the plotting area sits in the viewBox
 *          x: [min, max], y: [min, max],
 *          xl: "S (g/L)", yl: "μ (1/h)",                       axis titles (with units)
 *          xticks: [0, 2, 4], yticks: [0, 0.5, 1],             tick values (numbers, printed as given)
 *          grid: true,                                          faint grid at the ticks
 *          curves: [{ pts: [[x, y], ...], c?, dash?, label?, at? }],   polyline through data points; label at
 *                                                               point index `at` (default: last point)
 *          hlines: [{ v, s?, dash? }], vlines: [{ v, s?, dash? }],     reference lines (e.g. μmax, Ks)
 *          marks:  [{ x, y, s? }] }                             marked data points with an optional label
 * Colours: peach lav pink blue mint yellow green glass (each style maps them to its own palette).
 */
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const FIGS = {};

  function el(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) if (attrs[k] !== undefined && attrs[k] !== null) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  const col = (c) => "c-" + (c || "ink");

  function arrowHead(x1, y1, x2, y2, len = 6) {
    const a = Math.atan2(y2 - y1, x2 - x1), w = 0.42;
    const p = (ang) => `${(x2 - len * Math.cos(ang)).toFixed(1)},${(y2 - len * Math.sin(ang)).toFixed(1)}`;
    return `M${p(a - w)} L${x2},${y2} L${p(a + w)}`;
  }

  function label(g, x, y, s, cls) {
    const t = el("text", { x, y, class: "lf-lbl " + (cls || "") }, g);
    t.textContent = s;
    return t;
  }

  function plot(g, p, key) {
    const [bx, by, bw, bh] = p.box;
    const [x0, x1] = p.x, [y0, y1] = p.y;
    if (!(bw > 0 && bh > 0 && x1 !== x0 && y1 !== y0)) throw new Error("plot needs box [x,y,w,h], x [min,max], y [min,max]");
    const X = (v) => bx + ((v - x0) / (x1 - x0)) * bw;
    const Y = (v) => by + bh - ((v - y0) / (y1 - y0)) * bh;
    const fmt = (v) => String(v);
    if (p.grid) {
      for (const v of p.xticks || []) el("path", { d: `M${X(v)},${by} L${X(v)},${by + bh}`, class: "lf-grid" }, g);
      for (const v of p.yticks || []) el("path", { d: `M${bx},${Y(v)} L${bx + bw},${Y(v)}`, class: "lf-grid" }, g);
    }
    // axes with arrow heads (the x axis always points right: graphs are read left to right, also on a Hebrew page)
    el("path", { d: `M${bx},${by + bh} L${bx + bw + 6},${by + bh}`, class: "lf-axis" }, g);
    el("path", { d: arrowHead(bx, by + bh, bx + bw + 6, by + bh), class: "lf-axis" }, g);
    el("path", { d: `M${bx},${by + bh} L${bx},${by - 6}`, class: "lf-axis" }, g);
    el("path", { d: arrowHead(bx, by + bh, bx, by - 6), class: "lf-axis" }, g);
    for (const v of p.xticks || []) {
      el("path", { d: `M${X(v)},${by + bh} L${X(v)},${by + bh + 3}`, class: "lf-axis" }, g);
      label(g, X(v), by + bh + 12, fmt(v), "en tick");
    }
    for (const v of p.yticks || []) {
      el("path", { d: `M${bx - 3},${Y(v)} L${bx},${Y(v)}`, class: "lf-axis" }, g);
      label(g, bx - 5, Y(v) + 3, fmt(v), "en tick end");
    }
    if (p.xl) label(g, bx + bw, by + bh + 24, p.xl, "en axis end");
    if (p.yl) label(g, bx + 4, by - 10, p.yl, "en axis start");
    for (const h of p.hlines || []) {
      el("path", { d: `M${bx},${Y(h.v)} L${bx + bw},${Y(h.v)}`, class: "lf-ref" + (h.dash === false ? "" : " dash") }, g);
      if (h.s) label(g, bx + bw - 2, Y(h.v) + 9, h.s, "en end");    // under the line, at the right end
    }
    for (const v of p.vlines || []) {
      el("path", { d: `M${X(v.v)},${by} L${X(v.v)},${by + bh}`, class: "lf-ref" + (v.dash === false ? "" : " dash") }, g);
      if (v.s) label(g, X(v.v) + 3, by + bh - 5, v.s, "en start");   // low in the plot: the top belongs to the axis title and hlines
    }
    for (const c of p.curves || []) {
      if (!Array.isArray(c.pts) || c.pts.length < 2) throw new Error("curve needs pts [[x,y],...]");
      const d = c.pts.map(([x, y], i) => `${i ? "L" : "M"}${X(x).toFixed(1)},${Y(y).toFixed(1)}`).join(" ");
      el("path", { d, class: `lf-curve ${col(c.c || "blue")}` + (c.dash ? " dash" : "") }, g);
      if (c.label) {
        const [lx, ly] = c.pts[c.at ?? c.pts.length - 1];
        label(g, X(lx) + 3, Y(ly) - 5, c.label, "en start " + col(c.c || "blue"));
      }
    }
    for (const m of p.marks || []) {
      el("circle", { cx: X(m.x), cy: Y(m.y), r: 2.4, class: "lf-mark" }, g);
      if (m.s) label(g, X(m.x) + 4, Y(m.y) - 5, m.s, "en start");
    }
  }

  function render(svg, fig) {
    svg.setAttribute("viewBox", fig.vb);
    svg.classList.add("lf");
    const key = svg.dataset.fig || fig.name;
    for (const grp of fig.groups || []) {
      const g = el("g", { transform: grp.t }, svg);
      const guard = (what, fn) => { try { fn(); } catch (e) { console.error(`figure: ${key}: ${what}: ${e.message}`); } };
      for (const s of grp.shapes || []) guard("shape", () =>
        el("path", { d: s.d, class: `lf-shape ${col(s.c)}` + (s.dash ? " dash" : ""), opacity: s.o }, g));
      for (const s of grp.strokes || []) guard("stroke", () =>
        el("path", { d: s.d, class: `lf-stroke ${col(s.c)}`, "stroke-width": s.w ? s.w * 0.6 : undefined }, g));
      for (const ln of grp.lines || []) guard("line", () => {
        const cls = "lf-line" + ((typeof ln === "object" && ln.dash) || grp.dash ? " dash" : "");
        if (typeof ln === "string") { el("path", { d: ln, class: cls }, g); return; }
        el("path", { d: `M${ln.x1},${ln.y1} L${ln.x2},${ln.y2}`, class: cls }, g);
        if (ln.arrow) el("path", { d: arrowHead(ln.x1, ln.y1, ln.x2, ln.y2), class: "lf-line" }, g);
      });
      for (const d of grp.dots || []) guard("dot", () => {
        const [x, y, r, c] = Array.isArray(d) ? d : [d.x, d.y, d.r, d.c];
        el("circle", { cx: x, cy: y, r: r || 1.8, class: `lf-dot ${col(c)}` }, g);
      });
      if (grp.plot) guard("plot", () => plot(g, grp.plot, key));
      for (const l of grp.labels || []) guard("label", () => label(g, l.x, l.y, l.s, l.cls));
    }
    return svg;
  }


  // layout check (after the fonts load): two labels of one figure drawn on top of each other
  function checkLabels(svg, key, prefix) {
    const boxes = [...svg.querySelectorAll("text")].map((t) => [t.textContent, t.getBBox()]).filter(([, b]) => b.width && b.height);
    for (let i = 0; i < boxes.length; i++) for (let k = i + 1; k < boxes.length; k++) {
      const [sa, a] = boxes[i], [sb, b] = boxes[k];
      const w = Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x);
      const h = Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y);
      if (w > 0 && h > 0 && w * h > 0.25 * Math.min(a.width * a.height, b.width * b.height))
        console.error(`${prefix}: ${key}: labels overlap: "${sa}" / "${sb}"`);
    }
  }

  window.Watercolor = { render, FIGS, helpers: {
    circ: (cx, cy, r) => `M${cx - r},${cy} a${r},${r} 0 1,0 ${2 * r},0 a${r},${r} 0 1,0 ${-2 * r},0 Z`,
    rrect: (x, y, w, h, r) => `M${x + r},${y} h${w - 2 * r} a${r},${r} 0 0 1 ${r},${r} v${h - 2 * r} a${r},${r} 0 0 1 ${-r},${r} h${-(w - 2 * r)} a${r},${r} 0 0 1 ${-r},${-r} v${-(h - 2 * r)} a${r},${r} 0 0 1 ${r},${-r} Z`,
  } };

  // <svg data-fig="key"></svg> draws Watercolor.FIGS.key, defined in an inline <script> after this file.
  document.addEventListener("DOMContentLoaded", () => {
    const drawn = [];
    for (const svg of document.querySelectorAll("svg[data-fig]")) {
      const fig = FIGS[svg.dataset.fig];
      if (fig) drawn.push(render(svg, fig));
      else console.error("figure: unknown figure " + svg.dataset.fig + " (this style has no built-in figures: define it)");
    }
    document.fonts.ready.then(() => drawn.forEach((svg) => checkLabels(svg, svg.dataset.fig, "figure")));
  });
})();
