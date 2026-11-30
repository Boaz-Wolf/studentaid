#!/usr/bin/env python3
"""Put a "studentaid Studio" icon on the Desktop (macOS app / Windows shortcut). Standard library only.

    python3 studio/make_shortcut.py            create it
    python3 studio/make_shortcut.py --remove   delete it
It points at this folder, so run it again if you move the folder. Run studio/setup.sh (or setup.ps1) first.
"""
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
NAME = "studentaid Studio"
DESKTOP = Path.home() / "Desktop"
ICONS = Path(__file__).resolve().parent / "assets"
LOG = Path.home() / "studentaid-studio" / "studio.log"


def mac(remove: bool) -> Path:
    app = DESKTOP / f"{NAME}.app"
    if remove:
        subprocess.run(["rm", "-rf", str(app)])
        return app
    (app / "Contents/MacOS").mkdir(parents=True, exist_ok=True)
    (app / "Contents/Info.plist").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>{NAME}</string>
<key>CFBundleDisplayName</key><string>{NAME}</string>
<key>CFBundleIdentifier</key><string>local.studentaid.studio</string>
<key>CFBundleExecutable</key><string>launch</string>
<key>CFBundleIconFile</key><string>icon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSUIElement</key><true/>
</dict></plist>
""", encoding="utf-8")
    (app / "Contents/Resources").mkdir(exist_ok=True)
    shutil.copy(ICONS / "icon.icns", app / "Contents/Resources/icon.icns")
    launcher = app / "Contents/MacOS/launch"
    # runs the server in the background (no Terminal window) and opens the browser; if it already runs, it only opens the browser.
    launcher.write_text(f"""#!/bin/bash
cd "{REPO}" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
mkdir -p "{LOG.parent}"
nohup .venv/bin/python -m studio.server --open >> "{LOG}" 2>&1 &
""", encoding="utf-8")
    launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    subprocess.run(["touch", str(app)])  # make Finder refresh the icon
    return app


def windows(remove: bool) -> Path:
    # the real Desktop can be redirected (OneDrive); ask the shell
    desk = subprocess.run(["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"],
                          capture_output=True, text=True).stdout.strip() or str(DESKTOP)
    lnk = Path(desk) / f"{NAME}.lnk"
    if remove:
        lnk.unlink(missing_ok=True)
        return lnk
    bat = REPO / "studentaid Studio.bat"
    ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}');"
          f"$s.TargetPath='{bat}';$s.WorkingDirectory='{REPO}';$s.WindowStyle=7;"
          f"$s.IconLocation='{ICONS / 'icon.ico'}';$s.Description='{NAME}';$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    return lnk


def main() -> None:
    remove = "--remove" in sys.argv
    venv_py = REPO / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not remove and not venv_py.exists():
        sys.exit("Run the setup first (studio/setup.sh or studio\\setup.ps1).")
    if sys.platform == "darwin":
        target = mac(remove)
    elif os.name == "nt":
        target = windows(remove)
    else:
        sys.exit("Desktop shortcuts are only made for macOS and Windows. Start the studio with ./studio.sh --open")
    print(("removed " if remove else "created ") + str(target))
    if not remove:
        print("Double-click it to start the studio. Stop it from the studio's Settings -> Quit the studio.")


if __name__ == "__main__":
    main()
