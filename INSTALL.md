# Installing studentaid Studio (guide for Claude)

The user has given you this repository's link and wants studentaid Studio running on their own computer
(macOS or Windows). You are the installer. Work through the steps below, in the user's language
(many users are Hebrew speakers; address them naturally, keep it short and non-technical).

## Rules
- **Ask before every install or system change.** Show the exact command and what it installs, wait for a clear yes.
  Never install silently, never use `sudo`/admin rights without saying so first.
- **Report status first**: a short list of what is already installed, what is missing, and what each missing item is for.
- Do not send the user's files, names or paths anywhere. The studio is a personal, local tool: everything stays on this computer
  (results go to `~/studentaid-studio/`). There is no account, no server of ours, no sharing between users.
- Everything is installed into this folder (`.venv/`) except the external tools below. Do not edit the repository's code.

## Steps
1. **Where are we?** The repo folder is the working directory. If the user only has the link, clone it first
   (`git clone <link>`; if git is missing, offer to download the ZIP from GitHub instead), then `cd` into it.
2. **Check the machine** (changes nothing):
   - macOS: `python3 studio/doctor.py --json`
   - Windows: `py -3 studio\doctor.py --json` (or `python studio\doctor.py --json`; any Python 3.7+ can run the check, even an
     old Anaconda one, which the check then reports as unsupported). With no Python at all, skip to step 3: the setup installs it.
   The JSON lists each tool with `ok`, `required`, `fix` (the install command) and `note`.
3. **Tell the user the result**, then ask **once** for permission to install what is missing:
   Python 3.10–3.12, ffmpeg (+ffprobe), Google Chrome or Microsoft Edge, the **Claude Code command line** (`claude`; the Claude desktop
   app alone is not enough), and `cloudflared` (for transcribing on Google Colab; recommended, since most laptops are slow at local transcription).
   - **Windows:** on a yes, run `powershell -ExecutionPolicy Bypass -File studio\setup.ps1 -Yes`. It installs every missing tool
     (winget; Claude Code with its official installer, `irm https://claude.ai/install.ps1 | iex`), refreshes PATH itself (no new terminal),
     creates `.venv`, installs the packages, runs the check and puts the icon on the Desktop: steps 3, 5 and 6 in one command.
     Tell the user that Windows may show a permission prompt (UAC) for some installers and that they must approve it; a declined
     prompt shows as winget exit code 1602, and re-running the same command finishes the job.
     Without `-Yes` and without a console to ask in, the setup installs nothing and only reports.
   - **macOS:** run the `fix` commands (Homebrew; if `brew` is missing, say so and offer its installer).
4. **Sign in to Claude Code** if the check says `claude` is not signed in: ask the user to run `claude` in a terminal once and log in
   (a Claude Pro/Max plan is needed; the studio's summaries use *their* login and count toward *their* plan limits).
   You cannot do this step for them. If you can open a terminal for the user (e.g. a terminal tab in the Claude app), open one
   in the repo folder and tell them to type `claude`.
5. **Run the setup** (creates `.venv`, installs pinned packages; takes a few minutes). On Windows this already happened in step 3.
   - macOS: `studio/setup.sh`
   - Windows: `powershell -ExecutionPolicy Bypass -File studio\setup.ps1` (exit code 0 = the studio can start; it says if signing in
     to Claude Code is still needed)
   Then re-run the doctor; every required item should be `ok`.
6. **Desktop icon**: the setup (step 5) already puts a "studentaid Studio" icon on the Desktop (tell the user; the setup skips it
   if `NO_SHORTCUT=1` is set, e.g. when the user says they don't want one). Double-click starts the studio and opens the browser.
   (On macOS the first time, if it is blocked: right-click → Open.) Remove with `python3 studio/make_shortcut.py --remove`
   (Windows: `.venv\Scripts\python.exe studio\make_shortcut.py --remove`).
7. **Start it** (ask first if the user wants it now) from the new icon, so it keeps running after your command ends:
   - macOS: `open ~/Desktop/"studentaid Studio.app"` (or `./studio.sh --open` in the user's own terminal)
   - Windows: `Start-Process "$([Environment]::GetFolderPath('Desktop'))\studentaid Studio.lnk"`. Do not run `studio.bat` from your own
     shell: the studio would stop when your command ends.
   It opens http://localhost:8770. Stop it from the studio's Settings → "Quit the studio" (or close the window it runs in).
8. **Lecture links that need a university login** (Panopto, Moodle…): nothing to set up. The first time a link needs a login, the studio
   opens its own Chrome window on that page (a separate profile, not the user's Chrome); the user signs in there and closes the window,
   and the download continues by itself. The login is kept for later downloads until the site ends it; then the window opens again.
9. **Transcribing on Google Colab (recommended on weak computers)**: a free Google account is enough.
   Walk the user through the yellow Colab box in the studio: open the notebook link (it opens from this GitHub repo),
   choose *Runtime → Change runtime type → T4 GPU → Save*, *Connect*, paste the pairing code the studio shows into `PAIRING_CODE`, *Run all*.
   If Colab answers **Not Found** (the repo is private, or a private fork), use the box's "upload it once" part: download the notebook
   from the studio (`colab/studio_worker.ipynb`, served locally) and *File → Upload notebook* in Colab.
   The pairing code changes each time the studio starts.
   This needs `cloudflared` (a temporary tunnel; only the `/worker/*` endpoints are reachable and only with the pairing token).
   Without Colab, transcription runs on the computer itself (slower, models of about 1.6 GB download on first use).
10. **Check it works**: `GET http://localhost:8770/api/state` returns JSON. Do not upload the user's lectures yourself.

## Troubleshooting
- `python packages MISSING` after setup: re-run the setup and read its error. Python 3.13+ is not supported yet (use 3.12).
- `claude` found but "not signed in": step 4. `claude` not found right after installing: open a new terminal.
- PDF not rendering: Chrome/Edge missing (`doctor` says so).
- Download fails with "only available for registered users": the login ended or did not finish. Press retry on the card: the studio's
  Chrome window opens again; sign in fully (until the video shows), then close it. Settings → "Sign in to the recordings site" opens it by hand.
- Port 8770 busy: the studio is probably already running; open http://localhost:8770.
- Updating later: `git pull`, then re-run the setup.

### Windows: problems found in a clean install, and how the setup now avoids them
| Symptom | Cause | Fixed by |
|---|---|---|
| `python` reported as 3.7 / unsupported | An Anaconda (or other) Python is first on PATH | `setup.ps1` picks 3.12/3.11/3.10 through `py -3.x` or its install folder, never the first `python` on PATH |
| A tool "not found" right after installing it | PATH of the running terminal is stale | `setup.ps1` reloads PATH from the registry after installing |
| Download fails: "Could not copy Chrome cookie database" / "Failed to decrypt with DPAPI" | Chrome locks and (app-bound) encrypts its cookies on Windows; the login cookie is a session cookie that no browser writes to disk, so reading Firefox's files fails too | The studio's own Chrome profile (`studio/chrome_login.py`, default `cookies_browser: "studio"`): cookies are copied live over DevTools (127.0.0.1) |
| Summary fails at once with `BrokenPipeError` | An npm install of Claude Code puts a `claude.CMD` shim on PATH; `cmd.exe` rejects command lines over 8191 characters ("The command line is too long") and the summary's system prompt is ~18k | `jobs.claude_exe()` runs the real `claude.exe`; the setup installs Claude Code with the native installer |
| Colab: `Not Found` (404) opening the notebook | The GitHub repo is private | The studio serves the notebook; the Colab box has an "upload it once" fallback |
| Colab box: "cloudflared not installed" although it is | winget puts it in `Program Files (x86)\cloudflared`, not on the studio's PATH | Looked up there too |
| Desktop icon does nothing when started from Claude Code | Claude Code sets `NoDefaultCurrentDirectoryInExePath=1`, so `call studio.bat` is not found | The launcher calls `"%~dp0studio.bat"` |
| No Desktop icon after setup / first double-click stops at "Setup did not finish" | The setup treated "Claude Code not signed in" as a failure | Signing in is reported as a last step, not a failure |
| winget exit code 1602 | The Windows permission prompt (UAC) was declined or timed out | Approve it and run the setup again |
