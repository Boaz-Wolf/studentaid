"""studentaid Studio — Colab worker loop.

Source of cell 2 in colab/studio_worker.ipynb (rebuild with: python3 colab/build_worker_nb.py).
Can also run outside Colab for testing:  python colab/studio_worker.py <PAIRING_CODE> [--device cpu]
"""
# ---- notebook cell ----
# 2. Paste the pairing code from the studio, then run.
PAIRING_CODE = ""  # @param {type:"string"}

import base64, json, subprocess, sys, time, traceback
import numpy as np, requests
from faster_whisper import WhisperModel

IDLE_STOP_MIN = 10
RTL = {0x202B: None, 0x202C: None}
MODELS = {"he": "ivrit-ai/whisper-large-v3-turbo-ct2", "en": "large-v3-turbo"}  # same as scripts/transcribe.py
DETECT_MODEL, DETECT_WINDOWS, DETECT_SKIP, WIN, SR = "base", 5, 120, 30, 16000  # same as scripts/transcribe.py


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def detect_language(audio, det):
    """Hebrew or English: sum a small multilingual model's probabilities over a few 30 s windows
    (the ivrit.ai fine-tune always answers "he"). Same as scripts/transcribe.py."""
    dur = len(audio) / SR
    skip = DETECT_SKIP if dur > DETECT_SKIP + DETECT_WINDOWS * WIN else 0
    span = max(0.0, dur - skip - WIN)
    starts = [skip + span * (i + 0.5) / DETECT_WINDOWS for i in range(DETECT_WINDOWS)] if span else [0.0]
    score = dict.fromkeys(MODELS, 0.0)
    for st in starts:
        for lang, p in det.detect_language(audio[int(st * SR):int((st + WIN) * SR)])[2]:
            if lang in score:
                score[lang] += p
    return max(score, key=score.get), {k: round(v / len(starts), 2) for k, v in score.items()}


def work(code, device="cuda"):
    cfg = json.loads(base64.urlsafe_b64decode(code.strip()))
    url, hdr = cfg["u"].rstrip("/"), {"Authorization": f"Bearer {cfg['t']}"}
    models = {}  # loaded on first use per language

    def model_for(lang):
        if lang not in models:
            print(f"  loading the {lang} model…", flush=True)
            models[lang] = WhisperModel(MODELS[lang], device=device,
                                        compute_type="float16" if device == "cuda" else "int8")
        return models[lang]

    def detector():
        if "detect" not in models:
            models["detect"] = WhisperModel(DETECT_MODEL, device=device,
                                            compute_type="float16" if device == "cuda" else "int8")
        return models["detect"]

    print("connected to", url, "- waiting for recordings…", flush=True)
    idle = time.time()
    while time.time() - idle < IDLE_STOP_MIN * 60:
        r = requests.get(f"{url}/worker/next", headers=hdr, timeout=60)
        if r.status_code == 401:
            sys.exit("pairing code rejected: copy a fresh code from the studio")
        r.raise_for_status()
        if r.status_code == 204:
            time.sleep(5)
            continue
        job = r.json()
        jid, t0 = job["id"], time.time()
        lang = job.get("lang") or "auto"
        print(f"▶ {job['course']} / {job['name']}", flush=True)
        try:
            audio_path = f"/tmp/{jid}.ogg"
            with requests.get(f"{url}/worker/audio/{jid}", headers=hdr, stream=True, timeout=120) as a:
                a.raise_for_status()
                with open(audio_path, "wb") as f:
                    for chunk in a.iter_content(1 << 20):
                        f.write(chunk)
            audio = load(audio_path)
            if lang == "auto":
                lang, score = detect_language(audio, detector())
                print(f"  language: {lang} {score}", flush=True)
            segs, _ = model_for(lang).transcribe(audio, language=lang, beam_size=5, vad_filter=True)
            lines, last = [], 0.0
            for s in segs:
                lines.append(f"[{int(s.start//60):02d}:{int(s.start%60):02d}] {s.text.strip().translate(RTL)}")
                if time.time() - last > 15:
                    last = time.time()
                    requests.post(f"{url}/worker/progress/{jid}", headers=hdr, json={"done_sec": s.end}, timeout=30)
            r = requests.post(f"{url}/worker/transcript/{jid}", params={"lang": lang}, headers={**hdr, "Content-Type": "text/plain; charset=utf-8"},
                              data=("\n".join(lines) + "\n").encode("utf-8"), timeout=120)
            r.raise_for_status()
            print(f"  ✓ done in {time.time()-t0:.0f}s ({len(lines)} lines)", flush=True)
        except Exception:
            err = traceback.format_exc()
            print(err, flush=True)
            requests.post(f"{url}/worker/fail/{jid}", headers=hdr, data=err[-1000:].encode(), timeout=30)
        idle = time.time()
    print(f"no new recordings for {IDLE_STOP_MIN} min - stopped. Run this cell again to resume.")


if PAIRING_CODE:
    work(PAIRING_CODE)
else:
    print("Paste the pairing code from the studio into PAIRING_CODE and run this cell again.")
# ---- end notebook cell ----

if __name__ == "__main__" and len(sys.argv) > 1:  # local test run (not part of the notebook)
    work(sys.argv[1], sys.argv[3] if len(sys.argv) > 3 and sys.argv[2] == "--device" else "cuda")
