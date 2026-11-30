#!/usr/bin/env python3
"""Slide-deck helpers for the summarize skill (needs pypdf: ~/.venvs/studentaid).

    pdf_pages.py text  <deck.pdf>                  # page count + first line of text per page (to find the lecture's range)
    pdf_pages.py split <deck.pdf> <from> <to> <out.pdf>   # copy pages from..to (1-based, inclusive) into a small PDF

Claude's Read tool can only read a PDF whole when it is short (no poppler here), so long decks are
split into ≤10-page chunks first.
"""
import sys
from pypdf import PdfReader, PdfWriter


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd, deck = sys.argv[1], sys.argv[2]
    r = PdfReader(deck)
    if cmd == "text":
        print(f"{len(r.pages)} pages")
        for i, p in enumerate(r.pages, 1):
            lines = [l.strip() for l in (p.extract_text() or "").splitlines() if l.strip()]
            print(f"{i:3d}: {' | '.join(lines[:2])[:110]}")
    elif cmd == "split" and len(sys.argv) == 6:
        a, b, out = int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
        w = PdfWriter()
        for i in range(a - 1, min(b, len(r.pages))):
            w.add_page(r.pages[i])
        with open(out, "wb") as f:
            w.write(f)
        print(out)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
