"""A dedicated Chrome profile for the studio, used to get login cookies for lecture pages.

Why: Chrome (Windows) encrypts its cookie database so other programs can't read it, and the sign-in
cookie of most university pages is a *session* cookie that no browser writes to disk. So instead of reading
a browser's files, the studio opens its own Chrome (profile ``~/studentaid-studio/chrome-profile``) when the user presses
"Connect" in Settings. While that window is open the studio copies its cookies (DevTools protocol, 127.0.0.1 only) into
``chrome-profile/cookies.txt``; downloads hand that file to yt-dlp. The server decides how long the login lasts.
"""
import base64
import json
import os
import socket
import struct
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from . import doctor, settings

PROFILE = settings.HOME / "chrome-profile"
PORT = 9223


# ---- minimal WebSocket client (stdlib only), enough for DevTools ----
def _ws_connect(url: str) -> socket.socket:
    u = urlparse(url)
    s = socket.create_connection((u.hostname, u.port), timeout=20)
    key = base64.b64encode(os.urandom(16)).decode()
    s.sendall((f"GET {u.path} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\nUpgrade: websocket\r\n"
               f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = s.recv(4096)
        if not chunk:
            raise RuntimeError("DevTools websocket closed")
        buf += chunk
    if b" 101 " not in buf.split(b"\r\n", 1)[0]:
        raise RuntimeError("DevTools websocket refused")
    return s


def _recv_exact(s: socket.socket, n: int) -> bytes:
    data = b""
    while len(data) < n:
        chunk = s.recv(n - len(data))
        if not chunk:
            raise RuntimeError("DevTools websocket closed")
        data += chunk
    return data


def _ws_send(s: socket.socket, text: str) -> None:
    payload = text.encode()
    head = bytearray([0x81])
    n = len(payload)
    if n < 126:
        head.append(0x80 | n)
    elif n < 65536:
        head += bytes([0x80 | 126]) + struct.pack(">H", n)
    else:
        head += bytes([0x80 | 127]) + struct.pack(">Q", n)
    mask = os.urandom(4)
    s.sendall(bytes(head) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))


def _ws_recv(s: socket.socket) -> str:
    message = b""
    while True:
        b1, b2 = _recv_exact(s, 2)
        n = b2 & 0x7F
        if n == 126:
            n = struct.unpack(">H", _recv_exact(s, 2))[0]
        elif n == 127:
            n = struct.unpack(">Q", _recv_exact(s, 8))[0]
        data = _recv_exact(s, n)
        op = b1 & 0x0F
        if op == 0x8:
            raise RuntimeError("DevTools websocket closed")
        if op in (0x9, 0xA):  # ping/pong
            continue
        message += data
        if b1 & 0x80:
            return message.decode("utf-8", errors="replace")


def _cdp(url: str, method: str, params: dict | None = None) -> dict:
    s = _ws_connect(url)
    try:
        _ws_send(s, json.dumps({"id": 1, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(_ws_recv(s))
            if msg.get("id") == 1:
                if "error" in msg:
                    raise RuntimeError(msg["error"].get("message", "DevTools error"))
                return msg.get("result", {})
    finally:
        s.close()


# ---- Chrome process ----
def _debugger_url() -> str | None:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version", timeout=2) as r:
            return json.load(r)["webSocketDebuggerUrl"]
    except Exception:  # noqa: BLE001 — not running
        return None


SAVED = PROFILE / "cookies.txt"


def _launch(url: str) -> subprocess.Popen:
    chrome = doctor.find_chrome()
    if not chrome:
        raise RuntimeError("Chrome לא נמצא במחשב")
    PROFILE.mkdir(parents=True, exist_ok=True)
    cmd = [chrome, f"--user-data-dir={PROFILE}", f"--remote-debugging-port={PORT}",
           "--no-first-run", "--no-default-browser-check", url]
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _netscape(cookies: list[dict]) -> str:
    lines = ["# Netscape HTTP Cookie File"]
    later = int(time.time()) + 30 * 86400  # session cookies: keep for 30 days (the server decides when the login ends)
    for c in cookies:
        domain = c["domain"]
        exp = int(c.get("expires", -1))
        exp = later if exp <= 0 else exp
        prefix = "#HttpOnly_" if c.get("httpOnly") else ""
        lines.append("\t".join([prefix + domain, "TRUE" if domain.startswith(".") else "FALSE", c.get("path", "/"),
                                "TRUE" if c.get("secure") else "FALSE", str(exp), c["name"], c["value"]]))
    return "\n".join(lines) + "\n"


def _snapshot() -> bool:
    """Copy the open studio Chrome's cookies to SAVED. False when Chrome is closed."""
    ws = _debugger_url()
    if not ws:
        return False
    try:
        cookies = _cdp(ws, "Storage.getCookies")["cookies"]
    except Exception:  # noqa: BLE001 — Chrome closing right now; keep the last copy
        return False
    if cookies:
        SAVED.write_text(_netscape(cookies), encoding="utf-8")
    return True


_watcher: threading.Thread | None = None


def _watch() -> None:
    while _snapshot():
        time.sleep(3)


def _ensure_watcher() -> None:
    """Keep copying cookies while the studio's Chrome is open (one watcher at a time)."""
    global _watcher
    if _watcher is None or not _watcher.is_alive():
        _watcher = threading.Thread(target=_watch, daemon=True)
        _watcher.start()


def open_login(url: str) -> None:
    """Open the studio's Chrome (visible) on the lecture page so the user can sign in; keep a copy of its cookies."""
    if urlparse(url).scheme not in ("http", "https"):
        raise ValueError("bad url")
    if _debugger_url():  # already open: just open a tab
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}/json/new?{url}", method="PUT"), timeout=5).read()
    else:
        _launch(url)
        for _ in range(40):  # wait for the debugger
            if _debugger_url():
                break
            time.sleep(0.5)
    _ensure_watcher()  # copy the cookies until the window is closed


def has_login() -> bool:
    return SAVED.exists()


def forget_login() -> None:
    """Drop the saved cookies (they stopped working), so the next download asks for a fresh sign-in."""
    SAVED.unlink(missing_ok=True)


def login_and_wait(url: str, cancelled=lambda: False, timeout: int = 900) -> None:
    """First download (or expired login): open the studio's Chrome and wait until the user has signed in and closed it."""
    open_login(url)
    end = time.time() + timeout
    time.sleep(3)
    while time.time() < end and not cancelled():
        if not _debugger_url() and has_login():
            return
        time.sleep(2)
    if not cancelled():
        raise RuntimeError("לא התחברת בזמן. נסה שוב.")


def export_cookies(dest: Path) -> int:
    """Write the saved login cookies to ``dest`` (Netscape format). Returns the cookie count."""
    _snapshot()  # fresh copy if the window is still open
    if not SAVED.exists():
        raise RuntimeError("עוד לא התחברת. בהגדרות לחץ על \"התחבר לאתר ההקלטות\".")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(SAVED.read_text(encoding="utf-8"), encoding="utf-8")
    return max(0, len(SAVED.read_text(encoding="utf-8").splitlines()) - 1)
