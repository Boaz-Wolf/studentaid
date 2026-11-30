"""Studio settings, stored in ~/studentaid-studio/settings.json (created with defaults)."""
import json
import threading
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOME = Path.home() / "studentaid-studio"
FILE = HOME / "settings.json"
DEFAULTS = {
    "results_dir": str(HOME),   # <course>/<lecture>/ folders go here
    "model": "sonnet",          # model for the summary agent (claude -p --model)
    "delete_original": True,    # delete the uploaded video once the transcript exists (compressed audio is kept)
    "summary_timeout_min": 30,
    # login cookies for lecture pages (yt-dlp): "studio" = the studio's own Chrome profile (sign in once, see
    # chrome_login.py); or chrome/firefox/edge/safari (reads that browser's files; Chrome on Windows can't be read); "none" to disable
    "cookies_browser": "studio",
    # Colab worker notebook. The GitHub link works for a public repo; for a private repo put a
    # copy of colab/studio_worker.ipynb in your Drive and paste its colab.research.google.com/drive/<id> link here.
    "colab_notebook_url": "https://colab.research.google.com/github/boazwolf13-glitch/studentaid/blob/main/colab/studio_worker.ipynb",
}
_lock = threading.Lock()


def load() -> dict:
    with _lock:
        data = dict(DEFAULTS)
        if FILE.exists():
            try:
                data.update(json.loads(FILE.read_text(encoding="utf-8")))
            except json.JSONDecodeError:
                pass
        else:
            HOME.mkdir(parents=True, exist_ok=True)
            FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return data


def save(changes: dict) -> dict:
    data = load()
    with _lock:
        for k, v in changes.items():
            if k in DEFAULTS:
                data[k] = type(DEFAULTS[k])(v) if v != "" else DEFAULTS[k]  # empty field = back to default
        FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def results_dir() -> Path:
    p = Path(load()["results_dir"]).expanduser()
    p.mkdir(parents=True, exist_ok=True)
    return p
