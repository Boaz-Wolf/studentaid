"""Colab bridge: a free cloudflared "quick tunnel" lets the Colab notebook reach this local studio.

- The tunnel runs only while there is Colab work (waiting/transcribing), and stops 2 min after.
- Requests through the tunnel may reach only /worker/* and must carry the pairing token
  (enforced in server.py's middleware and in auth() below).
- Pairing code = base64url(JSON {"u": tunnel URL, "t": token}); the user pastes it into the notebook.
"""
import base64
import json
import re
import secrets
import subprocess
import threading
import time

from fastapi import APIRouter, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse

from . import jobs

URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
IDLE_STOP_SEC = 120


class Tunnel:
    def __init__(self, port: int):
        self.port = port
        self.token = secrets.token_urlsafe(24)
        self.proc: subprocess.Popen | None = None
        self.url: str | None = None
        self.error: str | None = None
        self.idle_since: float | None = None
        self.lock = threading.Lock()

    def status(self) -> dict:
        code = None
        if self.url:
            code = base64.urlsafe_b64encode(json.dumps({"u": self.url, "t": self.token}).encode()).decode()
        return {"running": bool(self.proc and self.proc.poll() is None), "url": self.url,
                "code": code, "error": self.error}

    def start(self) -> None:
        with self.lock:
            if self.proc and self.proc.poll() is None:
                return
            self.url, self.error = None, None
            try:
                exe = jobs.tool("cloudflared")
            except RuntimeError:
                self.error = "cloudflared לא מותקן (python -m studio.doctor מסביר איך להתקין)"
                return
            self.proc = subprocess.Popen(
                [exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{self.port}"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **jobs.popen_kwargs())
            threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()

    def _read(self, proc) -> None:
        for line in proc.stdout:
            m = URL_RE.search(line)
            if m and not self.url:
                self.url = m.group(0)
        if proc is self.proc:
            self.url = None
            if not self.error:
                self.error = "המנהרה נסגרה"

    def stop(self) -> None:
        with self.lock:
            if self.proc and self.proc.poll() is None:
                jobs.kill(self.proc)
            self.proc, self.url = None, None

    def supervise(self, store) -> None:
        """Keep the tunnel up exactly while Colab work exists."""
        while True:
            if store.has_colab_work():
                self.idle_since = None
                if not (self.proc and self.proc.poll() is None) and not self.error:
                    self.start()
            elif self.proc:
                self.idle_since = self.idle_since or time.time()
                if time.time() - self.idle_since > IDLE_STOP_SEC:
                    self.stop()
            time.sleep(3)


def router(store, tunnel: Tunnel) -> APIRouter:
    r = APIRouter(prefix="/worker")

    def auth(authorization: str | None) -> None:
        if not authorization or not secrets.compare_digest(authorization, f"Bearer {tunnel.token}"):
            raise HTTPException(401, "bad pairing token")

    def colab_job(jid: str):
        try:
            j = store.get(jid)
        except KeyError:
            raise HTTPException(404, "no such job")
        if j.d["engine"] != "colab":
            raise HTTPException(409, "not a colab job")
        return j

    @r.get("/next")
    def next_job(authorization: str | None = Header(None)):
        auth(authorization)
        with store.lock:
            j = store.next_in("waiting", "colab")
            if not j:
                return Response(status_code=204)
            j.set(stage="transcribing", progress=0, started=time.time(), note=None)
        return {"id": j.id, "name": j.name, "course": j.d["course"], "duration": j.d.get("duration"),
                "lang": j.d.get("lang") or "auto"}

    @r.get("/audio/{jid}")
    def audio(jid: str, authorization: str | None = Header(None)):
        auth(authorization)
        return FileResponse(colab_job(jid).audio, media_type="audio/ogg")

    @r.post("/progress/{jid}")
    async def progress(jid: str, request: Request, authorization: str | None = Header(None)):
        auth(authorization)
        j = colab_job(jid)
        body = await request.json()
        dur = j.d.get("duration") or 0
        if j.d["stage"] == "transcribing" and dur:
            j.set(progress=min(99, int(float(body.get("done_sec", 0)) / dur * 100)))
        return {"ok": True}

    @r.post("/transcript/{jid}")
    async def transcript(jid: str, request: Request, authorization: str | None = Header(None)):
        auth(authorization)
        j = colab_job(jid)
        if j.d["stage"] != "transcribing":
            raise HTTPException(409, f"job is {j.d['stage']}")
        text = (await request.body()).decode("utf-8")
        if not text.strip():
            raise HTTPException(400, "empty transcript")
        lang = request.query_params.get("lang")  # detected by the worker (job lang "auto")
        if lang in ("he", "en"):
            j.set(lang=lang)
        tmp = j.folder / "transcript.partial"
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(j.transcript)
        jobs.after_transcript(j)
        store.wake.set()
        return {"ok": True}

    @r.post("/fail/{jid}")
    async def fail(jid: str, request: Request, authorization: str | None = Header(None)):
        auth(authorization)
        j = colab_job(jid)
        j.fail("Colab: " + (await request.body()).decode("utf-8", "replace")[-1000:])
        return {"ok": True}

    return r
