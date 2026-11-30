#!/usr/bin/env python3
"""Maintainer tool: draws the app icon (notebook page on indigo) into icon.png, icon.icns (macOS) and icon.ico (Windows).
The built files are committed, so installs do not need Pillow or iconutil. Needs: pip install pillow; iconutil (macOS)."""
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
S = 1024
INK, GRID, HL, PINK, BLUE = (59, 55, 104), (210, 216, 228), (197, 227, 165), (244, 182, 198), (160, 200, 235)


def draw() -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((40, 40, S - 40, S - 40), radius=210, fill=INK)  # macOS-style squircle-ish tile
    # soft watercolor blobs behind the page
    blobs = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    b = ImageDraw.Draw(blobs)
    b.ellipse((560, 120, 940, 500), fill=PINK + (200,))
    b.ellipse((90, 560, 470, 940), fill=BLUE + (200,))
    blobs = blobs.filter(ImageFilter.GaussianBlur(60))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((40, 40, S - 40, S - 40), radius=210, fill=255)
    img.paste(blobs, (0, 0), Image.composite(blobs.split()[3], Image.new("L", (S, S), 0), mask))
    # page with shadow
    page = (200, 150, 824, 874)
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((page[0] + 10, page[1] + 22, page[2] + 10, page[3] + 22), radius=44, fill=(0, 0, 0, 110))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(22)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(page, radius=44, fill=(253, 253, 251))
    for x in range(page[0] + 72, page[2], 72):  # grid paper
        d.line((x, page[1] + 20, x, page[3] - 20), fill=GRID, width=3)
    for y in range(page[1] + 72, page[3], 72):
        d.line((page[0] + 20, y, page[2] - 20, y), fill=GRID, width=3)
    d.rectangle((page[0] + 92, 300, page[2] - 92, 372), fill=HL)  # highlighter stripe
    for i, w in enumerate((0.78, 0.9, 0.6)):  # text lines
        y = 450 + i * 90
        d.rounded_rectangle((page[0] + 92, y, page[0] + 92 + int((page[2] - page[0] - 184) * w), y + 26), radius=13, fill=INK)
    d.rounded_rectangle((page[0] + 92, 330 - 13, page[0] + 92 + 270, 330 + 13), radius=13, fill=INK)  # title on the stripe
    for y in (260, 520, 780):  # binder holes
        d.ellipse((page[0] - 34, y - 26, page[0] + 18, y + 26), fill=INK)
    return img


def main() -> None:
    img = draw()
    img.save(HERE / "icon.png")
    img.save(HERE / "icon.ico", sizes=[(s, s) for s in (16, 32, 48, 64, 128, 256)])
    iconset = HERE / "icon.iconset"
    iconset.mkdir(exist_ok=True)
    for s in (16, 32, 128, 256, 512):
        img.resize((s, s), Image.LANCZOS).save(iconset / f"icon_{s}x{s}.png")
        img.resize((s * 2, s * 2), Image.LANCZOS).save(iconset / f"icon_{s}x{s}@2x.png")
    subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(HERE / "icon.icns")], check=True)
    shutil.rmtree(iconset)


if __name__ == "__main__":
    main()
