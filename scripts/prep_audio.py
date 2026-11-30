"""Turn lecture videos into small speech-quality audio files ready for Drive upload.

Usage:
    python3 scripts/prep_audio.py --course <course> <video> [<video> ...] [--max-min 60]

- Extracts mono 16 kHz Opus at 16 kbps (~6.5 MB per hour; Whisper resamples to
  16 kHz anyway, so no transcription quality is lost).
- Recordings longer than --max-min are split into parts named
  "<name>__part01of03.ogg", so each upload stays under the Drive connector's
  10 MB limit. The Colab notebook merges the parts back into one transcript.
- Output: data/outbox/<course>/. Prints path, size and sha256 for each file.
"""
import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

OUTBOX = Path(__file__).resolve().parent.parent / "data" / "outbox"
ENC = ["-vn", "-ac", "1", "-ar", "16000", "-c:a", "libopus", "-b:a", "16k", "-application", "voip"]


def duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        check=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout
    return float(json.loads(out)["format"]["duration"])


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def prep(video: Path, course: str, max_min: float) -> list[Path]:
    out_dir = OUTBOX / course
    out_dir.mkdir(parents=True, exist_ok=True)
    dur = duration(video)
    n = max(1, math.ceil(dur / (max_min * 60)))
    if n == 1:
        out = out_dir / f"{video.stem}.ogg"
        ffmpeg("-i", str(video), *ENC, str(out))
        return [out]
    seg = dur / n
    outs = []
    for i in range(n):
        out = out_dir / f"{video.stem}__part{i + 1:02d}of{n:02d}.ogg"
        ffmpeg("-ss", f"{i * seg:.3f}", "-t", f"{seg:.3f}", "-i", str(video), *ENC, str(out))
        outs.append(out)
    return outs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("videos", nargs="+", type=Path)
    ap.add_argument("--course", required=True)
    ap.add_argument("--max-min", type=float, default=60.0, help="split recordings longer than this")
    args = ap.parse_args()
    for v in args.videos:
        for out in prep(v, args.course, args.max_min):
            sha = hashlib.sha256(out.read_bytes()).hexdigest()
            print(f"{out}\t{out.stat().st_size / 1e6:.1f}MB\tsha256:{sha}")


if __name__ == "__main__":
    sys.exit(main())
