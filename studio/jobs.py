"""Lecture jobs: one folder per lecture, state in <results>/<course>/<lecture>/job.json.

Stages:
    [fetch -> downloading ->]  (lecture given as a page URL instead of a file)
    uploaded -> preparing -> queued (local) | waiting (colab) -> transcribing
             -> transcribed -> summarizing -> [make_extras -> extras ->] done
    (extras: glossary / flashcards / quiz built from the finished summary, see extras.py)
    any stage can end in "error"; retry() resumes from the files that exist.

Worker threads run the steps one job at a time each:
download (yt-dlp, scripts/fetch_video.py), prep (ffmpeg compress), local transcription, summary (claude -p).
Colab transcription is pulled by the notebook through the /worker API (see colab_bridge.py).
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from . import chrome_login, settings

sys.path.insert(0, str(settings.REPO / "scripts"))
from prep_audio import ENC  # noqa: E402  (same Opus 16 kbps encoding as the Drive flow)

SUMMARY_WORD = {"he": "סיכום", "en": "Summary"}
ACTIVE = {"downloading", "preparing", "transcribing", "summarizing", "extras"}


class Cancelled(Exception):
    pass
LEASE_SEC = 600  # a Colab job with no progress for this long goes back to "waiting"


IS_WIN = sys.platform == "win32"
# Places where installers put CLI tools without always adding them to PATH.
EXTRA_DIRS = [Path.home() / ".local/bin", Path("/opt/homebrew/bin"), Path("/usr/local/bin")]
if IS_WIN:
    _la = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    EXTRA_DIRS = [Path.home() / ".local/bin", _la / "Microsoft/WinGet/Links", _la / "Programs/claude",
                  Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "cloudflared",
                  Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "cloudflared",
                  Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "ffmpeg/bin"]


def claude_exe() -> str:
    """The `claude` executable. On Windows an npm install only puts a claude.CMD shim on PATH, and running that goes through
    cmd.exe, which rejects command lines over 8191 characters (the summary's system prompt is ~18k): use the real claude.exe."""
    found = Path(tool("claude"))
    if IS_WIN and found.suffix.lower() in (".cmd", ".bat"):
        exe = found.parent / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
        if exe.exists():
            return str(exe)
    return str(found)


def tool(name: str) -> str:
    """Resolve a CLI tool, also looking where installers often put it (~/.local/bin, Homebrew, WinGet)."""
    found = shutil.which(name)
    for d in EXTRA_DIRS:
        found = found or shutil.which(name, path=str(d))
    if not found:
        raise RuntimeError(f"{name} not found on PATH")
    return found


def with_path(*dirs) -> str:
    """PATH value with the given dirs in front (os.pathsep: ':' on Mac, ';' on Windows)."""
    return os.pathsep.join([str(d) for d in dirs] + [os.environ.get("PATH", "")])


def popen_kwargs() -> dict:
    """Common Popen options: UTF-8 text, and a process group of its own so the whole tree can be stopped."""
    kw = {"text": True, "encoding": "utf-8", "errors": "replace"}
    if IS_WIN:
        kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    else:
        kw["start_new_session"] = True
    return kw


def safe_name(s: str) -> str:
    s = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", s).strip().strip(".")
    return re.sub(r"\s+", " ", s)[:120] or "lecture"


class Job:
    def __init__(self, folder: Path, data: dict):
        self.folder = folder
        self.d = data
        self.proc: subprocess.Popen | None = None

    # ---- files ----
    @property
    def id(self) -> str: return self.d["id"]
    @property
    def name(self) -> str: return self.d["name"]
    @property
    def audio(self) -> Path: return self.folder / "audio.ogg"
    @property
    def transcript(self) -> Path: return self.folder / f"{self.name}.txt"
    @property
    def out_lang(self) -> str:
        """Language of the summary and the extras: chosen at upload, or "auto" = the lecture's language.
        Jobs from before the choice existed have no out_lang and stay Hebrew."""
        o = self.d.get("out_lang")
        if o in ("he", "en"):
            return o
        return (self.d.get("lang") or "he") if o == "auto" else "he"
    @property
    def style(self) -> str:
        """Summary style (styles.STYLES), chosen at upload. Jobs from before styles existed are notebook."""
        from .styles import valid
        return valid(self.d.get("style"))
    @property
    def pdf(self) -> Path: return self.folder / f"{self.name} - {SUMMARY_WORD[self.out_lang]}.pdf"
    @property
    def html(self) -> Path: return self.folder / f"{self.name} - {SUMMARY_WORD[self.out_lang]}.html"
    @property
    def slides(self) -> Path | None:
        s = self.d.get("slides")
        return self.folder / s if s else None
    @property
    def source(self) -> Path | None:
        s = self.d.get("source")
        return self.folder / s if s else None

    def save(self) -> None:
        tmp = self.folder / "job.json.tmp"
        tmp.write_text(json.dumps(self.d, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.folder / "job.json")

    def set(self, **kw) -> None:
        self.d.update(kw, updated=time.time())
        self.save()

    def fail(self, msg: str) -> None:
        self.set(stage="error", error=msg[-1500:], failed_stage=self.d.get("stage"))

    def public(self) -> dict:
        from .extras import KINDS, path as extra_path
        rel = lambda p: str(p.relative_to(settings.results_dir())) if p and p.exists() else None
        return {**self.d, "summary_lang": self.out_lang, "style": self.style, "files": {
            "pdf": rel(self.pdf), "html": rel(self.html), "transcript": rel(self.transcript),
            "slides": rel(self.slides) if self.slides else None,
            **{k: rel(extra_path(self, k)) for k in KINDS},
        }}


class Store:
    def __init__(self):
        self.lock = threading.RLock()
        self.jobs: dict[str, Job] = {}
        self.wake = threading.Event()
        self.reload()

    # ---- persistence ----
    def reload(self) -> None:
        root = settings.results_dir()
        with self.lock:
            self.jobs.clear()
            for f in root.glob("*/*/job.json"):
                try:
                    j = Job(f.parent, json.loads(f.read_text(encoding="utf-8")))
                except (json.JSONDecodeError, KeyError):
                    continue
                if j.d.get("stage") in ACTIVE:  # server stopped mid-step
                    if j.d.get("engine") == "colab" and j.d["stage"] == "transcribing":
                        j.set(stage="waiting", progress=0)
                    else:
                        j.fail("השרת הופעל מחדש באמצע השלב. לחץ 'נסה שוב'.")
                self.jobs[j.id] = j

    def courses(self) -> list[str]:
        root = settings.results_dir()
        return sorted(p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))

    def list(self) -> list[dict]:
        with self.lock:
            return [j.public() for j in sorted(self.jobs.values(), key=lambda j: -j.d["created"])]

    def get(self, jid: str) -> Job:
        with self.lock:
            if jid not in self.jobs:
                raise KeyError(jid)
            return self.jobs[jid]

    def create(self, course: str, name: str, engine: str) -> Job:
        course, name = safe_name(course), safe_name(name)
        folder = settings.results_dir() / course / name
        n = 2
        while folder.exists():
            folder = settings.results_dir() / course / f"{name} ({n})"
            n += 1
        folder.mkdir(parents=True)
        now = time.time()
        j = Job(folder, {"id": uuid.uuid4().hex[:10], "course": course, "name": folder.name,
                         "engine": engine, "stage": "new", "progress": 0, "created": now, "updated": now})
        j.save()
        with self.lock:
            self.jobs[j.id] = j
        return j

    def start(self, j: Job) -> None:
        j.set(stage="fetch" if j.d.get("url") and not j.d.get("source") else "uploaded")
        self.wake.set()

    def delete(self, jid: str) -> None:
        with self.lock:
            j = self.jobs.pop(jid)
        if j.proc and j.proc.poll() is None:
            kill(j.proc)
        shutil.rmtree(j.folder, ignore_errors=True)

    def retry(self, jid: str, engine: str | None = None) -> None:
        j = self.get(jid)
        if j.d["stage"] in ACTIVE:
            return
        if engine in ("local", "colab"):
            j.d["engine"] = engine
        if j.pdf.exists():
            stage = "make_extras" if j.d.get("extras_todo") else "done"   # finish the outputs still missing
        elif j.transcript.exists():
            stage = "transcribed"
        elif j.audio.exists():
            stage = "waiting" if j.d["engine"] == "colab" else "queued"
        elif j.source and j.source.exists():
            stage = "uploaded"
        elif j.d.get("url"):
            stage = "fetch"
        else:
            j.set(stage="error", error="קובץ ההקלטה חסר. מחק והעלה מחדש.")
            return
        j.set(stage=stage, error=None, progress=0)
        self.wake.set()

    def resummarize(self, jid: str) -> None:
        j = self.get(jid)
        if j.d["stage"] in ACTIVE or not j.transcript.exists():
            return
        j.set(stage="transcribed", error=None, progress=0)
        self.wake.set()

    def add_extras(self, jid: str, kinds: "list[str]") -> None:
        """Build more outputs for a finished lecture (from its summary)."""
        j = self.get(jid)
        if j.d["stage"] != "done" or not j.html.exists():
            return
        j.d["outputs"] = sorted(set(j.d.get("outputs") or ["summary"]) | set(kinds))
        j.set(stage="make_extras", extras_todo=kinds, error=None, progress=0)
        self.wake.set()

    def next_in(self, stage: str, engine: str | None = None) -> Job | None:
        with self.lock:
            c = [j for j in self.jobs.values() if j.d["stage"] == stage and (engine is None or j.d["engine"] == engine)]
            return min(c, key=lambda j: j.d["created"]) if c else None

    def has_colab_work(self) -> bool:
        with self.lock:
            return any(j.d["engine"] == "colab" and j.d["stage"] in ("waiting", "transcribing") for j in self.jobs.values())

    # ---- worker threads ----
    def run_workers(self) -> None:
        from . import extras, summarize, transcribe_local
        steps = [("fetch", None, self._fetch), ("uploaded", None, self._prep), ("queued", "local", transcribe_local.run),
                 ("transcribed", None, summarize.run), ("make_extras", None, extras.run)]
        for stage, engine, fn in steps:
            threading.Thread(target=self._loop, args=(stage, engine, fn), daemon=True).start()
        threading.Thread(target=self._lease_loop, daemon=True).start()

    def _loop(self, stage, engine, fn) -> None:
        while True:
            j = self.next_in(stage, engine)
            if not j:
                self.wake.wait(2)
                self.wake.clear()
                continue
            try:
                fn(self, j)
            except Exception as e:  # noqa: BLE001 — any failure is shown on the job card
                if j.id in self.jobs:
                    j.fail(f"{type(e).__name__}: {e}")
            self.wake.set()

    def _lease_loop(self) -> None:
        while True:
            time.sleep(30)
            with self.lock:
                for j in self.jobs.values():
                    if (j.d["engine"] == "colab" and j.d["stage"] == "transcribing"
                            and time.time() - j.d.get("updated", 0) > LEASE_SEC):
                        j.set(stage="waiting", progress=0, note="ה-worker ב-Colab הפסיק לדווח, העבודה חזרה לתור")

    def _fetch(self, _store, j: Job) -> None:
        """Download the lecture audio from its page URL (yt-dlp with the browser's login cookies)."""
        import fetch_video
        j.set(stage="downloading", progress=0)

        def hook(d):
            if j.id not in self.jobs:
                raise Cancelled()
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            if d.get("status") == "downloading" and total:
                pct = min(99, int(d.get("downloaded_bytes", 0) / total * 100))
                if pct != j.d.get("progress"):
                    j.set(progress=pct)

        tmp = j.folder / "download"
        browser = settings.load()["cookies_browser"]
        cookiefile = tmp / "cookies.txt"

        def download(with_cookies: bool) -> Path:
            if with_cookies:
                chrome_login.export_cookies(cookiefile)
            return fetch_video.fetch(j.d["url"], j.d["course"], "source", True, browser, out_dir=tmp,
                                     progress=hook, cookiefile=str(cookiefile) if with_cookies else None)

        try:
            if browser != "studio":
                path = download(False)
            else:  # the studio's own Chrome profile (chrome_login.py): saved login if any, else try the page as public
                try:
                    path = download(chrome_login.has_login())
                except Cancelled:
                    raise
                except Exception as e:  # noqa: BLE001
                    if not needs_login(e):
                        raise
                    # page needs a sign-in (first time, or the saved one expired): sign in once in the window that opens
                    chrome_login.forget_login()
                    j.set(note="התחבר בחלון Chrome שנפתח, ואז סגור אותו. ההורדה תמשיך לבד")
                    chrome_login.login_and_wait(j.d["url"], cancelled=lambda: j.id not in self.jobs)
                    if j.id not in self.jobs:
                        raise Cancelled() from None
                    j.set(note=None)
                    path = download(True)
        except Cancelled:
            shutil.rmtree(tmp, ignore_errors=True)
            return
        except Exception as e:  # yt-dlp errors are long; keep the useful tail
            shutil.rmtree(tmp, ignore_errors=True)
            hint = ""
            if browser == "studio" and needs_login(e):
                chrome_login.forget_login()  # the retry opens the sign-in window again
                hint = " (ההתחברות לא הצליחה. לחץ על ניסיון חוזר ותתחבר בחלון שייפתח)"
            raise RuntimeError(f"ההורדה נכשלה: {e}{hint}") from None
        cookiefile.unlink(missing_ok=True)
        dest = j.folder / f"source{path.suffix}"
        path.replace(dest)
        shutil.rmtree(tmp, ignore_errors=True)
        j.d["source"] = dest.name
        j.set(stage="uploaded", progress=0)

    def _prep(self, _store, j: Job) -> None:
        j.set(stage="preparing", progress=0)
        src = j.source
        tmp = j.folder / "audio.partial.ogg"
        p = subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(src), *ENC, str(tmp)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode != 0:
            raise RuntimeError(f"ffmpeg: {p.stderr[-800:]}")
        tmp.replace(j.audio)
        j.set(stage="waiting" if j.d["engine"] == "colab" else "queued", duration=duration(j.audio))


def needs_login(e: Exception) -> bool:
    """yt-dlp failed because the page wants a signed-in user (Panopto: "only available for registered users ... --cookies")."""
    s = str(e).lower()
    return any(k in s for k in ("registered users", "--cookies", "login required", "sign in", "log in", "not authorized",
                                "http error 401", "http error 403"))


def duration(path: Path) -> float:
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                         check=True, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    return float(json.loads(out)["format"]["duration"])


def kill(proc: subprocess.Popen) -> None:
    if IS_WIN:  # no process groups: taskkill /T ends the whole tree
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass


def after_transcript(j: Job) -> None:
    """Transcript is final: drop the original upload if configured, move on to the summary."""
    if settings.load()["delete_original"] and j.source and j.source.exists() and j.audio.exists():
        j.source.unlink()
        j.d["source"] = None
    j.set(stage="transcribed", progress=100)
