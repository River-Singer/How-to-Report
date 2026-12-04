#!/usr/bin/env python3
"""Render all 19 curated mid-level Storybook UI blocks via the real HTR engine and
compose 4 high-resolution visual Contact Sheet PNGs for multimodal AI discovery.

Outputs:
  skill-src/how-to-report/assets/design-system/contact-sheets/
    01-skeleton-blocks.png
    02-budget-proposal-blocks.png
    03-activity-project-blocks.png
    04-architecture-review-blocks.png
    index.json
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

PROJECT = Path(__file__).resolve().parents[1]
SCRIPTS = PROJECT / "skill-src/how-to-report/scripts"
SHARED = PROJECT / "skill-src/shared/scripts"
OUT_DIR = PROJECT / "skill-src/how-to-report/assets/design-system/contact-sheets"
sys.path[:0] = [str(SCRIPTS), str(SHARED)]

from presentation_compiler import build_project
from presentation_library import profile_identity
from presentation_ui_blocks import CONTACT_SHEETS, UI_BLOCKS


def _load_font(size, bold=False):
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _render_svgs_with_playwright(svg_paths, png_dir):
    from playwright.sync_api import sync_playwright

    rendered = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1.5)
            for key, svg_path in svg_paths.items():
                svg_text = Path(svg_path).read_text(encoding="utf-8")
                html = (
                    "<!doctype html><html><head><meta charset='utf-8'>"
                    "<style>html,body{margin:0;padding:0;background:#fff;overflow:hidden;}"
                    "svg{display:block;width:1280px;height:720px;}</style>"
                    f"</head><body>{svg_text}</body></html>"
                )
                page.set_content(html, wait_until="load")
                out_png = png_dir / f"{key}.png"
                page.screenshot(path=str(out_png), clip={"x": 0, "y": 0, "width": 1280, "height": 720})
                rendered[key] = out_png
        finally:
            browser.close()
    return rendered


def _compose_sheet(sheet_meta, tile_pngs, dest_path):
    blocks = sheet_meta["blocks"]
    cols = 2
    rows = (len(blocks) + cols - 1) // cols
    tile_w, tile_h = 840, 472  # 16:9 high-res tiles
    pad_x, pad_y = 36, 36
    gap_x, gap_y = 28, 30
    header_h = 86
    label_h = 54

    canvas_w = pad_x * 2 + cols * tile_w + (cols - 1) * gap_x
    canvas_h = header_h + pad_y + rows * (tile_h + label_h) + (rows - 1) * gap_y + pad_y
    canvas = Image.new("RGB", (canvas_w, canvas_h), "#F4F6F8")
    draw = ImageDraw.Draw(canvas)

    # Top banner
    draw.rectangle([0, 0, canvas_w, header_h], fill="#333F48")
    draw.rectangle([0, header_h - 4, canvas_w, header_h], fill="#0077C8")
    f_title = _load_font(28, bold=True)
    f_sub = _load_font(16, bold=False)
    f_id = _load_font(20, bold=True)
    f_desc = _load_font(15, bold=False)

    draw.text((pad_x, 18), f"HTR Curated UI Blocks Contact Sheet  |  {sheet_meta['title']}", fill="#FFFFFF", font=f_title)
    draw.text((pad_x, 54), "Usage: page.blocks -> {\"id\": \"...\", \"block\": \"<block_id>\", ...}  |  All blocks auto-measure, reflow & inherit Theme Pack", fill="#D9E4EC", font=f_sub)

    for idx, key in enumerate(blocks):
        r, c = divmod(idx, cols)
        x = pad_x + c * (tile_w + gap_x)
        y = header_h + pad_y + r * (tile_h + label_h + gap_y)
        # Card background & border
        draw.rectangle([x - 2, y - 2, x + tile_w + 2, y + tile_h + label_h + 2], fill="#FFFFFF", outline="#A6BBC8", width=2)
        # Label bar
        draw.rectangle([x, y, x + tile_w, y + label_h], fill="#EEF3F7")
        draw.rectangle([x, y, x + 6, y + label_h], fill="#0077C8")
        spec = UI_BLOCKS[key]
        draw.text((x + 16, y + 6), f"ui.{key}  —  {spec['label']}", fill="#1F2933", font=f_id)
        req = ", ".join(spec["required"]) or "groups | badges"
        draw.text((x + 16, y + 32), f"required: {req}   |   {spec['purpose'][:46]}", fill="#505050", font=f_desc)
        # Tile screenshot
        tile = Image.open(tile_pngs[key]).convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        canvas.paste(tile, (x, y + label_h))

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dest_path, format="PNG", optimize=True)
    return canvas.size


def generate():
    pages = []
    for key, spec in UI_BLOCKS.items():
        ex = json.loads(json.dumps(spec["example"]))
        ex["id"] = f"demo-{key}"
        pages.append({
            "id": f"p-{key}",
            "kind": "layout",
            "blocks": [ex] if key == "slide_header" else [
                {"id": f"hdr-{key}", "block": "slide_header", "kicker": f"HTR Mid-Level Block  /  ui.{key}", "title": spec["label"], "font_size": 28},
                ex,
            ],
        })

    author = {
        "schema_version": "0.1", "project_id": "contact-sheets-build", "revision": 1,
        "brief": {"palette_id": "classic", "design_profile": profile_identity()},
        "sources": [], "facts": {}, "pages": pages,
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    index_entries = []
    with tempfile.TemporaryDirectory(prefix="htr-contact-sheets-") as tmp:
        tmp_path = Path(tmp)
        built = tmp_path / "built"
        png_dir = tmp_path / "pngs"
        png_dir.mkdir()
        receipt = build_project(author, built, geometry_policy="computed")
        svg_map = {}
        for page_rec in receipt["pages"]:
            key = page_rec["id"].removeprefix("p-")
            svg_map[key] = built / page_rec["svg"]
        tile_pngs = _render_svgs_with_playwright(svg_map, png_dir)
        for group_key, sheet_meta in CONTACT_SHEETS.items():
            dest = PROJECT / "skill-src/how-to-report" / sheet_meta["path"]
            size = _compose_sheet(sheet_meta, tile_pngs, dest)
            index_entries.append({
                "id": sheet_meta["id"],
                "group": group_key,
                "title": sheet_meta["title"],
                "path": sheet_meta["path"],
                "size_px": list(size),
                "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
                "blocks": [f"ui.{b}" for b in sheet_meta["blocks"]],
            })

    index_path = OUT_DIR / "index.json"
    index_path.write_text(json.dumps({
        "schema": "how-to-report.contact-sheets.v1",
        "block_count": len(UI_BLOCKS),
        "sheets": index_entries,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "sheets": index_entries}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    generate()
