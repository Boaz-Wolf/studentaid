"""studentaid Studio: upload a lecture recording (+ slides) -> transcript -> designed summary PDF.

Run:  ./studio.sh        (or: .venv/bin/python -m studio.server [--port 8770])
Binds to 127.0.0.1 only. Results: ~/studentaid-studio/<course>/<lecture>/ (see settings.json there).
"""
import argparse
import shutil
import threading
import urllib.request
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

import uvicorn
from pypdf import PdfReader, PdfWriter
from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import chrome_login, colab_bridge, extras, jobs, settings, styles, transcribe_local

STATIC = Path(__file__).parent / "static"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]", "::1"}
AUDIO_EXT = {".mp4", ".mov", ".m4a", ".mp3", ".wav", ".ogg", ".opus", ".webm", ".mkv", ".aac", ".flac"}
NOTES_MAX = 500  # writer notes: a few short directions


def create_app(port: int, on_quit=None) -> FastAPI:
    store = jobs.Store()
    tunnel = colab_bridge.Tunnel(port)

    @asynccontextmanager
    async def lifespan(_app):
        store.run_workers()
        threading.Thread(target=tunnel.supervise, args=(store,), daemon=True).start()
        yield
        tunnel.stop()

    app = FastAPI(title="studentaid Studio", docs_url=None, redoc_url=None, lifespan=lifespan)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        host = (request.headers.get("host") or "").rsplit(":", 1)[0].lower()
        via_tunnel = host not in LOCAL_HOSTS or "cf-ray" in request.headers
        if via_tunnel and not request.url.path.startswith("/worker/"):
            return JSONResponse({"detail": "forbidden"}, status_code=403)
        origin = request.headers.get("origin")
        if (not via_tunnel and request.method != "GET" and origin
                and (urlparse(origin).hostname or "") not in LOCAL_HOSTS):
            return JSONResponse({"detail": "cross-origin request blocked"}, status_code=403)
        return await call_next(request)

    app.include_router(colab_bridge.router(store, tunnel))

    @app.post("/api/quit")
    def quit_studio():
        """Stop the studio (the desktop shortcut runs it without a visible window). Local only: the guard blocks the tunnel."""
        if on_quit is None:
            raise HTTPException(400, "not running as a standalone server")
        threading.Timer(0.3, on_quit).start()
        return {"ok": True}

    @app.get("/api/state")
    def state():
        return {"lectures": store.list(), "courses": store.courses(), "settings": settings.load(),
                "colab": {**tunnel.status(), "notebook": settings.load()["colab_notebook_url"],
                          "notebook_set": settings.load()["colab_notebook_url"] != settings.DEFAULTS["colab_notebook_url"],
                          "needed": store.has_colab_work()},
                "local_models": transcribe_local.models_on_disk()}

    @app.post("/api/lectures")
    def upload(course: str = Form(...), name: str = Form(...), engine: str = Form("local"), lang: str = Form("auto"),
               url: str = Form(""), notes: str = Form(""), out_lang: str = Form("auto"), style: str = Form(styles.DEFAULT), outputs: list[str] = Form(default=[]), recording: UploadFile | None = File(None),
               slides: list[UploadFile] = File(default=[])):
        """A lecture comes either as a recording file or as the URL of its video page."""
        if engine not in ("local", "colab"):
            raise HTTPException(400, "engine must be local or colab")
        if lang not in ("auto", "he", "en"):
            raise HTTPException(400, "lang must be auto, he or en")
        if out_lang not in ("auto", "he", "en"):
            raise HTTPException(400, "out_lang must be auto, he or en")
        if style not in styles.STYLES:
            raise HTTPException(400, f"style must be one of {', '.join(styles.STYLES)}")
        url = url.strip()
        has_file = bool(recording and recording.filename)
        if has_file == bool(url):
            raise HTTPException(400, "צריך קובץ הקלטה או קישור לדף הסרטון (אחד מהם)")
        if url and urlparse(url).scheme not in ("http", "https"):
            raise HTTPException(400, "הקישור צריך להתחיל ב-http:// או https://")
        ext = Path(recording.filename).suffix.lower() if has_file else ""
        if has_file and ext not in AUDIO_EXT:
            raise HTTPException(400, f"סוג קובץ לא נתמך: {ext or '?'}")
        slides = [s for s in slides if s.filename]
        if any(not s.filename.lower().endswith(".pdf") for s in slides):
            raise HTTPException(400, "המצגת צריכה להיות PDF")
        outputs = [o for o in extras.KINDS if o in outputs]  # the summary is always made: the others are built from it
        notes = " ".join(notes.split())  # one line: guidance for the writer, not a document
        if len(notes) > NOTES_MAX:
            raise HTTPException(400, f"הערות לכתיבה: עד {NOTES_MAX} תווים")
        j = store.create(course, name, engine)
        if notes:
            j.d["notes"] = notes
        j.d["outputs"] = ["summary", *outputs]
        j.d["out_lang"] = out_lang  # auto = the lecture's language, known after transcription
        j.d["style"] = style  # summary style; the extras follow it
        if lang != "auto":  # otherwise detected during transcription
            j.d["lang"] = lang
        try:
            if has_file:
                with (j.folder / f"source{ext}").open("wb") as f:
                    shutil.copyfileobj(recording.file, f, 1 << 20)
                j.d["source"] = f"source{ext}"
            else:
                j.d["url"] = url
            if slides:
                # several presentation files make up one lecture: merge them, in upload order, into one PDF
                sname = jobs.safe_name(Path(slides[0].filename).stem) + ".pdf"
                if len(slides) == 1:
                    with (j.folder / sname).open("wb") as f:
                        shutil.copyfileobj(slides[0].file, f, 1 << 20)
                else:
                    w = PdfWriter()
                    for sl in slides:
                        try:
                            w.append(PdfReader(sl.file))
                        except Exception:
                            raise HTTPException(400, f"לא הצלחתי לקרוא את המצגת {sl.filename}")
                    with (j.folder / sname).open("wb") as f:
                        w.write(f)
                j.d["slides"] = sname
        except Exception:
            store.delete(j.id)
            raise
        store.start(j)
        return j.public()

    @app.post("/api/lectures/{jid}/retry")
    def retry(jid: str, engine: str | None = None):
        try:
            store.retry(jid, engine)
        except KeyError:
            raise HTTPException(404)
        return {"ok": True}

    @app.post("/api/lectures/{jid}/resummarize")
    def resummarize(jid: str):
        try:
            store.resummarize(jid)
        except KeyError:
            raise HTTPException(404)
        return {"ok": True}

    @app.post("/api/lectures/{jid}/extras")
    def add_extras(jid: str, kind: list[str] = Query(...)):
        kinds = [k for k in extras.KINDS if k in kind]
        if not kinds:
            raise HTTPException(400, "unknown output")
        try:
            store.add_extras(jid, kinds)
        except KeyError:
            raise HTTPException(404)
        return {"ok": True}

    @app.delete("/api/lectures/{jid}")
    def delete(jid: str):
        try:
            store.delete(jid)
        except KeyError:
            raise HTTPException(404)
        return {"ok": True}

    @app.post("/api/settings")
    async def save_settings(request: Request):
        data = settings.save(await request.json())
        store.reload()
        return data

    @app.post("/api/chrome-login")
    async def chrome_login_open(request: Request):
        """Open the studio's own Chrome on a lecture page so the user can sign in once."""
        url = str((await request.json()).get("url", "")).strip()
        try:
            chrome_login.open_login(url)
        except (ValueError, RuntimeError) as e:
            raise HTTPException(400, str(e))
        return {"ok": True}

    @app.post("/api/colab/restart")
    def colab_restart():
        tunnel.stop()
        tunnel.error = None
        if store.has_colab_work():
            tunnel.start()
        return tunnel.status()

    @app.get("/colab/studio_worker.ipynb")
    def colab_notebook():
        """The Colab worker notebook, to upload to Colab once (File → Upload notebook)."""
        return FileResponse(settings.REPO / "colab" / "studio_worker.ipynb", filename="studio_worker.ipynb",
                            media_type="application/x-ipynb+json")

    @app.get("/files/{path:path}")
    def files(path: str):
        root = settings.results_dir().resolve()
        p = (root / path).resolve()
        if root not in p.parents or not p.is_file():
            raise HTTPException(404)
        return FileResponse(p)

    app.mount("/fonts", StaticFiles(directory=settings.REPO / "templates" / "summary" / "fonts"), name="fonts")
    app.mount("/style-fonts", StaticFiles(directory=settings.REPO / "templates" / "shared" / "fonts"), name="style-fonts")
    app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")

    return app


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8770)
    ap.add_argument("--open", action="store_true", help="open the studio in the browser")
    args = ap.parse_args()
    url = f"http://localhost:{args.port}"
    try:  # a studio is already running on this port: just open it
        urllib.request.urlopen(f"{url}/api/state", timeout=2).close()
        print(f"studentaid Studio is already running: {url}")
        if args.open:
            webbrowser.open(url)
        return
    except OSError:
        pass
    if args.open:
        threading.Timer(1.5, webbrowser.open, args=(url,)).start()
    server = uvicorn.Server(uvicorn.Config(None, host="127.0.0.1", port=args.port, log_level="warning"))
    server.config.app = create_app(args.port, on_quit=lambda: setattr(server, "should_exit", True))
    server.run()


if __name__ == "__main__":
    main()
