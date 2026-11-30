/*
 * Watercolor notebook illustrations for studentaid summaries.
 *
 * A figure is plain data: { vb, groups: [...] }. Each group may hold:
 *   t       – SVG transform for the group
 *   shapes  – [{ d, c, o?, dash? }]  filled areas, painted as layered watercolor
 *   strokes – [{ d, c, w? }]         thick coloured strokes (chromosomes, strands)
 *   lines   – [d]                    thin ink lines (color / width / dash set on the group)
 *   dots    – [[x, y]]               small ink dots
 *   labels  – [{ x, y, s, cls? }]    real text in the page font
 * Colours are keys of PAL; every key has a [light, dark] pair.
 */
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const INK = "#3b3768";
  const PAL = {
    peach: ["#f8c9a8", "#e59a6e"], lav: ["#cdbff0", "#9a86d4"], pink: ["#f4b6c6", "#dc7896"],
    blue: ["#a8cdea", "#6a9fd1"], mint: ["#b5e3d6", "#5fb69b"], yellow: ["#f7e19b", "#dfb246"],
    green: ["#c7e5a8", "#86bd5f"], glass: ["#e8f3fb", "#b3d0e8"],
  };

  const DEFS = `
    <filter id="wc-rough" filterUnits="userSpaceOnUse" x="-100" y="-100" width="800" height="400">
      <feTurbulence type="fractalNoise" baseFrequency="0.04" numOctaves="2" seed="3" result="w"/>
      <feDisplacementMap in="SourceGraphic" in2="w" scale="2.4" xChannelSelector="R" yChannelSelector="G"/>
    </filter>
    <filter id="wc-wash" x="-25%" y="-25%" width="150%" height="150%">
      <feTurbulence type="fractalNoise" baseFrequency="0.022" numOctaves="3" seed="11" result="w"/>
      <feDisplacementMap in="SourceGraphic" in2="w" scale="6" xChannelSelector="R" yChannelSelector="G" result="d"/>
      <feGaussianBlur in="d" stdDeviation="0.6" result="b"/>
      <feTurbulence type="fractalNoise" baseFrequency="0.6" numOctaves="3" seed="4" result="n"/>
      <feColorMatrix in="n" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -0.9 1.15" result="a"/>
      <feComposite in="b" in2="a" operator="in"/>
    </filter>
    <filter id="wc-bleed" x="-25%" y="-25%" width="150%" height="150%">
      <feTurbulence type="fractalNoise" baseFrequency="0.05" numOctaves="2" seed="9" result="w"/>
      <feDisplacementMap in="SourceGraphic" in2="w" scale="4" xChannelSelector="R" yChannelSelector="G" result="d"/>
      <feGaussianBlur in="d" stdDeviation="0.9"/>
    </filter>
    <filter id="wc-stroke" filterUnits="userSpaceOnUse" x="-100" y="-100" width="800" height="400">
      <feTurbulence type="fractalNoise" baseFrequency="0.045" numOctaves="2" seed="5" result="w"/>
      <feDisplacementMap in="SourceGraphic" in2="w" scale="2.5" xChannelSelector="R" yChannelSelector="G" result="d"/>
      <feGaussianBlur in="d" stdDeviation="0.35"/>
    </filter>
    <radialGradient id="wc-shadeGrad" cx="0.28" cy="0.25" r="0.95">
      <stop offset="0.38" stop-color="#000"/><stop offset="1" stop-color="#fff"/>
    </radialGradient>
    <mask id="wc-shade" maskContentUnits="objectBoundingBox"><rect width="1" height="1" fill="url(#wc-shadeGrad)"/></mask>
    <radialGradient id="wc-hiGrad" cx="0.32" cy="0.28" r="0.22">
      <stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/>
    </radialGradient>
    <mask id="wc-hilite" maskContentUnits="objectBoundingBox"><rect width="1" height="1" fill="url(#wc-hiGrad)"/></mask>`;

  function el(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) if (attrs[k] !== undefined) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }

  function ensureDefs() {
    if (document.getElementById("wc-defs")) return;
    const svg = el("svg", { id: "wc-defs", width: 0, height: 0, "aria-hidden": "true", style: "position:absolute" });
    svg.innerHTML = `<defs>${DEFS}</defs>`;
    document.body.prepend(svg);
  }

  function shape(g, s) {
    const [light, dark] = PAL[s.c];
    const o = s.o ?? 1;
    const off = "translate(1.2 1)";
    el("path", { d: s.d, fill: light, filter: "url(#wc-wash)", opacity: 0.95 * o, transform: off }, g);
    const sh = el("g", { mask: "url(#wc-shade)" }, g);
    el("path", { d: s.d, fill: dark, filter: "url(#wc-wash)", opacity: 0.7 * o, transform: off }, sh);
    el("path", { d: s.d, fill: "none", stroke: dark, "stroke-width": 2.6, opacity: 0.45 * o, filter: "url(#wc-bleed)", transform: off }, g);
    const hi = el("g", { mask: "url(#wc-hilite)" }, g);
    el("path", { d: s.d, fill: "#fff", opacity: 0.75 }, hi);
    el("path", {
      d: s.d, fill: "none", stroke: INK, "stroke-width": s.dash ? 1.1 : 1.4, opacity: 0.9,
      "stroke-dasharray": s.dash ? "4 4" : undefined, "stroke-linejoin": "round", filter: "url(#wc-rough)",
    }, g);
  }

  function stroke(g, s) {
    const [light, dark] = PAL[s.c];
    const w = s.w ?? 3.6;
    const common = { d: s.d, fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round", filter: "url(#wc-stroke)" };
    el("path", { ...common, stroke: dark, "stroke-width": w, opacity: 0.9 }, g);
    el("path", { ...common, stroke: light, "stroke-width": w * 0.4, opacity: 0.9, transform: "translate(-0.5 -0.5)" }, g);
  }

  // Figures can be written by a model, so the renderer is tolerant and reports instead of dying silently:
  //   dots:   [x, y]  or  { x, y, r?, c? }          (c = palette colour name)
  //   lines:  "M.. path"  or  { x1, y1, x2, y2, arrow?, dash?, label? }   (arrow: true adds an arrow head at x2,y2)
  //   labels: { x, y, s, cls? }                      (cls "en" for English, "big" for emphasis)
  function arrowHead(x1, y1, x2, y2, len = 7) {
    const a = Math.atan2(y2 - y1, x2 - x1), w = 0.45;
    const p = (ang) => `${(x2 - len * Math.cos(ang)).toFixed(1)},${(y2 - len * Math.sin(ang)).toFixed(1)}`;
    return `M${p(a - w)} L${x2},${y2} L${p(a + w)}`;
  }

  function render(svg, fig) {
    ensureDefs();
    svg.setAttribute("viewBox", fig.vb);
    const key = svg.dataset.fig || fig.name;
    for (const grp of fig.groups) {
      const g = el("g", { transform: grp.t }, svg);
      const guard = (what, fn) => { try { fn(); } catch (e) { console.error(`watercolor: ${key}: ${what}: ${e.message}`); } };
      for (const s of grp.shapes || []) guard("shape", () => shape(g, s));
      for (const s of grp.strokes || []) guard("stroke", () => stroke(g, s));
      for (const ln of grp.lines || []) guard("line", () => {
        const common = {
          fill: "none", stroke: grp.color || INK, "stroke-width": grp.width || 1.1, opacity: grp.opacity,
          "stroke-linecap": "round", "stroke-linejoin": "round", filter: "url(#wc-rough)",
        };
        if (typeof ln === "string") {
          el("path", { ...common, d: ln, "stroke-dasharray": grp.dash ? "4 4" : undefined }, g);
        } else {
          el("path", { ...common, d: `M${ln.x1},${ln.y1} L${ln.x2},${ln.y2}`,
                       "stroke-dasharray": ln.dash || grp.dash ? "4 4" : undefined }, g);
          if (ln.arrow) el("path", { ...common, d: arrowHead(ln.x1, ln.y1, ln.x2, ln.y2) }, g);
        }
      });
      for (const d of grp.dots || []) guard("dot", () => {
        const [x, y, r, c] = Array.isArray(d) ? d : [d.x, d.y, d.r, d.c];
        const col = c && PAL[c] ? PAL[c][1] : INK;
        el("circle", { cx: x, cy: y, r: r || 1.6, fill: col, opacity: c ? 0.85 : 0.55 }, g);
      });
      for (const l of grp.labels || []) guard("label", () => {
        const t = el("text", { x: l.x, y: l.y, class: "wc-lbl " + (l.cls || "") }, g);
        t.textContent = l.s;
      });
    }
    return svg;
  }

  // ---- path helpers --------------------------------------------------------
  const circ = (cx, cy, r) => `M${cx - r},${cy} a${r},${r} 0 1,0 ${2 * r},0 a${r},${r} 0 1,0 ${-2 * r},0 Z`;
  const oval = (cx, cy, rx, ry) => `M${cx - rx},${cy} a${rx},${ry} 0 1,0 ${2 * rx},0 a${rx},${ry} 0 1,0 ${-2 * rx},0 Z`;
  const rrect = (x, y, w, h, r) =>
    `M${x + r},${y} L${x + w - r},${y} A${r},${r} 0 0 1 ${x + w},${y + r} L${x + w},${y + h - r} A${r},${r} 0 0 1 ${x + w - r},${y + h} ` +
    `L${x + r},${y + h} A${r},${r} 0 0 1 ${x},${y + h - r} L${x},${y + r} A${r},${r} 0 0 1 ${x + r},${y} Z`;
  // X-shaped chromosome centred at (cx, cy), rotated by deg
  function chromX(cx, cy, deg = 0) {
    const a = (deg * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a);
    const p = (x, y) => `${(cx + x * c - y * s).toFixed(1)},${(cy + x * s + y * c).toFixed(1)}`;
    return `M${p(-4.5, -7)} Q${p(0, 0)} ${p(4.5, 7)} M${p(4.5, -7)} Q${p(0, 0)} ${p(-4.5, 7)}`;
  }
  const chromL = (x, y) => `M${x + 4},${y - 6} Q${x - 3},${y} ${x + 4},${y + 6}`;
  const chromR = (x, y) => `M${x - 4},${y - 6} Q${x + 3},${y} ${x - 4},${y + 6}`;
  const arrow = (x1, x2, y) => `M${x1},${y} Q${(x1 + x2) / 2},${y - 5} ${x2},${y} M${x2 - 6},${y - 5} L${x2},${y} L${x2 - 6},${y + 5}`;

  // ---- figure library -------------------------------------------------------
  const FIGS = {};

  FIGS.mitosis = {
    name: "שלבי מיטוזה", wide: true, vb: "0 0 540 160",
    groups: [
      { shapes: [{ d: circ(75, 75, 48), c: "peach" }, { d: circ(75, 75, 27), c: "lav", o: 0.6, dash: true }],
        strokes: [{ d: chromX(63, 66, 20), c: "pink" }, { d: chromX(86, 64, -30), c: "blue" }, { d: chromX(68, 88, 60), c: "blue" }, { d: chromX(88, 86, 10), c: "pink" }] },
      { lines: [arrow(128, 152, 75), arrow(258, 278, 75), arrow(392, 408, 75)], width: 1.6 },

      { shapes: [{ d: circ(205, 75, 48), c: "peach" }] },
      { lines: ["M168,75 L205,52 M168,75 L205,67 M168,75 L205,83 M168,75 L205,98", "M242,75 L205,52 M242,75 L205,67 M242,75 L205,83 M242,75 L205,98"], color: "#6a678a", width: 0.8 },
      { lines: ["M164,71 L172,79 M172,71 L164,79 M238,71 L246,79 M246,71 L238,79"], width: 1.5 },
      { strokes: [{ d: chromX(205, 52), c: "pink" }, { d: chromX(205, 67), c: "blue" }, { d: chromX(205, 83), c: "pink" }, { d: chromX(205, 98), c: "blue" }] },

      { shapes: [{ d: oval(335, 75, 54, 45), c: "peach" }] },
      { lines: ["M292,75 L316,56 M292,75 L314,69 M292,75 L314,81 M292,75 L316,94", "M378,75 L354,56 M378,75 L356,69 M378,75 L356,81 M378,75 L354,94"], color: "#6a678a", width: 0.8 },
      { lines: ["M288,71 L296,79 M296,71 L288,79 M374,71 L382,79 M382,71 L374,79"], width: 1.5 },
      { strokes: [
        { d: chromL(318, 56), c: "pink" }, { d: chromL(316, 69), c: "blue" }, { d: chromL(316, 81), c: "pink" }, { d: chromL(318, 94), c: "blue" },
        { d: chromR(352, 56), c: "pink" }, { d: chromR(354, 69), c: "blue" }, { d: chromR(354, 81), c: "pink" }, { d: chromR(352, 94), c: "blue" }] },

      { shapes: [
        { d: "M445,41 C425,41 411,57 411,75 C411,93 425,109 445,109 C458,109 463,100 470,100 C477,100 482,109 495,109 C515,109 529,93 529,75 C529,57 515,41 495,41 C482,41 477,50 470,50 C463,50 458,41 445,41Z", c: "peach" },
        { d: circ(443, 75, 16), c: "lav" }, { d: circ(497, 75, 16), c: "lav" }],
        strokes: [{ d: "M435,70 q4,-4 8,0 t8,0 M437,81 q4,4 8,0", c: "pink", w: 2.6 }, { d: "M489,70 q4,-4 8,0 t8,0 M491,81 q4,4 8,0", c: "blue", w: 2.6 }] },

      { labels: [{ x: 75, y: 146, s: "פרופאזה", cls: "big" }, { x: 205, y: 146, s: "מטאפאזה", cls: "big" }, { x: 335, y: 146, s: "אנאפאזה", cls: "big" }, { x: 470, y: 146, s: "טלופאזה", cls: "big" }] },
    ],
  };

  FIGS.cell = {
    name: "תא בעל חיים", vb: "0 0 220 170",
    groups: [
      { shapes: [{ d: "M40,85 C40,40 90,25 125,30 C170,36 190,65 185,95 C180,135 140,150 105,145 C65,140 40,125 40,85Z", c: "peach" }] },
      { lines: ["M84,60 q-10,25 0,50", "M78,66 q-8,19 0,38", "M140,58 q12,27 0,54"], color: "#6a9fd1" },
      { shapes: [{ d: circ(112, 85, 27), c: "lav" }, { d: circ(118, 80, 9), c: "pink" }] },
      { t: "translate(70 120) rotate(-20)", shapes: [{ d: oval(0, 0, 15, 7.5), c: "yellow" }], lines: ["M-10,0 q2.5,-5 5,0 t5,0 t5,0 t5,0"] },
      { t: "translate(158 110) rotate(25)", shapes: [{ d: oval(0, 0, 13, 6.5), c: "yellow" }], lines: ["M-8,0 q2,-4 4,0 t4,0 t4,0 t4,0"] },
      { dots: [[60, 72], [150, 50], [95, 128], [166, 82], [118, 128], [62, 98]] },
      { lines: ["M125,72 L168,22", "M60,123 L22,150", "M57,48 L30,24"], width: 0.9 },
      { labels: [{ x: 180, y: 18, s: "גרעין" }, { x: 30, y: 163, s: "מיטוכונדריה" }, { x: 28, y: 17, s: "קרום התא" }] },
    ],
  };

  FIGS.dna = (function () {
    const cy = 85, amp = 38, k = (2 * Math.PI) / 120, x0 = 14, x1 = 206;
    const pairs = [["pink", "green"], ["yellow", "lav"], ["green", "pink"], ["lav", "yellow"]];
    const rungs = [];
    let i = 0;
    for (let x = x0 + 6; x < x1; x += 11, i++) {
      const y1 = cy + amp * Math.sin(k * (x - x0)), y2 = cy - amp * Math.sin(k * (x - x0));
      if (Math.abs(y1 - y2) < 8) continue;
      const ym = (y1 + y2) / 2, [a, b] = pairs[i % 4];
      rungs.push({ d: `M${x},${y1.toFixed(1)} L${x},${ym.toFixed(1)}`, c: a, w: 5 }, { d: `M${x},${ym.toFixed(1)} L${x},${y2.toFixed(1)}`, c: b, w: 5 });
    }
    const strand = (sign) => {
      let d = "";
      for (let x = x0; x <= x1; x += 3) d += (d ? " L" : "M") + x + "," + (cy + sign * amp * Math.sin(k * (x - x0))).toFixed(1);
      return d;
    };
    return {
      name: "סליל DNA", vb: "0 0 220 170",
      groups: [
        { strokes: rungs },
        { lines: [strand(1), strand(-1)], width: 8.5 },
        { strokes: [{ d: strand(1), c: "blue", w: 6 }, { d: strand(-1), c: "pink", w: 6 }] },
      ],
    };
  })();

  FIGS.flask = {
    name: "ארלנמאייר", vb: "0 0 200 170",
    groups: [
      { shapes: [
        { d: "M85,24 L85,65 L45,140 Q42,148 52,148 L148,148 Q158,148 155,140 L115,65 L115,24 Z", c: "glass" },
        { d: "M63.7,105 Q82,99 100,105 T136.3,105 L155,140 Q158,148 148,148 L52,148 Q42,148 45,140 Z", c: "mint" },
        { d: "M80,20 L120,20 L120,27 L80,27 Z", c: "glass" }] },
      { lines: ["M92,80 L100,80", "M88,92 L98,92", "M80,118 L92,118", circ(90, 125, 4), circ(110, 132, 3), circ(118, 118, 2.5), circ(102, 88, 2.5), circ(104, 52, 3)] },
      { lines: ["M130,40 q8,-6 4,-14", "M140,52 q6,-4 3,-10"], color: "#6a678a" },
    ],
  };

  FIGS.pills = {
    name: "כמוסה וטבליות", vb: "0 0 200 170",
    groups: [
      { t: "translate(78 70) rotate(-30)", shapes: [
        { d: "M0,-16 L-34,-16 A16,16 0 0 0 -34,16 L0,16 Z", c: "pink" },
        { d: "M0,-16 L34,-16 A16,16 0 0 1 34,16 L0,16 Z", c: "blue" }] },
      { shapes: [{ d: circ(142, 112, 24), c: "yellow" }], lines: ["M126,112 L158,112"] },
      { shapes: [{ d: circ(62, 128, 13), c: "lav" }] },
      { dots: [[112, 36], [178, 78], [30, 96]] },
    ],
  };

  FIGS.pk = {
    name: "עקומת ריכוז–זמן", vb: "0 0 220 170",
    groups: [
      { shapes: [{ d: "M34,140 C44,60 58,40 72,42 C102,46 122,92 196,126 L196,140 Z", c: "pink", o: 0.7 }] },
      { lines: ["M34,18 L34,140 L204,140", "M30,24 L34,18 L38,24", "M198,136 L204,140 L198,144"], width: 1.5 },
      { strokes: [{ d: "M34,140 C44,60 58,40 72,42 C102,46 122,92 196,126", c: "pink", w: 3.2 }] },
      { lines: ["M34,42 L72,42 L72,140", "M34,91 L112,91 L112,140"], dash: true, width: 0.9 },
      { lines: ["M74,152 L110,152 M74,148 L74,156 M110,148 L110,156"], width: 0.9 },
      { labels: [{ x: 18, y: 45, s: "Cmax", cls: "en" }, { x: 20, y: 94, s: "½", cls: "en" }, { x: 92, y: 166, s: "t½", cls: "en" },
        { x: 200, y: 158, s: "זמן" }, { x: 40, y: 10, s: "ריכוז בפלזמה" }] },
    ],
  };

  FIGS.enzyme = {
    name: "אנזים–סובסטרט", vb: "0 0 220 170",
    groups: [
      { shapes: [
        { d: "M70,45 C35,45 22,80 28,105 C34,130 62,140 88,132 C100,128 104,122 104,118 L78,95 L104,72 C104,62 92,45 70,45Z", c: "lav" },
        { d: "M150,74 L127,95 L150,116 C160,108 162,82 150,74Z", c: "yellow" }] },
      { lines: ["M168,82 L184,78", "M170,95 L190,95", "M168,108 L184,112"], color: "#6a678a" },
      { lines: ["M112,62 L92,84"], width: 0.9 },
      { labels: [{ x: 58, y: 158, s: "אנזים" }, { x: 150, y: 138, s: "סובסטרט" }, { x: 118, y: 56, s: "אתר פעיל" }] },
    ],
  };

  FIGS.bacterium = {
    name: "חיידק", vb: "0 0 220 170",
    groups: [
      { t: "translate(100 85) rotate(-15)",
        lines: ["M58,0 q10,-10 20,0 t20,0 t20,0", "M54,8 q10,10 18,4 t18,8 t16,2",
          "M-40,-30 L-44,-38", "M-15,-32 L-15,-41", "M15,-32 L17,-41", "M-40,30 L-44,38", "M0,32 L0,41", "M30,30 L33,38"] },
      { t: "translate(100 85) rotate(-15)",
        shapes: [{ d: rrect(-62, -32, 124, 64, 32), c: "green" }],
        lines: [rrect(-55, -25, 110, 50, 25)],
        strokes: [{ d: "M-30,-4 q6,-10 12,0 t12,0 t12,0 t12,4 q-6,10 -14,2", c: "pink", w: 2.6 }],
        dots: [[-38, 10], [30, -12], [20, 12], [-20, -14]] },
      { lines: ["M168,74 L190,56"], width: 0.9 },
      { labels: [{ x: 196, y: 50, s: "שוטון" }, { x: 60, y: 160, s: "דופן התא" }] },
      { lines: ["M60,150 L66,120"], width: 0.9 },
    ],
  };

  FIGS.receptor = (function () {
    const heads = [], tails = [];
    for (let x = 10; x <= 210; x += 12) {
      if (x > 90 && x < 130) continue;
      heads.push({ d: circ(x, 104, 5), c: "yellow" }, { d: circ(x, 144, 5), c: "yellow" });
      tails.push(`M${x - 2},109 l0,12 M${x + 2},109 l0,12 M${x - 2},139 l0,-12 M${x + 2},139 l0,-12`);
    }
    return {
      name: "קולטן וליגנד", vb: "0 0 220 170",
      groups: [
        { lines: tails, opacity: 0.6, width: 0.9 },
        { shapes: heads },
        { shapes: [
          { d: "M96,150 L96,82 Q96,74 88,72 L82,58 Q80,52 86,52 L96,56 Q110,62 124,56 L134,52 Q140,52 138,58 L132,72 Q124,74 124,82 L124,150 Z", c: "blue" },
          { d: circ(110, 26, 11), c: "pink" }] },
        { lines: ["M110,40 L110,48 M106,44 L110,48 L114,44"] },
        { lines: ["M148,27 L124,26", "M164,72 L136,66"], width: 0.9 },
        { labels: [{ x: 160, y: 30, s: "ליגנד" }, { x: 178, y: 74, s: "קולטן" }, { x: 30, y: 94, s: "קרום" }] },
      ],
    };
  })();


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

  window.Watercolor = { render, FIGS, PAL, helpers: { circ, oval, rrect, chromX, chromL, chromR, arrow } };

  // Auto-render: <svg data-fig="cell"></svg> draws FIGS.cell. Custom figures can be added to
  // Watercolor.FIGS in an inline <script> placed after this file, before the page finishes loading.
  document.addEventListener("DOMContentLoaded", () => {
    const drawn = [];
    for (const svg of document.querySelectorAll("svg[data-fig]")) {
      const fig = FIGS[svg.dataset.fig];
      if (fig) drawn.push(render(svg, fig));
      else console.error("watercolor: unknown figure " + svg.dataset.fig);
    }
    // For PDF output render_pdf.py sets window.WC_RASTER: Chrome prints SVG filters as huge
    // bitmaps (~2MB per figure), so each figure is flattened to a 3x PNG first (~10x smaller).
    // check the labels before the PDF flattening turns the figures into images
    document.fonts.ready.then(() => {
      drawn.forEach((svg) => checkLabels(svg, svg.dataset.fig, "watercolor"));
      if (window.WC_RASTER) drawn.forEach((svg) => rasterize(svg).catch((e) => console.error("watercolor:", e)));
    });
  });

  // ---- rasterize a rendered figure into an <img> (keeps the page font for labels) ----------
  let fontCss = null;
  function loadFontCss() {
    if (fontCss !== null) return fontCss;
    try {
      const xhr = new XMLHttpRequest();
      xhr.open("GET", new URL("fonts/PlaypenSansHebrew-VF.ttf", document.baseURI), false);
      xhr.overrideMimeType("text/plain; charset=x-user-defined");
      xhr.send();
      let bin = "";
      for (let i = 0; i < xhr.responseText.length; i++) bin += String.fromCharCode(xhr.responseText.charCodeAt(i) & 0xff);
      fontCss = `@font-face{font-family:"Playpen Sans Hebrew";font-weight:100 800;src:url(data:font/ttf;base64,${btoa(bin)}) format("truetype");}`;
    } catch (e) {
      console.error("watercolor: font not embedded in figure", e);
      fontCss = "";
    }
    return fontCss;
  }

  async function rasterize(svg, scale = 3) {
    const [, , w, h] = svg.getAttribute("viewBox").split(/\s+/).map(Number);
    const clone = svg.cloneNode(true);
    clone.setAttribute("xmlns", NS);
    clone.setAttribute("width", w * scale);
    clone.setAttribute("height", h * scale);
    const style = document.createElementNS(NS, "style");
    style.textContent = loadFontCss() +
      ".wc-lbl{font-family:'Playpen Sans Hebrew',sans-serif;font-size:11px;fill:#3b3768;text-anchor:middle}" +
      ".wc-lbl.en{font-size:10px;direction:ltr}.wc-lbl.big{font-size:13px;font-weight:600}";
    const defs = document.createElementNS(NS, "defs");
    defs.innerHTML = DEFS;
    clone.prepend(style, defs);
    // pad the canvas so strokes drawn outside the viewBox are kept
    const pad = 12;
    clone.setAttribute("viewBox", `${-pad} ${-pad} ${w + 2 * pad} ${h + 2 * pad}`);
    clone.setAttribute("width", (w + 2 * pad) * scale);
    clone.setAttribute("height", (h + 2 * pad) * scale);

    const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(clone)], { type: "image/svg+xml" }));
    const img = new Image();
    await new Promise((ok, bad) => { img.onload = ok; img.onerror = bad; img.src = url; });
    const canvas = document.createElement("canvas");
    canvas.width = (w + 2 * pad) * scale;
    canvas.height = (h + 2 * pad) * scale;
    canvas.getContext("2d").drawImage(img, 0, 0);
    URL.revokeObjectURL(url);

    const out = document.createElement("img");
    out.src = canvas.toDataURL("image/png");
    out.alt = svg.getAttribute("aria-label") || "";
    // keep the drawing's footprint identical: the padded area hangs outside like SVG overflow
    out.style.cssText = `display:block;width:${((w + 2 * pad) / w) * 100}%;margin:${(-pad / w) * 100}% ${(-pad / w) * 100}%;max-width:none`;
    svg.replaceWith(out);
  }
})();
