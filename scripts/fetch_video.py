"""Download a lecture recording from a page URL (Panopto / Zoom / Moodle / direct stream).

Usage:
    ~/.venvs/fetch/bin/python scripts/fetch_video.py --course <course> <url> [<url> ...]
        [--name <file name>] [--video] [--browser chrome|safari|firefox|none]

- Uses yt-dlp, with the login cookies of your own browser (default: Chrome) so pages
  that need a university sign-in work. macOS may ask once for Keychain access.
- Output: data/inbox/<course>/<name>.m4a (audio only, default; --video keeps the mp4). Prints the path.
- A direct .m3u8 / .mp4 URL (copied from the browser's network tab) also works.
- DRM-protected streams are not supported.
"""
import argparse
import shutil
import sys
from pathlib import Path

from yt_dlp import YoutubeDL

INBOX = Path(__file__).resolve().parent.parent / "data" / "inbox"
_ffmpeg = shutil.which("ffmpeg") or shutil.which("ffmpeg", path=str(Path.home() / ".local" / "bin"))
FFMPEG_DIR = Path(_ffmpeg).parent if _ffmpeg else Path.home() / ".local" / "bin"


def fetch(url: str, course: str, name: str | None, audio_only: bool, browser: str,
          out_dir: Path | None = None, progress=None, cookiefile: str | None = None) -> Path:
    """Download one URL. out_dir defaults to data/inbox/<course>/; progress is a yt-dlp progress hook."""
    out_dir = out_dir or INBOX / course
    out_dir.mkdir(parents=True, exist_ok=True)
    opts = {
        "outtmpl": str(out_dir / ((name or "%(title).80s") + ".%(ext)s")),
        "ffmpeg_location": str(FFMPEG_DIR),
        "noplaylist": True,
        "restrictfilenames": False,
        "windowsfilenames": True,
        "format": "bestaudio/best" if audio_only else "bv*+ba/b",
        "merge_output_format": "mp4",
        "quiet": progress is not None,
        "noprogress": progress is not None,
    }
    if progress:
        opts["progress_hooks"] = [progress]
    if audio_only:
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "m4a"}]
    if cookiefile:
        opts["cookiefile"] = cookiefile
    elif browser not in ("none", "studio"):
        opts["cookiesfrombrowser"] = (browser,)
    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = Path(ydl.prepare_filename(info))
    if audio_only:
        path = path.with_suffix(".m4a")
    elif path.suffix != ".mp4":
        path = path.with_suffix(".mp4")
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--course", required=True)
    ap.add_argument("--name", help="output file name without extension (single URL only)")
    ap.add_argument("--video", action="store_true", help="keep the video (default: audio only)")
    ap.add_argument("--browser", default="chrome", choices=["chrome", "safari", "firefox", "edge", "none"])
    args = ap.parse_args()
    if args.name and len(args.urls) > 1:
        ap.error("--name works with a single URL")
    for url in args.urls:
        path = fetch(url, args.course, args.name, not args.video, args.browser)
        print(f"SAVED {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
