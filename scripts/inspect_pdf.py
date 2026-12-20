#!/usr/bin/env python3
"""Rasterize every page of the PDF and build a contact sheet for eye inspection.

Also reports any text block that reaches below the footer line (overflow signal).
"""
from __future__ import annotations

import sys
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image


def main() -> int:
    if len(sys.argv) < 3:
        print("usage: inspect_pdf.py <pdf> <out_dir> [dpi]")
        return 2
    pdf_path, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    dpi = int(sys.argv[3]) if len(sys.argv) > 3 else 110
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(pdf_path)
    page_paths: list[Path] = []
    footer_top_pt = (297 - 9) * 72 / 25.4  # 9 mm from bottom: anything else crossing = overflow
    print(f"pages: {doc.page_count}")
    for i, page in enumerate(doc, 1):
        pix = page.get_pixmap(dpi=dpi)
        out = out_dir / f"page_{i:02d}.png"
        pix.save(out)
        page_paths.append(out)
        blocks = [b for b in page.get_text("blocks") if b[4].strip()]
        crossings = [b for b in blocks if b[3] > footer_top_pt + 0.5]
        # footer itself sits at ~283-289 mm; a crossing is only interesting if the block is not the footer page number
        extra = [b for b in crossings if not (b[4].strip().endswith(f"{i} / {doc.page_count}") or "미리(MIRI) · 팀 극림" in b[4])]
        print(f"page {i:02d}: {len(blocks)} text blocks; blocks in footer band: {len(crossings)}; non-footer: {len(extra)}")
        for b in extra[:5]:
            print(f"    y={b[3] / 72 * 25.4:.1f}mm  {b[4].strip()[:70]!r}")
    # contact sheet (3 columns)
    thumbs = [Image.open(p).convert("RGB") for p in page_paths]
    tw = 620
    th = int(tw * thumbs[0].height / thumbs[0].width)
    cols = 3
    rows = (len(thumbs) + cols - 1) // cols
    gap = 10
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * gap, rows * th + (rows + 1) * gap), (235, 238, 242))
    for idx, im in enumerate(thumbs):
        r, c = divmod(idx, cols)
        sheet.paste(im.resize((tw, th)), (gap + c * (tw + gap), gap + r * (th + gap)))
    sheet_path = out_dir / "contact_sheet.png"
    sheet.save(sheet_path)
    print(f"contact sheet: {sheet_path}  ({sheet.width}x{sheet.height})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
