#!/usr/bin/env python3
"""Render the submission deck: card screenshot + A4 PDF (must be ≤ 10 pages)."""
from __future__ import annotations

import base64
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUB = ROOT / "submission"
ASSETS = SUB / "assets"


def screenshot_card() -> None:
    from playwright.sync_api import sync_playwright

    ASSETS.mkdir(parents=True, exist_ok=True)
    src = (ROOT / "runs" / "R1" / "outbox" / "briefing_p-1201.html").resolve()
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 600, "height": 1000}, device_scale_factor=2)
        page.goto(src.as_uri(), wait_until="load")
        page.wait_for_timeout(300)
        page.locator(".card").screenshot(path=str(ASSETS / "card_r1.png"))
        b.close()
    print(f"card screenshot → {ASSETS / 'card_r1.png'}")


def render_pdf() -> Path:
    from playwright.sync_api import sync_playwright

    deck = SUB / "deck.html"
    out = SUB / "미리_MIRI_기획서.pdf"
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.goto(deck.as_uri(), wait_until="load")
        page.wait_for_timeout(600)
        page.emulate_media(media="print")
        page.pdf(path=str(out), format="A4", print_background=True,
                 margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
        b.close()
    return out


def page_count(pdf: Path) -> int:
    try:
        out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True).stdout
        m = re.search(r"Pages:\s+(\d+)", out)
        if m:
            return int(m.group(1))
    except Exception:
        pass
    raw = pdf.read_bytes()
    return raw.count(b"/Type /Page") - raw.count(b"/Type /Pages")


if __name__ == "__main__":
    if "--pdf-only" not in sys.argv:
        screenshot_card()
    pdf = render_pdf()
    print(f"pdf → {pdf}  ({page_count(pdf)} pages, {pdf.stat().st_size // 1024} KB)")
