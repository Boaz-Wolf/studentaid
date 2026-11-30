"""Local CPU transcription: runs scripts/transcribe.py unchanged and turns its log into progress."""
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from . import jobs, settings

DONE = re.compile(r"^([\d.]+) min done")
LANG = re.compile(r"^LANGUAGE (he|en)\b")
DOWNLOAD = re.compile(r"^DOWNLOADING (detect|he|en)\b")
# the models scripts/transcribe.py loads (kept in sync with it); downloaded on the first local run
REPOS = {"detect": "Systran/faster-whisper-base", "he": "ivrit-ai/whisper-large-v3-turbo-ct2",
         "en": "mobiuslabsgmbh/faster-whisper-large-v3-turbo"}
DOWNLOAD_NOTE = {"detect": "מוריד את מודל זיהוי השפה (כ-150MB, פעם ראשונה בלבד)",
                 "he": "מוריד את מודל התמלול לעברית (כ-1.6GB, פעם ראשונה בלבד)",
                 "en": "מוריד את מודל התמלול לאנגלית (כ-1.6GB, פעם ראשונה בלבד)"}


def models_on_disk() -> dict:
    """Which local transcription models are already in the Hugging Face cache."""
    from huggingface_hub import try_to_load_from_cache
    return {k: isinstance(try_to_load_from_cache(r, "model.bin"), str) for k, r in REPOS.items()}


def run(store, j) -> None:
    j.set(stage="transcribing", progress=0, started=time.time(), note=None)
    partial = j.folder / "transcript.partial"
    log_path = j.folder / "transcribe.log"
    cmd = [sys.executable, "-u", str(settings.REPO / "scripts" / "transcribe.py"), str(j.audio), str(partial),
           "--language", j.d.get("lang") or "auto"]
    # transcribe.py calls plain "ffmpeg"; make sure the one we resolved is on PATH
    env = {**os.environ, "PATH": jobs.with_path(Path(jobs.tool("ffmpeg")).parent), "PYTHONIOENCODING": "utf-8"}
    total = (j.d.get("duration") or 0) / 60
    with log_path.open("w", encoding="utf-8") as log:
        j.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  env=env, **jobs.popen_kwargs())
        last = 0
        for line in j.proc.stdout:
            log.write(line)
            log.flush()
            if m := DOWNLOAD.match(line):
                j.set(note=DOWNLOAD_NOTE[m.group(1)])
            elif j.d.get("note") and line.startswith(("LANGUAGE", "model loaded")):
                j.set(note=None)
            if m := LANG.match(line):
                j.set(lang=m.group(1))
            m = DONE.match(line)
            if m and total:
                pct = min(99, int(float(m.group(1)) / total * 100))
                if pct != last:
                    last = pct
                    j.set(progress=pct)
        rc = j.proc.wait()
    j.proc = None
    if j.id not in store.jobs:  # deleted while running
        return
    if rc != 0 or not partial.exists():
        raise RuntimeError(f"התמלול נכשל (קוד {rc}):\n{log_path.read_text(encoding='utf-8')[-1200:]}")
    partial.replace(j.transcript)
    jobs.after_transcript(j)
