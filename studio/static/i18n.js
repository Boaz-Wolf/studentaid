"use strict";
// Studio UI language. Hebrew is the source text (in index.html and app.js); EN maps it to English.
// applyLang() swaps every Hebrew text node and attribute on the page; T() translates strings made in code.
const EN = {
  // header
  "הקלטה + מצגת → תמליל → סיכום מעוצב": "Recording + slides → transcript → designed summary",
  "הגדרות": "Settings",
  // upload form
  "הרצאה חדשה": "New lecture",
  "קורס": "Course", "למשל: ביורוקחות": "e.g. Biopharmaceutics",
  "שם ההרצאה": "Lecture name", "למשל: שיעור 5": "e.g. Lecture 5",
  "מקור ההקלטה": "Recording source", "קובץ": "File", "קישור לדף הסרטון": "Link to the video page",
  "הקלטה": "Recording", "גרור לכאן או לחץ לבחירה (mp4, m4a, mp3…)": "Drop here or click to choose (mp4, m4a, mp3…)",
  "קישור": "Link",
  "האודיו יורד אוטומטית. בדפים שדורשים התחברות משתמשים בעוגיות של הדפדפן (בהגדרות).":
    "The audio is downloaded automatically. Pages that need a login use the browser's cookies (in Settings).",
  "מצגת": "Slides",
  "(לא חובה; אפשר לבחור כמה קבצים, הם יאוחדו לפי הסדר)": "(optional; you can pick several files, they are merged in order)",
  "PDF של המצגת. המונחים והנוסחאות יילקחו ממנה": "The slides as PDF. Terms and formulas are taken from them",
  "בחר סגנון": "Pick a style",
  "מילולי": "Verbal", "מסביר כמו חבר טוב לפני מבחן": "Explains like a good friend before an exam",
  "סבלני": "Patient", "צבעוני": "Colorful", "אוהב דוגמאות": "Loves examples",
  "טכני": "Technical", "חושב בשרטוטים ובנוסחאות": "Thinks in drawings and formulas",
  "מדויק": "Precise", "גרף לכל דבר": "A graph for everything", "תכל׳ס": "To the point",
  "קידוד": "Code", "חי במצב לילה ומדבר בקוד": "Lives in night mode and talks in code",
  "מונו": "Mono", "כהה": "Dark", "קיצורי דרך": "Shortcuts",
  "קינטיקה": "Kinetics",
  "הסגנון חל על הסיכום, על התוצרים הנוספים ועל הסטודיו עצמו. נוסחאות נכתבות ב-LaTeX בכל הסגנונות.":
    "The style applies to the summary, the extra outputs and the Studio itself. Formulas are written in LaTeX in every style.",
  "סגנון טכני": "technical style", "סגנון קידוד": "code style",
  "מה להכין?": "What to make?",
  "סיכום": "Summary", "השקפים עם מה שנאמר": "The slides with what was said",
  "מילון מושגים": "Glossary", "כל המונחים במקום אחד (PDF)": "All the terms in one place (PDF)",
  "מבחן אינטראקטיבי": "Interactive quiz", "10 שאלות עם משוב": "10 questions with feedback",
  "כרטיסיות": "Flashcards", "חזרה מהירה": "Quick review",
  "התוצרים הנוספים נבנים מהסיכום המוכן, בקריאה קצרה לכל אחד.": "The extra outputs are built from the finished summary, one short call each.",
  "שפת התוצרים": "Output language", "כמו ההרצאה": "Same as the lecture", "עברית": "Hebrew", "English": "English",
  "הערות לכתיבה": "Writer notes", "(לא חובה; מה להדגיש בסיכום)": "(optional; what to stress in the summary)",
  "למשל: להתמקד בחישובים, המבחן פתוח": "e.g. focus on the calculations, open-book exam",
  "הצעות": "Suggestions",
  "+ דגשים למבחן": "+ Exam focus", "+ יותר דוגמאות": "+ More examples", "+ קצר וממוקד": "+ Short and focused",
  "+ מונחים באנגלית": "+ English terms",
  "איפה לתמלל?": "Where to transcribe?",
  "במחשב": "On this computer",
  "אוטומטי לגמרי. בערך שליש מאורך ההקלטה, והמחשב עמוס בזמן הזה.":
    "Fully automatic. About a third of the recording's length, and the computer is busy meanwhile.",
  "ב-Colab (GPU חינמי)": "In Colab (free GPU)",
  "כ-2 דקות להרצאה. צריך לפתוח מחברת, לבחור GPU וללחוץ הרצה.": "About 2 minutes per lecture. You open a notebook, pick a GPU and press run.",
  "העלה והתחל": "Upload and start",
  // colab box
  "Colab ממתין לך": "Colab is waiting for you",
  "המחברת לא נפתחת (Not Found)? העלה אותה פעם אחת מכאן": "Notebook doesn't open (Not Found)? Upload it once from here",
  "הורד את המחברת": "Download the notebook",
  "פתח את": "Open",
  ", היכנס עם חשבון Google, ואז File →": ", sign in with a Google account, then File →",
  "ובחר את הקובץ. המחברת נשמרת ב-Drive שלך, בתיקייה": "and choose the file. The notebook is saved in your Drive, in the folder",
  "העתק את כתובת המחברת משורת הכתובת (": "Copy the notebook's address from the address bar (",
  "), והדבק אותה ב": "), and paste it in",
  'כאן, בשדה "קישור למחברת Colab". מעכשיו הקישור למטה יפתח אותה ישירות.':
    'here, in the "Colab notebook link" field. From now on the link below opens it directly.',
  "בכל פעם:": "Each time:",
  "פתח את המחברת ב-Colab": "Open the notebook in Colab",
  "פתח את Colab (File → Open notebook → studio_worker)": "Open Colab (File → Open notebook → studio_worker)",
  ", ואז": ", then",
  "העתק את קוד הצימוד והדבק אותו בשדה": "Copy the pairing code and paste it into the",
  "במחברת.": "field in the notebook.",
  ". המחברת תמשוך את ההקלטות מכאן ותחזיר תמלילים.": ". The notebook pulls the recordings from here and sends back transcripts.",
  "מכין מנהרה…": "Preparing a tunnel…", "העתק קוד": "Copy code", "הועתק ✓": "Copied ✓", "מנהרה חדשה": "New tunnel",
  // list + card
  "ההרצאות שלי": "My lectures",
  "עדיין אין הרצאות. העלה הקלטה למעלה.": "No lectures yet. Upload a recording above.",
  "הורדה והכנה": "Download & prep", "תמלול": "Transcription", "מוכן": "Ready",
  "מעלה…": "Uploading…", "בתור להורדה": "Queued for download", "מוריד מהקישור": "Downloading from the link",
  "בתור להכנה": "Queued for prep", "מכין אודיו": "Preparing audio", "בתור לתמלול": "Queued for transcription",
  "ממתין ל-Colab": "Waiting for Colab", "מתמלל": "Transcribing", "בתור לסיכום": "Queued for summary",
  "כותב סיכום": "Writing summary", "בתור לתוצרים": "Queued for outputs", "מכין תוצרים": "Making outputs", "נכשל": "Failed",
  "מבחן": "Quiz", "פתח סיכום (PDF)": "Open summary (PDF)", "תמליל": "Transcript",
  "נסה שוב": "Retry", "נסה במחשב": "Try on this computer", "נסה ב-Colab": "Try in Colab", "סכם מחדש": "Summarize again",
  "מחק": "Delete", "מקומי": "local", "הרצאה באנגלית": "English lecture", "סיכום באנגלית": "English summary",
  "הערות לכתיבה: ": "Writer notes: ", "לא הוכן ": "Not made: ",
  "פתח את מחברת Colab (בתיבה הצהובה למעלה)": "Open the Colab notebook (in the yellow box above)",
  "ממתין שהתמלול הקודם יסתיים": "Waiting for the previous transcription to finish",
  "הועלה. אפשר להעלות עוד אחת.": "Uploaded. You can upload another one.",
  "ההעלאה נכשלה: ": "Upload failed: ", "ההעלאה נכשלה: אין חיבור לשרת": "Upload failed: no connection to the server",
  // activities reported by the server while summarizing
  "כותב את הסיכום": "Writing the summary", "מרנדר PDF": "Rendering the PDF", "מתקן איורים לפי הבקרה": "Fixing figures after review",
  "מתקן לפי הבקרה": "Applying review fixes", "מכין מילון מושגים": "Making the glossary", "מכין כרטיסיות": "Making flashcards",
  "מכין מבחן": "Making the quiz", "מאזן את אורך התשובות במבחן": "Balancing the quiz answer lengths",
  // settings
  "תיקיית התוצרים": "Output folder", "מודל לסיכום": "Summary model",
  "Sonnet (מומלץ)": "Sonnet (recommended)", "Haiku (זול, איכות נמוכה יותר)": "Haiku (cheap, lower quality)",
  "Opus (הכי טוב, צריכה גבוהה)": "Opus (best, high usage)",
  "זמן מקסימלי לסיכום (דקות)": "Summary time limit (minutes)",
  "קישור למחברת Colab (מההתקנה החד-פעמית)": "Colab notebook link (from the one-time setup)",
  "התחברות לדפי הקלטות (עוגיות מהדפדפן)": "Login for recording pages (browser cookies)",
  "בלי (רק דפים ציבוריים)": "None (public pages only)",
  "Chrome של הסטודיו (מומלץ)": "Studio's own Chrome (recommended)",
  "התחבר לאתר ההקלטות (פעם אחת)": "Sign in to the recordings site (once)",
  "הדבק קישור להקלטה באתר האוניברסיטה. ייפתח חלון Chrome של הסטודיו: התחבר בו ואז אפשר לסגור אותו.": "Paste a recording link from the university site. The studio's Chrome window will open: sign in there, then you can close it.",
  "למחוק את הווידאו המקורי אחרי התמלול (נשמר אודיו דחוס)": "Delete the original video after transcription (compressed audio is kept)",
  "כבה את הסטודיו": "Quit the studio", "לכבות את הסטודיו? עבודות שרצות יופסקו.": "Quit the studio? Running jobs will stop.",
  "הסטודיו כבוי. אפשר לסגור את החלון.": "The studio has stopped. You can close this window.",
  "שמור": "Save", "ביטול": "Cancel",
};

let LANG = "he";
try { LANG = localStorage.getItem("studio-lang") === "en" ? "en" : "he"; } catch { /* storage blocked: Hebrew */ }

const T = s => (LANG === "en" && EN[s] !== undefined ? EN[s] : s);

// regex-shaped server texts (rounds, counts)
function TS(s) {
  if (LANG !== "en" || !s) return s;
  if (EN[s] !== undefined) return EN[s];
  return s
    .replace(/^בקרת איורים \(סבב (\d+)\)$/, "Figure review (round $1)")
    .replace(/^בקרת איכות \(סבב (\d+)\)$/, "Quality check (round $1)")
    .replace(/^(\d+) עמודים — יותר מהטווח הרגיל \(3–7\)$/, "$1 pages — more than the usual range (3–7)")
    .replace(/^העמוד האחרון כמעט ריק \((\d+) תווים\)$/, "The last page is nearly empty ($1 characters)")
    .replace(/^(מילון מושגים|כרטיסיות|מבחן): /, (_, k) => EN[k] + ": ");
}

const HEB = /[֐-׿]/;
const ORIG = new WeakMap();      // text node → its Hebrew source
const ATTRS = ["placeholder", "aria-label", "title", "data-empty"];

function applyLang(root = document.body) {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (n.parentElement?.closest("[data-noi18n]")) continue;
    let src = ORIG.get(n);
    if (src === undefined) {
      if (!HEB.test(n.nodeValue)) continue;
      src = n.nodeValue; ORIG.set(n, src);
    }
    const key = src.trim();
    const out = T(key);
    n.nodeValue = out === key ? src : src.replace(key, out);
  }
  for (const el of root.querySelectorAll(ATTRS.map(a => `[${a}]`).join(","))) {
    for (const a of ATTRS) {
      if (!el.hasAttribute(a)) continue;
      const k = "i18n" + a.replace(/-./g, m => m[1].toUpperCase());
      if (el.dataset[k] === undefined) {
        if (!HEB.test(el.getAttribute(a))) continue;
        el.dataset[k] = el.getAttribute(a);
      }
      el.setAttribute(a, T(el.dataset[k]));
    }
  }
}

function setLang(l) {
  LANG = l;
  try { localStorage.setItem("studio-lang", l); } catch { /* per-viewer convenience only */ }
  document.documentElement.lang = l;
  document.documentElement.dir = l === "en" ? "ltr" : "rtl";
  applyLang();
}
