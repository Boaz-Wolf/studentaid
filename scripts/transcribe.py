"""Transcribe a lecture recording with Whisper (Hebrew: the ivrit.ai model; English: large-v3-turbo).

Usage:
    python scripts/transcribe.py <input.mp4|.wav> <output.txt> [--language auto|he|en] [--device cpu|mps] [--offset SEC]

- --language auto (the default) detects Hebrew or English first and prints "LANGUAGE <he|en> ...".

- Accepts video or audio. Non-WAV input is converted with ffmpeg to 16 kHz mono WAV.
- Writes one line per segment: "[MM:SS] text", flushed as it goes, so a crash
  keeps everything transcribed so far. Resume with --offset <seconds>.
- RTL embedding marks that the model emits are stripped from the output.
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time
import wave

import numpy as np
from faster_whisper import WhisperModel
from huggingface_hub import try_to_load_from_cache

# Hebrew: Whisper fine-tuned on Hebrew by ivrit.ai. English: the original multilingual turbo model
# (the Hebrew fine-tune is not meant for English). Both ~1.6 GB, downloaded once to the HF cache.
MODELS = {"he": "ivrit-ai/whisper-large-v3-turbo-ct2", "en": "mobiuslabsgmbh/faster-whisper-large-v3-turbo"}
# Language detection: the ivrit.ai fine-tune can't do it (it answers "he" at p=1.00 even on an English
# lecture), so a small multilingual model votes over a few windows spread through the recording.
# Single windows err at a lecture's start (noise, small talk), hence the skip and the vote.
DETECT_MODEL = "Systran/faster-whisper-base"  # ~145 MB; 0.3 s per 30 s window on M1 CPU
DETECT_WINDOWS, DETECT_SKIP, WIN = 5, 120, 30
SR = 16000
RTL_MARKS = {ord("‫"): None, ord("‬"): None}


def to_wav(path: str) -> str:
    if path.lower().endswith(".wav"):
        return path
    out = os.path.join(tempfile.mkdtemp(), "audio.wav")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar", str(SR), out],
        check=True,
    )
    return out


def load_wav(path: str) -> np.ndarray:
    # Read the WAV ourselves: faster-whisper's PyAV-based decoder fails with
    # av 19 ("open() got an unexpected keyword argument 'metadata_errors'").
    with wave.open(path) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1, "expected 16 kHz mono WAV"
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def is_cached(repo: str) -> bool:
    return isinstance(try_to_load_from_cache(repo, "model.bin"), str)


def load_model(repo: str, name: str, device: str, compute: str) -> WhisperModel:
    """Load a model, announcing a first-time download (the studio shows it)."""
    if not is_cached(repo):
        print(f"DOWNLOADING {name}", flush=True)
    return WhisperModel(repo, device=device, compute_type=compute, cpu_threads=os.cpu_count() or 4)


def detect_language(audio: np.ndarray, device: str = "cpu") -> tuple[str, dict]:
    """Hebrew or English, by summing the detector's probabilities over a few 30 s windows."""
    dur = len(audio) / SR
    skip = DETECT_SKIP if dur > DETECT_SKIP + DETECT_WINDOWS * WIN else 0
    span = max(0.0, dur - skip - WIN)
    starts = [skip + span * (i + 0.5) / DETECT_WINDOWS for i in range(DETECT_WINDOWS)] if span else [0.0]
    det = load_model(DETECT_MODEL, "detect", device if device == "cuda" else "cpu",
                     "float16" if device == "cuda" else "int8")
    score = dict.fromkeys(MODELS, 0.0)
    for st in starts:
        _, _, probs = det.detect_language(audio[int(st * SR):int((st + WIN) * SR)])
        for lang, p in probs:
            if lang in score:
                score[lang] += p
    return max(score, key=score.get), {k: round(v / len(starts), 2) for k, v in score.items()}


def fmt(sec: float) -> str:
    return f"{int(sec // 60):02d}:{int(sec % 60):02d}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--language", default="auto", choices=["auto", *sorted(MODELS)])
    ap.add_argument("--device", default="cpu", choices=["cpu", "mps", "cuda"])
    ap.add_argument("--offset", type=float, default=0.0, help="start at this many seconds")
    args = ap.parse_args()

    t0 = time.time()
    audio = load_wav(to_wav(args.input))[int(args.offset * SR):]
    lang = args.language
    if lang == "auto":
        lang, score = detect_language(audio, args.device)
        print(f"LANGUAGE {lang} {score}", flush=True)
    compute = "int8" if args.device == "cpu" else "float16"
    model = load_model(MODELS[lang], lang, args.device, compute)
    print(f"model loaded in {time.time() - t0:.0f}s", flush=True)

    segments, _ = model.transcribe(audio, language=lang, beam_size=5, vad_filter=True)
    mode = "a" if args.offset else "w"
    with open(args.output, mode, encoding="utf-8") as f:
        for s in segments:
            text = s.text.strip().translate(RTL_MARKS)
            f.write(f"[{fmt(s.start + args.offset)}] {text}\n")
            f.flush()
            print(f"{(s.end + args.offset) / 60:.1f} min done, {time.time() - t0:.0f}s elapsed", flush=True)
    print(f"DONE in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    sys.exit(main())
