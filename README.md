# studentaid

Turn Hebrew lecture recordings (and their slides) into designed study summaries.

**studentaid Studio** is a small local web app: upload a recording, or paste the link to the lecture's video page, add the slides PDF, and it runs the whole chain:

1. **Download** (when given a link): audio only, with [yt-dlp](https://github.com/yt-dlp/yt-dlp). For university pages that need a login (Panopto, Zoom, Moodle…) the studio opens its own Chrome window the first time; you sign in once and close it, and the download continues.
2. **Transcription** with Whisper: Hebrew lectures use the [ivrit.ai](https://huggingface.co/ivrit-ai) Hebrew model, and English lectures use `large-v3-turbo` (the lecture language is detected automatically). It runs either
   - **on your computer**, fully automatic (roughly a third of the recording's length on an M1, CPU), or
   - **on Google Colab's free T4 GPU** (about 2 minutes per lecture). You open a notebook and paste a pairing code.
3. **Summary**, through *your own* Claude Code login (`claude -p`, Sonnet by default), in lean single-shot calls:
   - **Write:** the model gets the full slides PDF and the transcript, and returns the designed HTML.
   - **Render** to an A4 PDF.
   - **Quality control:** the model looks at the rendered PDF and returns targeted fixes, for up to two rounds.

All files stay on your computer, in `~/studentaid-studio/<course>/<lecture>/`.

## Install (macOS or Windows, once)

**Easiest: let Claude do it.** Open Claude Code (or the Claude desktop app's Code tab) and paste:

> Install studentaid Studio on this computer from https://github.com/Boaz-Wolf/studentaid and follow its INSTALL.md. Tell me what is already installed and what is missing, and ask me before installing anything.

Claude checks your computer, lists what is missing, asks you once, installs it and runs the setup, and puts a **"studentaid Studio" icon on your Desktop**. The only thing left for you is signing in to Claude Code (and approving Windows permission prompts, if any appear).

**Or by hand.** You need:
- Python 3.10 – 3.12 (3.12 recommended; 3.13+ is not supported yet)
- [ffmpeg](https://ffmpeg.org)
- Google Chrome (or Microsoft Edge): renders the PDF
- [Claude Code](https://claude.com/claude-code) as the command-line `claude`, installed and signed in (run `claude` once). A Claude Pro/Max plan is needed. The studio runs it in the background under your login; the Claude desktop app alone is not enough.
- For Colab transcription: `cloudflared`

```bash
git clone https://github.com/Boaz-Wolf/studentaid.git && cd studentaid
studio/setup.sh                                              # macOS
powershell -ExecutionPolicy Bypass -File studio\setup.ps1     # Windows
```

On **Windows** the setup finds what is missing and, after one confirmation (`-Yes` skips the question), installs it: Python 3.12, ffmpeg, cloudflared and Chrome with `winget`, Claude Code with its official installer. It then creates `.venv/`, installs the pinned Python packages, runs `studio/doctor.py` and puts the icon on the Desktop. On **macOS** the setup creates `.venv/` and `studio/doctor.py` lists every missing tool with its `brew` command. Each Whisper model (~1.6 GB) downloads on its first local use. Windows problems we hit and how the setup avoids them: see the table in [INSTALL.md](INSTALL.md#windows-problems-found-in-a-clean-install-and-how-the-setup-now-avoids-them).

## Run

- **Desktop icon:** the setup puts *studentaid Studio* on your Desktop (skip with `NO_SHORTCUT=1`; recreate with `python3 studio/make_shortcut.py`). Double-click it: the studio starts in the background and opens in the browser at http://localhost:8770. Stop it from **Settings → Quit the studio**.
- **Double-click in the folder:** `studentaid Studio.command` (macOS; the first time, right-click → *Open*) or `studentaid Studio.bat` (Windows). The first run sets everything up. Close the window to stop.
- **Terminal:** `./studio.sh --open` (Windows: `.\studio.bat --open`).

Update later with `git pull` and re-run the setup.

In the studio you:
- pick a course (or type a new one) and a lecture name
- give the recording as a **file** or a **link to the video page**, and add slides if you have them
- choose where to transcribe: **on the computer** or **Colab**

### Colab transcription

**No setup needed.** The studio's yellow Colab box links straight to the worker notebook in this repository. You only need a free Google account. If Colab answers *Not Found* (a private copy of the repo), the box also offers the same notebook from the studio itself: download it and *File → Upload notebook* in Colab once; paste its address into **Settings → Colab notebook link** so the box opens it directly.

**Each time** a Colab job is waiting:
1. Open the notebook from the yellow box.
2. *Runtime → Change runtime type → T4 GPU → Save*, then *Connect*.
3. Paste the pairing code into `PAIRING_CODE`.
4. *Run all*.

The notebook keeps pulling new recordings until it has been idle for 10 minutes. The pairing code changes every time the studio starts.

**Settings** (button at the top; stored in `~/studentaid-studio/settings.json`):
- results folder
- model for the summary
- login for recording pages: the studio's own Chrome (default; "Sign in to the recordings site" opens it by hand), or another browser's cookies
- whether to delete the original video after transcription (default: yes, a compressed audio copy is kept)

## Usage and privacy

- **Summary usage:** each summary is 2–3 single-shot model calls with no tools and no Claude Code system prompt. The context is only the rules, the slides, the transcript and the draft. Usage counts toward *your* Claude plan's limits, the same as working in Claude Code yourself. On an API key it is billed per token. When a summary finishes, the studio shows the tokens it used.
- **Network:** the studio listens on `127.0.0.1` only. While a Colab job is waiting, a temporary Cloudflare tunnel exposes **only** the `/worker/*` endpoints, and only to requests carrying the pairing token. The rest of the studio is blocked through the tunnel.
- **No sharing:** the studio is a personal tool. There is no account, server or database of ours, and nothing is shared between users. Each person's copy runs only on their own computer; the repository is read-only for everyone but its owner.
- **Course material:** recordings, transcripts and summaries never leave your computer, except the compressed audio that the Colab notebook downloads to transcribe.

## Command-line tools

The studio is built on these scripts, and each one also works on its own:

| Script | What it does |
|---|---|
| `scripts/fetch_video.py` | Downloads the audio of a lecture from its page URL |
| `scripts/transcribe.py` | Local transcription to `[MM:SS] text` lines |
| `scripts/prep_audio.py` | Compresses audio (and splits it) for the Drive + Colab flow (`colab/transcribe_drive.ipynb`) |
| `/summarize` skill (`.claude/skills/summarize/`) | Turns a transcript (+ slides) into the designed summary |
| `scripts/render_pdf.py` | Renders summary HTML to PDF |

See `CLAUDE.md` for decisions and known issues.

## License

[MIT](LICENSE)
