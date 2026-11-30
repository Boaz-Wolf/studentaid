"use strict";
const $ = (s, el = document) => el.querySelector(s);

const STAGE = {
  new:          { t: "מעלה…",            cls: "run",  step: 0 },
  fetch:        { t: "בתור להורדה",      cls: "wait", step: 0 },
  downloading:  { t: "מוריד מהקישור",     cls: "run",  step: 0 },
  uploaded:     { t: "בתור להכנה",       cls: "wait", step: 0 },
  preparing:    { t: "מכין אודיו",        cls: "run",  step: 0 },
  queued:       { t: "בתור לתמלול",      cls: "wait", step: 1 },
  waiting:      { t: "ממתין ל-Colab",     cls: "wait", step: 1 },
  transcribing: { t: "מתמלל",            cls: "run",  step: 1 },
  transcribed:  { t: "בתור לסיכום",      cls: "wait", step: 2 },
  summarizing:  { t: "כותב סיכום",        cls: "run",  step: 2 },
  make_extras:  { t: "בתור לתוצרים",      cls: "wait", step: 2 },
  extras:       { t: "מכין תוצרים",       cls: "run",  step: 2 },
  done:         { t: "מוכן",             cls: "ok",   step: 4 },
  error:        { t: "נכשל",             cls: "bad",  step: -1 },
};
const FAIL_STEP = { new: 0, fetch: 0, downloading: 0, uploaded: 0, preparing: 0, queued: 1, waiting: 1, transcribing: 1, transcribed: 2, summarizing: 2, make_extras: 2, extras: 2 };
const EXTRAS = [["glossary", "מילון מושגים"], ["quiz", "מבחן"], ["flashcards", "כרטיסיות"]];

let state = null;
let uploading = false;

// ---------- upload form ----------
for (const drop of document.querySelectorAll(".drop")) {
  const input = $("input", drop), hint = $(".hint", drop);
  const show = () => {
    const fs = [...input.files], f = fs[0];
    hint.textContent = !f ? "" : fs.length > 1
      ? `${fs.length} ${LANG === "en" ? "files" : "קבצים"}: ${fs.map(x => x.name).join(LANG === "en" ? " → " : " ← ")} · ${fmtSize(fs.reduce((a, x) => a + x.size, 0))}`
      : `${f.name} · ${fmtSize(f.size)}`;
    drop.classList.toggle("has", !!f);
  };
  input.addEventListener("change", show);
  drop.addEventListener("dragover", e => { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", e => {
    e.preventDefault(); drop.classList.remove("over");
    if (!e.dataTransfer.files.length) return;
    if (!input.multiple) { input.files = e.dataTransfer.files; show(); return; }
    // multi-file field: each drop adds to what is already there (same name+size = same file)
    const dt = new DataTransfer(), seen = new Set();
    for (const f of [...input.files, ...e.dataTransfer.files]) {
      const k = f.name + "|" + f.size;
      if (!seen.has(k)) { seen.add(k); dt.items.add(f); }
    }
    input.files = dt.files; show();
  });
}

// file or page URL
const setSrc = () => {
  const url = $("#form [name=src]:checked").value === "url";
  $("#recDrop").hidden = url; $("#urlBox").hidden = !url;
  $("#recDrop input").required = !url; $("#urlBox input").required = url;
};
document.querySelectorAll("#form [name=src]").forEach(r => r.addEventListener("change", setSrc));

$("#recDrop input").addEventListener("change", e => {
  const name = $("#form [name=name]");
  const f = e.target.files[0];
  if (f && !name.value) name.value = f.name.replace(/\.[^.]+$/, "");
});

// summary style = UI skin. The choice dresses the Studio at once and is remembered for the next lecture.
const SKIN = { notebook: "nb", tech: "bp", code: "tm" };
let styleClick = null;   // where the last click was, so the new skin irises in from there
const storedStyle = () => { try { return localStorage.getItem("studio-style"); } catch { return null; } };
function applySkin(style, animate) {
  const skin = SKIN[style] || "nb", root = document.documentElement;
  if (root.dataset.skin === skin) return;
  const go = () => { root.dataset.skin = skin; };
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!animate || still || !document.startViewTransition) return go();
  const { x, y } = styleClick || { x: innerWidth / 2, y: innerHeight / 3 };
  const r = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  document.startViewTransition(go).ready.then(() => root.animate(
    { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${r}px at ${x}px ${y}px)`] },
    { duration: 650, easing: "cubic-bezier(.65,0,.35,1)", pseudoElement: "::view-transition-new(root)" })).catch(() => {});
}
function setStyle(style, animate) {
  const r = document.querySelector(`#form [name=style][value="${style}"]`) || document.querySelector("#form [name=style]");
  r.checked = true;
  applySkin(r.value, animate);
}
document.querySelectorAll("#styles label").forEach(l => l.addEventListener("pointerdown", e => { styleClick = { x: e.clientX, y: e.clientY }; }));
document.querySelectorAll("#form [name=style]").forEach(r => r.addEventListener("change", () => {
  try { localStorage.setItem("studio-style", r.value); } catch { /* per-viewer convenience only */ }
  applySkin(r.value, true);
  styleClick = null;
}));
setStyle(storedStyle() || "notebook", false);

// writer notes: a chip adds its phrase to the text (or takes it out again); the chip shows whether it is in
const notesTa = $("#notes");
const noteRe = t => new RegExp("(^|\\s)" + t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "(?:\\.(?=\\s|$)|$)");
const chipText = c => T("+ " + c.dataset.note).replace(/^\+ /, "");   // the phrase in the UI language
const syncChips = () => document.querySelectorAll(".sugg .chip").forEach(c =>
  c.classList.toggle("on", noteRe(chipText(c)).test(notesTa.value)));
document.querySelectorAll(".sugg .chip").forEach(c => c.addEventListener("click", () => {
  const t = chipText(c), re = noteRe(t), v = notesTa.value;
  notesTa.value = re.test(v) ? v.replace(re, "$1").replace(/\s{2,}/g, " ").trim()
    : (v.trim() ? v.trim().replace(/([^.!?])$/, "$1.") + " " : "") + t + ".";
  syncChips();
}));
notesTa.addEventListener("input", syncChips);

$("#form").addEventListener("submit", e => {
  e.preventDefault();
  if (uploading) return;
  const form = e.target, fd = new FormData(form);
  fd.delete("slides");
  for (const f of $("#slidesDrop input").files) if (f.size) fd.append("slides", f);
  if (fd.get("src") === "url") fd.delete("recording"); else fd.delete("url");
  fd.delete("src");
  const xhr = new XMLHttpRequest();
  const prog = $("#upProg"), msg = $("#upMsg");
  uploading = true; $("#submit").disabled = true; prog.hidden = false; prog.value = 0;
  msg.className = "msg"; msg.textContent = T("מעלה…");
  xhr.upload.onprogress = ev => { if (ev.lengthComputable) prog.value = ev.loaded / ev.total * 100; };
  xhr.onload = () => {
    uploading = false; $("#submit").disabled = false; prog.hidden = true;
    if (xhr.status < 300) {
      msg.textContent = T("הועלה. אפשר להעלות עוד אחת.");
      const course = form.course.value;
      const style = fd.get("style");
      form.reset(); form.course.value = course; setStyle(style, false); setSrc(); syncChips();
      document.querySelectorAll(".drop").forEach(d => { d.classList.remove("has"); $(".hint", d).textContent = ""; });
      refresh();
    } else {
      msg.className = "msg err"; msg.textContent = T("ההעלאה נכשלה: ") + errText(xhr.responseText);
    }
  };
  xhr.onerror = () => {
    uploading = false; $("#submit").disabled = false; prog.hidden = true;
    msg.className = "msg err"; msg.textContent = T("ההעלאה נכשלה: אין חיבור לשרת");
  };
  xhr.open("POST", "/api/lectures");
  xhr.send(fd);
});

// ---------- settings ----------
$("#settingsBtn").addEventListener("click", () => {
  const f = $("#settingsForm"), s = state?.settings || {};
  f.results_dir.value = s.results_dir || "";
  f.model.value = s.model || "sonnet";
  f.summary_timeout_min.value = s.summary_timeout_min || 30;
  f.delete_original.checked = !!s.delete_original;
  f.cookies_browser.value = s.cookies_browser || "studio";
  f.colab_notebook_url.value = state?.colab?.notebook_set ? s.colab_notebook_url : "";
  $("#settings").showModal();
});
$("#chromeLoginBtn").addEventListener("click", async () => {
  const last = (state?.lectures || []).find((l) => l.url)?.url || "";
  const url = prompt(T("הדבק קישור להקלטה באתר האוניברסיטה. ייפתח חלון Chrome של הסטודיו: התחבר בו ואז אפשר לסגור אותו."), last);
  if (!url) return;
  try {
    await api("/api/chrome-login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url }) });
  } catch (e) { alert(e.message || e); }
});
$("#quitBtn").addEventListener("click", async () => {
  if (!confirm(T("לכבות את הסטודיו? עבודות שרצות יופסקו."))) return;
  await fetch("/api/quit", { method: "POST" }).catch(() => {});
  document.body.innerHTML = `<p style="padding:2rem;font-family:sans-serif">${T("הסטודיו כבוי. אפשר לסגור את החלון.")}</p>`;
});
$("#settings").addEventListener("close", async () => {
  if ($("#settings").returnValue !== "save") return;
  const f = $("#settingsForm");
  await api("/api/settings", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      results_dir: f.results_dir.value, model: f.model.value,
      summary_timeout_min: Number(f.summary_timeout_min.value), delete_original: f.delete_original.checked,
      cookies_browser: f.cookies_browser.value,
      colab_notebook_url: f.colab_notebook_url.value.trim(),
    }),
  });
  refresh();
});

// ---------- colab box ----------
$("#copyBtn").addEventListener("click", async () => {
  await navigator.clipboard.writeText(state.colab.code);
  $("#copyBtn").textContent = T("הועתק ✓");
  setTimeout(() => ($("#copyBtn").textContent = T("העתק קוד")), 1500);
});
$("#tunnelRestart").addEventListener("click", () => api("/api/colab/restart", { method: "POST" }).then(refresh));

function renderColab(c) {
  $("#colabBox").hidden = !c.needed;
  if (!c.needed) return;
  // The link opens the notebook from the public GitHub repo (or the user's Drive copy, Settings). If the repo is private
  // Colab answers 404: the box below offers the same notebook from this studio (/colab/studio_worker.ipynb) to upload once.
  $("#colabLink").href = c.notebook;
  $("#colabLink").textContent = T("פתח את המחברת ב-Colab");
  $("#pairCode").textContent = c.code || (c.error ? "—" : T("מכין מנהרה…"));
  $("#copyBtn").disabled = !c.code;
  $("#colabErr").textContent = c.error || "";
}

// ---------- job cards ----------
function renderList(lectures) {
  const list = $("#list");
  if (!lectures.length) { list.innerHTML = `<p class="empty">${T("עדיין אין הרצאות. העלה הקלטה למעלה.")}</p>`; return; }
  const keep = new Map([...list.querySelectorAll(".job")].map(el => [el.dataset.id, el]));
  const frag = document.createDocumentFragment();
  for (const j of lectures) {
    let el = keep.get(j.id);
    if (!el) { el = $("#cardT").content.firstElementChild.cloneNode(true); applyLang(el); }
    el.dataset.id = j.id;
    fillCard(el, j);
    frag.appendChild(el);
  }
  list.replaceChildren(frag);
}

function fillCard(el, j) {
  const st0 = STAGE[j.stage] || { t: j.stage, cls: "", step: 0 }, st = { ...st0, t: T(st0.t) };
  $(".course", el).textContent = j.course + (j.lang === "en" ? " · " + T("הרצאה באנגלית") : "")
    + (j.summary_lang === "en" ? " · " + T("סיכום באנגלית") : "")
    + (j.style && j.style !== "notebook" ? " · " + T(j.style === "tech" ? "סגנון טכני" : "סגנון קידוד") : "");
  $("h3", el).textContent = j.name;
  const notes = $(".notes-line", el);
  notes.hidden = !j.notes; notes.textContent = j.notes ? T("הערות לכתיבה: ") + j.notes : "";
  const badge = $(".badge", el);
  badge.textContent = st.t + (j.stage === "transcribing" || j.stage === "queued" || j.stage === "waiting"
    ? (j.engine === "colab" ? " · Colab" : " · " + T("מקומי")) : "");
  badge.className = "badge " + st.cls;

  const failAt = j.stage === "error" ? (FAIL_STEP[j.failed_stage] ?? 0) : -1;
  [...$(".steps", el).children].forEach((li, i) => {
    li.className = failAt >= 0 ? (i < failAt ? "done" : i === failAt ? "fail" : "")
      : (i < st.step ? "done" : i === st.step ? (j.stage === "done" ? "done" : "now") : "");
  });

  const bar = $(".bar", el), running = st.cls === "run";
  bar.classList.toggle("hide", !running);
  $(".bar span", el).style.width = (j.progress || 0) + "%";

  $(".detail", el).textContent = detail(j);
  const err = $(".error", el);
  err.hidden = j.stage !== "error"; err.textContent = j.error || "";
  const rep = $(".report", el);
  const repText = j.stage === "done" ? [j.report, [...(j.warnings || []).map(TS), ...(j.extras_errors || []).map(e => T("לא הוכן ") + TS(e))]
    .map(w => "⚠ " + w).join("\n")]
    .filter(Boolean).join("\n\n") : "";
  rep.hidden = !repText; rep.textContent = repText;

  const a = $(".job-a", el);
  const sig = [LANG, j.stage, j.files.pdf, j.files.transcript, j.engine, ...EXTRAS.map(([k]) => j.files[k])].join("|");
  if (a.dataset.sig === sig) return;
  a.dataset.sig = sig;
  a.replaceChildren();
  if (j.files.pdf) a.append(link(T("פתח סיכום (PDF)"), j.files.pdf));
  for (const [k, t] of EXTRAS) if (j.files[k]) a.append(link(T(t), j.files[k]));
  if (j.files.transcript) a.append(link(T("תמליל"), j.files.transcript, true));
  if (j.files.slides) a.append(link(T("מצגת"), j.files.slides, true));
  if (j.stage === "error") {
    a.append(btn(T("נסה שוב"), () => post(`/api/lectures/${j.id}/retry`)));
    if (!j.files.transcript) {
      const other = j.engine === "colab" ? "local" : "colab";
      a.append(btn(T(other === "local" ? "נסה במחשב" : "נסה ב-Colab"), () => post(`/api/lectures/${j.id}/retry?engine=${other}`), "ghost"));
    }
  }
  if (j.stage === "done") {
    for (const [k, t] of EXTRAS) if (!j.files[k] && j.files.html) a.append(btn("+ " + T(t), () => post(`/api/lectures/${j.id}/extras?kind=${k}`), "ghost"));
    a.append(btn(T("סכם מחדש"), () => post(`/api/lectures/${j.id}/resummarize`), "ghost"));
  }
  a.append(btn(T("מחק"), () => {
    if (confirm(LANG === "en" ? `Delete "${j.name}" and all its files?` : `למחוק את "${j.name}" וכל הקבצים שלה?`)) api(`/api/lectures/${j.id}`, { method: "DELETE" }).then(refresh);
  }, "ghost danger"));
}

function detail(j) {
  const dur = j.duration ? ` · ${Math.round(j.duration / 60)} ${LANG === "en" ? "min recording" : "דק' הקלטה"}` : "";
  switch (j.stage) {
    case "downloading": return `${j.progress || 0}% · ${j.url}`;
    case "fetch": return j.url;
    case "transcribing": return `${j.note ? j.note + " · " : ""}${j.progress || 0}%${dur}${j.started ? " · " + elapsed(j.started) : ""}`;
    case "extras": return `${TS(j.activity) || ""}`;
    case "summarizing": return `${TS(j.activity) || ""}${j.started ? " · " + elapsed(j.started) : ""}`;
    case "waiting": return j.note || T("פתח את מחברת Colab (בתיבה הצהובה למעלה)");
    case "queued": return T("ממתין שהתמלול הקודם יסתיים") + dur;
    case "done": return [dur.slice(3), usage(j.usage, j.seconds)].filter(Boolean).join(" · ");
    default: return "";
  }
}

// ---------- helpers ----------
const kTok = n => n >= 1e6 ? (n / 1e6).toFixed(1) + "M" : Math.round(n / 1e3) + "K";
const usage = (u, sec) => !u ? "" : LANG === "en"
  ? `Model: ${kTok(u.input + u.cached)} tokens in · ${kTok(u.output)} out · ${u.calls || 1} calls${sec ? " · " + (sec < 90 ? sec + " s" : Math.round(sec / 60) + " min") : ""}`
  : `סיכום: ${kTok(u.input + u.cached)} טוקנים נכנסים · ${kTok(u.output)} יוצאים · ${u.calls || 1} קריאות${sec ? " · " + (sec < 90 ? sec + " שנ'" : Math.round(sec / 60) + " דק'") : ""}`;
const qaText = qa => {
  if (!qa || !qa.length) return "";
  return "בקרת איכות:\n" + qa.map(r => {
    const head = (r.verdicts ? `בקרת איורים (סבב ${String(r.round).split(' ')[1]}): ` : `סבב ${r.round}: `) + (r.ok ? "תקין" : r.ok === false ? `${r.applied}/${r.edits} תיקונים הוחלו` : "דולג");
    return [head, ...(r.issues || []).map(i => "  • " + i)].join("\n");
  }).join("\n");
};
const link = (t, path, ghost) => Object.assign(document.createElement("a"),
  { textContent: t, href: "/files/" + path.split("/").map(encodeURIComponent).join("/"), target: "_blank", className: "btn" + (ghost ? " ghost" : "") });
const btn = (t, fn, cls = "") => {
  const b = Object.assign(document.createElement("button"), { textContent: t, type: "button", className: "small " + cls });
  b.addEventListener("click", fn); return b;
};
const post = url => api(url, { method: "POST" }).then(refresh);
const api = (url, opt) => fetch(url, opt).then(r => r.ok ? r.json() : Promise.reject(r));
const fmtSize = b => b > 1e9 ? (b / 1e9).toFixed(1) + " GB" : (b / 1e6).toFixed(1) + " MB";
const elapsed = t => { const s = Math.max(0, Date.now() / 1000 - t);
  return LANG === "en" ? (s < 60 ? `${s | 0} s` : `${(s / 60) | 0} min`) : (s < 60 ? `${s | 0} שנ'` : `${(s / 60) | 0} דק'`); };
const errText = t => { try { return JSON.parse(t).detail; } catch { return t.slice(0, 200); } };

// first local transcription downloads the models: say so while "on this computer" is chosen
function renderModelNote() {
  const el = $("#modelNote"), m = state?.local_models;
  const local = document.querySelector('input[name="engine"]:checked')?.value === "local";
  const missing = m && (!m.detect || (!m.he && !m.en));
  el.hidden = !(local && missing);
  el.textContent = LANG === "en"
    ? "The first transcription on this computer downloads the transcription models once (up to about 1.8GB). With Colab nothing is downloaded to the computer."
    : "תמלול ראשון במחשב יוריד את מודלי התמלול פעם אחת (עד כ-1.8GB). ב-Colab לא יורד שום דבר למחשב.";
}
document.addEventListener("change", e => { if (e.target.name === "engine") renderModelNote(); });

async function refresh() {
  try {
    state = await api("/api/state");
  } catch { return; }
  $("#courses").replaceChildren(...state.courses.map(c => Object.assign(document.createElement("option"), { value: c })));
  renderColab(state.colab);
  renderModelNote();
  renderList(state.lectures);
}
// UI language: Hebrew / English (per viewer, remembered in this browser)
const langBtn = $("#langBtn");
const showLang = () => { langBtn.textContent = LANG === "en" ? "עב" : "EN"; };
langBtn.addEventListener("click", () => {
  setLang(LANG === "en" ? "he" : "en"); showLang();
  document.querySelectorAll(".job-a").forEach(a => delete a.dataset.sig);  // rebuild card buttons in the new language
  refresh();
});
if (LANG === "en") setLang("en");
showLang();

refresh();
setInterval(refresh, 2000);
