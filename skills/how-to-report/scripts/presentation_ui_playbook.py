"""Native-Editable Playbook & Operational Manual UI Blocks (HTR v1.1 · Wave 2.1).

Replaces error-prone hand-authored custom_svg diagrams for hands-on operational playbooks,
consulting manuals, and AI workflow briefings with 3 geometry-guaranteed native blocks:

  1. `ui.chat_dialogue`  — Authentic speech-bubble chat window (circular user/AI avatars,
                           triangular chat tails, auto-computed bubble heights, zero frame piercing)
  2. `ui.folder_anatomy` — Root folder card + orthogonal branch tree + auto-width file pills
                           (e.g. SKILL.md / references/ / context-log.md or doc/ / project/ / Harness)
  3. `ui.two_phase_loop` — Two-phase alignment + cyclic small-step adversarial verification workflow
                           with built-in dashed revision/retry loops and opaque text label masks

All three compile to clean native PowerPoint DrawingML `<p:grpSp>` via `canvas_svg`
(`fallback="reject"`, `min_text_pt=9.0`) and obey active palette/font tokens and `cardRadius`.
"""
from __future__ import annotations

import html

from presentation_ui_diagrams import _Svg, _tint, diagram_colors, text_width, wrap
from report_ppt import TemplateInputError


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _playbook_colors(colors: dict | None) -> dict:
    c = colors if isinstance(colors, dict) else diagram_colors()
    base = diagram_colors(
        dark=c.get("dark"),
        accent=c.get("accent"),
        risk=c.get("risk"),
        ink=c.get("ink"),
        muted=c.get("muted"),
        rule=c.get("rule"),
        surface=c.get("surface"),
        line=c.get("line"),
        font=c.get("font"),
    )
    return {
        **base,
        "navy": "#1D4263",
        "chat_bg": "#F1F5F9",
        "bubble_user": _tint(base["accent"], 0.87),
        "accent_soft": _tint(base["accent"], 0.91),
        "risk_soft": _tint(base["risk"], 0.93),
    }


def _speech_bubble_path(x: float, y: float, w: float, h: float, side: str, r: float = 10.0) -> str:
    r = min(r, h / 2.4, w / 4.0)
    ty = y + min(18.0, h * 0.35)
    tw = 8.0
    th = 5.5
    if side == "right":
        return (
            f"M {x + r:.1f} {y:.1f} L {x + w - r:.1f} {y:.1f} "
            f"Q {x + w:.1f} {y:.1f} {x + w:.1f} {y + r:.1f} "
            f"L {x + w:.1f} {ty - th:.1f} L {x + w + tw:.1f} {ty:.1f} L {x + w:.1f} {ty + th:.1f} "
            f"L {x + w:.1f} {y + h - r:.1f} Q {x + w:.1f} {y + h:.1f} {x + w - r:.1f} {y + h:.1f} "
            f"L {x + r:.1f} {y + h:.1f} Q {x:.1f} {y + h:.1f} {x:.1f} {y + h - r:.1f} "
            f"L {x:.1f} {y + r:.1f} Q {x:.1f} {y:.1f} {x + r:.1f} {y:.1f} Z"
        )
    return (
        f"M {x + r:.1f} {y:.1f} L {x + w - r:.1f} {y:.1f} "
        f"Q {x + w:.1f} {y:.1f} {x + w:.1f} {y + r:.1f} "
        f"L {x + w:.1f} {y + h - r:.1f} Q {x + w:.1f} {y + h:.1f} {x + w - r:.1f} {y + h:.1f} "
        f"L {x + r:.1f} {y + h:.1f} Q {x:.1f} {y + h:.1f} {x:.1f} {y + h - r:.1f} "
        f"L {x:.1f} {ty + th:.1f} L {x - tw:.1f} {ty:.1f} L {x:.1f} {ty - th:.1f} "
        f"L {x:.1f} {y + r:.1f} Q {x:.1f} {y:.1f} {x + r:.1f} {y:.1f} Z"
    )


def _mini_icon_svg(kind: str, x: float, y: float, size: float, color: str) -> str:
    s = size
    cx, cy = x + s / 2.0, y + s / 2.0
    sw = max(1.5, s * 0.09)
    k = str(kind or "doc").strip().lower()
    if k == "folder":
        return (
            f'<path d="M {x + 1:.1f} {y + 4:.1f} L {x + s * 0.42:.1f} {y + 4:.1f} '
            f'L {x + s * 0.54:.1f} {y + 7:.1f} L {x + s - 1:.1f} {y + 7:.1f} '
            f'L {x + s - 1:.1f} {y + s - 3:.1f} L {x + 1:.1f} {y + s - 3:.1f} Z" '
            f'fill="none" stroke="{color}" stroke-width="{sw:.1f}" stroke-linejoin="round"/>'
        )
    if k == "shield":
        return (
            f'<path d="M {cx:.1f} {y + 1:.1f} L {x + s - 2:.1f} {y + 4.5:.1f} '
            f'L {x + s - 2:.1f} {y + s * 0.54:.1f} Q {x + s - 2:.1f} {y + s * 0.85:.1f} {cx:.1f} {y + s - 1:.1f} '
            f'Q {x + 2:.1f} {y + s * 0.85:.1f} {x + 2:.1f} {y + s * 0.54:.1f} L {x + 2:.1f} {y + 4.5:.1f} Z" '
            f'fill="none" stroke="{color}" stroke-width="{sw:.1f}" stroke-linejoin="round"/>'
        )
    if k == "steps":
        return (
            f'<circle cx="{x + 3.5:.1f}" cy="{y + 4:.1f}" r="2" fill="{color}"/>'
            f'<line x1="{x + 8:.1f}" y1="{y + 4:.1f}" x2="{x + s - 2:.1f}" y2="{y + 4:.1f}" stroke="{color}" stroke-width="{sw:.1f}"/>'
            f'<circle cx="{x + 3.5:.1f}" cy="{cy:.1f}" r="2" fill="{color}"/>'
            f'<line x1="{x + 8:.1f}" y1="{cy:.1f}" x2="{x + s - 2:.1f}" y2="{cy:.1f}" stroke="{color}" stroke-width="{sw:.1f}"/>'
            f'<circle cx="{x + 3.5:.1f}" cy="{y + s - 4:.1f}" r="2" fill="{color}"/>'
            f'<line x1="{x + 8:.1f}" y1="{y + s - 4:.1f}" x2="{x + s - 2:.1f}" y2="{y + s - 4:.1f}" stroke="{color}" stroke-width="{sw:.1f}"/>'
        )
    if k == "check":
        return (
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{s * 0.42:.1f}" fill="none" stroke="{color}" stroke-width="{sw:.1f}"/>'
            f'<path d="M {x + s * 0.28:.1f} {cy:.1f} L {x + s * 0.45:.1f} {cy + 3.2:.1f} L {x + s * 0.72:.1f} {cy - 3.2:.1f}" '
            f'fill="none" stroke="{color}" stroke-width="{sw:.1f}" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    if k == "eye":
        return (
            f'<path d="M {x + 1:.1f} {cy:.1f} Q {cx:.1f} {y + 2:.1f} {x + s - 1:.1f} {cy:.1f} '
            f'Q {cx:.1f} {y + s - 2:.1f} {x + 1:.1f} {cy:.1f} Z" fill="none" stroke="{color}" stroke-width="{sw:.1f}"/>'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{s * 0.16:.1f}" fill="{color}"/>'
        )
    if k == "target":
        return (
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{s * 0.42:.1f}" fill="none" stroke="{color}" stroke-width="{sw:.1f}"/>'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{s * 0.20:.1f}" fill="none" stroke="{color}" stroke-width="{sw:.1f}"/>'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{s * 0.08:.1f}" fill="{color}"/>'
        )
    if k == "user":
        return (
            f'<circle cx="{cx:.1f}" cy="{y + s * 0.34:.1f}" r="{s * 0.2:.1f}" fill="none" stroke="{color}" stroke-width="{sw:.1f}"/>'
            f'<path d="M {x + 3:.1f} {y + s - 2:.1f} Q {cx:.1f} {y + s * 0.56:.1f} {x + s - 3:.1f} {y + s - 2:.1f}" '
            f'fill="none" stroke="{color}" stroke-width="{sw:.1f}" stroke-linecap="round"/>'
        )
    return (
        f'<path d="M {x + 3:.1f} {y + 1:.1f} L {x + s * 0.68:.1f} {y + 1:.1f} L {x + s - 3:.1f} {y + s * 0.32:.1f} '
        f'L {x + s - 3:.1f} {y + s - 1:.1f} L {x + 3:.1f} {y + s - 1:.1f} Z" '
        f'fill="none" stroke="{color}" stroke-width="{sw:.1f}" stroke-linejoin="round"/>'
        f'<line x1="{x + 5.5:.1f}" y1="{y + s * 0.58:.1f}" x2="{x + s - 5.5:.1f}" y2="{y + s * 0.58:.1f}" stroke="{color}" stroke-width="{sw:.1f}"/>'
        f'<line x1="{x + 5.5:.1f}" y1="{y + s * 0.78:.1f}" x2="{x + s - 7.5:.1f}" y2="{y + s * 0.78:.1f}" stroke="{color}" stroke-width="{sw:.1f}"/>'
    )


# ---------------------------------------------------------------------------
# 1. ui.chat_dialogue — True Speech-Bubble Chat Window (Zero Frame Overflow)
# ---------------------------------------------------------------------------
def render_chat_dialogue(spec: dict, colors: dict | None = None, width: int = 600, prefix: str = "cd", *, where: str = "", **_kw) -> tuple[str, float, float]:
    if isinstance(spec.get("mapping_panel"), dict) and spec["mapping_panel"].get("items"):
        from presentation_ui_executive_diagrams import render_chat_with_mapping
        return render_chat_with_mapping(spec, colors, where=where or "chat_dialogue")
    width = int(spec.get("canvas_width") or width)
    prefix = str(spec.get("_prefix") or prefix)
    raw_turns = spec.get("turns") or spec.get("messages")
    if not isinstance(raw_turns, list) or not raw_turns:
        raise TemplateInputError("chat_dialogue: requires 1..6 turns/messages")

    # Normalize either flat messages [{speaker, text}] or paired turns [{user, ai}]
    msgs: list[tuple[str, str]] = []
    for item in raw_turns:
        if not isinstance(item, dict):
            continue
        if "user" in item or "ai" in item:
            if item.get("user"):
                msgs.append(("user", str(item["user"]).strip()))
            if item.get("ai"):
                msgs.append(("ai", str(item["ai"]).strip()))
        else:
            spk = str(item.get("speaker") or item.get("role") or "user").strip().lower()
            spk = "ai" if spk in {"ai", "assistant", "bot", "system"} else "user"
            txt = item.get("text")
            if isinstance(item.get("lines"), list):
                txt = "\n".join(str(x).strip() for x in item["lines"] if str(x).strip())
            if txt and str(txt).strip():
                msgs.append((spk, str(txt).strip()))
    if not 2 <= len(msgs) <= 8:
        raise TemplateInputError(f"chat_dialogue: requires 2..8 messages, got {len(msgs)}")

    col = _playbook_colors(colors)
    W = max(460.0, float(width))
    fs = 13.8 if W >= 540 else 13.0
    line_step = round(fs * 1.48, 1)
    avatar_r = 14.0
    hdr_h = 34.0
    title = str(spec.get("title") or spec.get("heading") or "对话还原 · 需求与结果").strip()
    raw_ai_label = str(spec.get("ai_label") or "AI").strip() or "AI"
    ai_label_fs = 12.5
    if any(ord(ch) > 127 for ch in raw_ai_label):
        # r=14 avatar circle (28px diameter) cleanly fits 1 CJK glyph at 12.5px (>9pt floor) without shape overflow
        ai_label = raw_ai_label[0]
    else:
        ai_label = raw_ai_label[:2]

    bubble_w = W - 118.0
    inner_text_w = bubble_w - 26.0
    wrapped_msgs: list[tuple[str, list[str], float]] = []
    for spk, txt in msgs:
        lines: list[str] = []
        for para in txt.splitlines():
            p_clean = para.strip()
            if p_clean:
                lines.extend(wrap(p_clean, fs, inner_text_w, 4, where or "chat_dialogue"))
        if not lines:
            lines = [txt[:24]]
        bh = round(20.0 + len(lines) * line_step, 1)
        wrapped_msgs.append((spk, lines, bh))

    top_pad = 16.0
    bot_pad = 18.0
    gaps: list[float] = []
    for idx in range(len(wrapped_msgs) - 1):
        same_turn = (wrapped_msgs[idx][0] == "user" and wrapped_msgs[idx + 1][0] == "ai")
        gaps.append(10.0 if same_turn else 16.0)

    content_h = hdr_h + top_pad + sum(b[2] for b in wrapped_msgs) + sum(gaps) + bot_pad
    min_h = max(220.0, W * 0.42)
    H = round(max(content_h, min_h), 1)
    # Distribute any surplus vertical breathing room cleanly across inter-turn gaps
    extra_h = H - content_h
    if extra_h > 4.0 and len(gaps) > 0:
        per_gap = min(14.0, extra_h / (len(gaps) + 1.5))
        gaps = [g + per_gap for g in gaps]
        top_pad += per_gap * 0.75

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.1f} {H:.1f}" width="{W:.1f}" height="{H:.1f}">',
        f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="{col["chat_bg"]}" stroke="{col["line"]}" stroke-width="1.2"/>',
        f'<rect x="0" y="0" width="{W:.1f}" height="{hdr_h:.1f}" fill="{col["dark"]}"/>',
        f'<circle cx="16" cy="{hdr_h / 2:.1f}" r="4" fill="#94A3B8"/>',
        f'<circle cx="29" cy="{hdr_h / 2:.1f}" r="4" fill="#94A3B8"/>',
        f'<circle cx="42" cy="{hdr_h / 2:.1f}" r="4" fill="#94A3B8"/>',
        f'<text x="56" y="{hdr_h / 2 + 5:.1f}" font-family="{col["font"]}" font-size="13.5" font-weight="700" fill="#FFFFFF">{_esc(title)}</text>',
    ]

    cur_y = hdr_h + top_pad
    for idx, (spk, lines, bh) in enumerate(wrapped_msgs):
        if spk == "user":
            bx = W - 46.0 - bubble_w - 8.0
            cx = W - 23.0
            cy = cur_y + min(19.0, bh * 0.42)
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{avatar_r:.1f}" fill="{col["accent"]}"/>')
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy - 3.4:.1f}" r="{avatar_r * 0.28:.1f}" fill="#FFFFFF"/>')
            parts.append(
                f'<path d="M {cx - avatar_r * 0.46:.1f} {cy + avatar_r * 0.54:.1f} '
                f'Q {cx:.1f} {cy + avatar_r * 0.08:.1f} {cx + avatar_r * 0.46:.1f} {cy + avatar_r * 0.54:.1f}" '
                f'fill="none" stroke="#FFFFFF" stroke-width="2.1" stroke-linecap="round"/>'
            )
            parts.append(f'<path d="{_speech_bubble_path(bx, cur_y, bubble_w, bh, "right")}" fill="{col["bubble_user"]}" stroke="{col["accent"]}" stroke-width="1.15"/>')
            t_fill = col["ink"]
        else:
            bx = 54.0
            cx = 23.0
            cy = cur_y + min(19.0, bh * 0.42)
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{avatar_r:.1f}" fill="{col["navy"]}"/>')
            parts.append(f'<text x="{cx:.1f}" y="{cy + ai_label_fs * 0.36:.1f}" font-family="{col["font"]}" font-size="{ai_label_fs:g}" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(ai_label)}</text>')
            parts.append(f'<path d="{_speech_bubble_path(bx, cur_y, bubble_w, bh, "left")}" fill="#FFFFFF" stroke="{col["line"]}" stroke-width="1.15"/>')
            t_fill = col["muted"]

        ty0 = cur_y + 13.0 + fs * 0.72
        for li, ln in enumerate(lines):
            parts.append(
                f'<text x="{bx + 13.0:.1f}" y="{ty0 + li * line_step:.1f}" font-family="{col["font"]}" '
                f'font-size="{fs:.1f}" fill="{t_fill}">{_esc(ln)}</text>'
            )
        cur_y += bh + (gaps[idx] if idx < len(gaps) else 0.0)

    parts.append("</svg>")
    return "\n".join(parts), W, H


# ---------------------------------------------------------------------------
# 2. ui.folder_anatomy — Root Folder + Auto-Width Branch Tree
# ---------------------------------------------------------------------------
def render_folder_anatomy(spec: dict, colors: dict | None = None, width: int = 620, prefix: str = "fa", *, where: str = "", **_kw) -> tuple[str, float, float]:
    width = int(spec.get("canvas_width") or width)
    prefix = str(spec.get("_prefix") or prefix)
    items = spec.get("items") or spec.get("entries")
    if not isinstance(items, list) or not 2 <= len(items) <= 5:
        raise TemplateInputError("folder_anatomy: requires 2..5 items")

    col = _playbook_colors(colors)
    W = max(460.0, float(width))
    title = str(spec.get("title") or spec.get("heading") or "").strip()
    root_spec = spec.get("root") if isinstance(spec.get("root"), dict) else {}
    root_name = str(root_spec.get("name") or root_spec.get("title") or "项目目录").strip()
    root_sub = str(root_spec.get("subtitle") or root_spec.get("desc") or "结构清晰 · 复用可控").strip()
    has_root = bool(spec.get("show_root", True))

    hdr_h = 32.0 if title else 0.0
    row_h = 42.0
    row_gap = 10.0
    pad_y = 12.0
    n = len(items)
    rows_total_h = n * row_h + (n - 1) * row_gap
    H = round(max(hdr_h + rows_total_h + pad_y * 2, min(220.0, W * 0.24)), 1)
    # Center rows vertically inside available body
    body_y0 = hdr_h + max(pad_y, (H - hdr_h - rows_total_h) / 2.0)

    root_w = 132.0 if (has_root and W >= 520) else (106.0 if has_root else 0.0)
    branch_x = (12.0 + root_w + 16.0) if has_root else 16.0
    row_x = branch_x + 12.0
    row_w = W - row_x - 10.0

    # Auto-compute pill width from longest item name so filenames NEVER clip
    max_name_w = max(text_width(str(it.get("name") or it.get("label") or ""), 13.0) for it in items if isinstance(it, dict))
    pill_w = min(row_w * 0.44, max(96.0, round(max_name_w + 42.0, 1)))

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.1f} {H:.1f}" width="{W:.1f}" height="{H:.1f}">',
        f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="{col["surface"]}" stroke="{col["line"]}" stroke-width="1.15"/>',
    ]
    if title:
        parts.append(f'<rect x="0" y="0" width="{W:.1f}" height="{hdr_h:.1f}" fill="{col["dark"]}"/>')
        parts.append(f'<text x="12" y="21" font-family="{col["font"]}" font-size="13.8" font-weight="700" fill="#FFFFFF">{_esc(title)}</text>')

    first_cy = body_y0 + row_h / 2.0
    last_cy = body_y0 + rows_total_h - row_h / 2.0
    mid_cy = (first_cy + last_cy) / 2.0

    if has_root:
        ry = body_y0 + 4.0
        rh = max(76.0, rows_total_h - 8.0)
        parts.append(f'<rect x="12" y="{ry:.1f}" width="{root_w:.1f}" height="{rh:.1f}" fill="{col["navy"]}"/>')
        parts.append(_mini_icon_svg("folder", 12 + root_w / 2.0 - 12.0, ry + rh * 0.16, 24.0, "#93C5FD"))
        parts.append(f'<text x="{12 + root_w / 2.0:.1f}" y="{ry + rh * 0.62:.1f}" font-family="{col["font"]}" font-size="13.5" font-weight="700" fill="#FFFFFF" text-anchor="middle">{_esc(root_name)}</text>')
        parts.append(f'<text x="{12 + root_w / 2.0:.1f}" y="{ry + rh * 0.84:.1f}" font-family="{col["font"]}" font-size="12.2" fill="#D6E4F0" text-anchor="middle">{_esc(root_sub)}</text>')
        parts.append(f'<line x1="{12 + root_w:.1f}" y1="{mid_cy:.1f}" x2="{branch_x:.1f}" y2="{mid_cy:.1f}" stroke="{col["navy"]}" stroke-width="1.6"/>')

    parts.append(f'<line x1="{branch_x:.1f}" y1="{first_cy:.1f}" x2="{branch_x:.1f}" y2="{last_cy:.1f}" stroke="{col["navy"]}" stroke-width="1.6"/>')

    for idx, it in enumerate(items):
        if not isinstance(it, dict):
            continue
        y = body_y0 + idx * (row_h + row_gap)
        cy = y + row_h / 2.0
        name = str(it.get("name") or it.get("label") or f"item-{idx + 1}").strip()
        role = str(it.get("role") or "").strip()
        desc = str(it.get("desc") or it.get("detail") or "").strip()
        ic = str(it.get("icon") or ("folder" if name.endswith("/") else "doc")).strip()

        parts.append(f'<line x1="{branch_x:.1f}" y1="{cy:.1f}" x2="{row_x:.1f}" y2="{cy:.1f}" stroke="{col["navy"]}" stroke-width="1.6"/>')
        parts.append(f'<rect x="{row_x:.1f}" y="{y:.1f}" width="{row_w:.1f}" height="{row_h:.1f}" fill="#FFFFFF" stroke="{col["line"]}" stroke-width="1.05"/>')
        parts.append(f'<rect x="{row_x:.1f}" y="{y:.1f}" width="{pill_w:.1f}" height="{row_h:.1f}" fill="{col["accent_soft"]}"/>')
        parts.append(_mini_icon_svg(ic, row_x + 8.0, y + (row_h - 16.0) / 2.0, 16.0, col["navy"]))
        parts.append(f'<text x="{row_x + 30.0:.1f}" y="{y + row_h / 2.0 + 4.5:.1f}" font-family="{col["font"]}" font-size="12.8" font-weight="700" fill="{col["navy"]}">{_esc(name)}</text>')

        tx = row_x + pill_w + 10.0
        if role and desc:
            parts.append(f'<text x="{tx:.1f}" y="{y + 17.5:.1f}" font-family="{col["font"]}" font-size="12.8" font-weight="700" fill="{col["ink"]}">{_esc(role)}</text>')
            parts.append(f'<text x="{tx:.1f}" y="{y + 35.5:.1f}" font-family="{col["font"]}" font-size="12.2" fill="{col["muted"]}">{_esc(desc)}</text>')
        else:
            parts.append(f'<text x="{tx:.1f}" y="{y + row_h / 2.0 + 4.5:.1f}" font-family="{col["font"]}" font-size="12.8" fill="{col["ink"]}">{_esc(role or desc)}</text>')

    parts.append("</svg>")
    return "\n".join(parts), W, H


# ---------------------------------------------------------------------------
# 3. ui.two_phase_loop — Two-Phase Alignment & Cyclic Small-Step Loop
# ---------------------------------------------------------------------------
def render_two_phase_loop(spec: dict, colors: dict | None = None, width: int = 760, prefix: str = "tp", *, where: str = "", **_kw) -> tuple[str, float, float]:
    width = int(spec.get("canvas_width") or width)
    prefix = str(spec.get("_prefix") or prefix)
    p1 = spec.get("phase1") if isinstance(spec.get("phase1"), dict) else {}
    p2 = spec.get("phase2") if isinstance(spec.get("phase2"), dict) else {}
    p1_steps = p1.get("steps") or []
    p2_steps = p2.get("steps") or []
    if not isinstance(p1_steps, list) or not 3 <= len(p1_steps) <= 5:
        raise TemplateInputError("two_phase_loop: phase1.steps requires 3..5 steps")
    if not isinstance(p2_steps, list) or not 4 <= len(p2_steps) <= 6:
        raise TemplateInputError("two_phase_loop: phase2.steps requires 4..6 steps")

    col = _playbook_colors(colors)
    W = max(640.0, float(width))
    title = str(spec.get("title") or spec.get("heading") or "").strip()
    footer_t = str(spec.get("footer_title") or "").strip()
    footer_n = str(spec.get("footer_note") or "").strip()
    has_footer = bool(footer_t or footer_n)

    hdr_h = 32.0 if title else 0.0
    p1_y = hdr_h + (8.0 if title else 2.0)
    p1_h = 136.0
    p2_y = p1_y + p1_h + 14.0
    p2_h = 166.0
    foot_y = p2_y + p2_h + 8.0
    foot_h = 50.0 if has_footer else 0.0
    H = round(foot_y + foot_h + 2.0, 1)

    p1_title = str(p1.get("title") or "阶段 ① · 需求与方案对齐").strip()
    p2_title = str(p2.get("title") or "阶段 ② · 可验收小步循环").strip()
    rev_lbl = str(p1.get("revision_label") or "修订方案").strip()
    fail_lbl = str(p2.get("retry_label") or "发现问题 → 修复重验").strip()

    parts: list[str] = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.1f} {H:.1f}" width="{W:.1f}" height="{H:.1f}">']
    if title:
        parts.append(f'<rect x="0" y="0" width="{W:.1f}" height="{hdr_h:.1f}" fill="{col["dark"]}"/>')
        parts.append(f'<text x="12" y="21" font-family="{col["font"]}" font-size="14" font-weight="700" fill="#FFFFFF">{_esc(title)}</text>')

    # --- Phase 1 Container ---
    parts.append(f'<rect x="0" y="{p1_y:.1f}" width="{W:.1f}" height="{p1_h:.1f}" fill="#F8FBFF" stroke="{col["accent"]}" stroke-width="1.2" stroke-dasharray="5,3"/>')
    p1_pill_w = min(W * 0.55, max(180.0, text_width(p1_title, 12.8) + 24.0))
    parts.append(f'<rect x="10" y="{p1_y + 8:.1f}" width="{p1_pill_w:.1f}" height="22" fill="{col["navy"]}"/>')
    parts.append(f'<text x="20" y="{p1_y + 23.5:.1f}" font-family="{col["font"]}" font-size="12.5" font-weight="700" fill="#FFFFFF">{_esc(p1_title)}</text>')

    n1 = len(p1_steps)
    gap1 = 16.0
    nw1 = (W - 20.0 - gap1 * (n1 - 1)) / n1
    ny1 = p1_y + 58.0
    nh1 = 64.0
    centers1: list[float] = []
    for idx, st in enumerate(p1_steps):
        st_d = st if isinstance(st, dict) else {"title": str(st)}
        nx = 10.0 + idx * (nw1 + gap1)
        centers1.append(nx + nw1 / 2.0)
        parts.append(f'<rect x="{nx:.1f}" y="{ny1:.1f}" width="{nw1:.1f}" height="{nh1:.1f}" fill="#FFFFFF" stroke="{col["navy"]}" stroke-width="1.15"/>')
        parts.append(f'<rect x="{nx:.1f}" y="{ny1:.1f}" width="{nw1:.1f}" height="24" fill="{col["accent_soft"]}"/>')
        ic = str(st_d.get("icon") or "doc")
        parts.append(_mini_icon_svg(ic, nx + 7.0, ny1 + 5.0, 14.0, col["navy"]))
        parts.append(f'<text x="{nx + 25.0:.1f}" y="{ny1 + 16.5:.1f}" font-family="{col["font"]}" font-size="12.5" font-weight="700" fill="{col["ink"]}">{_esc(st_d.get("title") or "")}</text>')
        parts.append(f'<text x="{nx + nw1 / 2.0:.1f}" y="{ny1 + 47.0:.1f}" font-family="{col["font"]}" font-size="12.2" fill="{col["muted"]}" text-anchor="middle">{_esc(st_d.get("note") or st_d.get("desc") or "")}</text>')
        if idx < n1 - 1:
            ax = nx + nw1 + 2.0
            parts.append(f'<line x1="{ax:.1f}" y1="{ny1 + 32:.1f}" x2="{ax + gap1 - 7:.1f}" y2="{ny1 + 32:.1f}" stroke="{col["navy"]}" stroke-width="1.6"/>')
            parts.append(f'<polygon points="{ax + gap1 - 9:.1f},{ny1 + 28:.1f} {ax + gap1 - 2:.1f},{ny1 + 32:.1f} {ax + gap1 - 9:.1f},{ny1 + 36:.1f}" fill="{col["navy"]}"/>')

    # Revision return arc on Phase 1 (from penultimate back to middle step)
    if rev_lbl and n1 >= 4:
        rf = centers1[n1 - 2]
        rt = centers1[n1 - 3]
        ry_arc = p1_y + 40.0
        parts.append(f'<path d="M {rf:.1f} {ny1:.1f} L {rf:.1f} {ry_arc:.1f} L {rt:.1f} {ry_arc:.1f} L {rt:.1f} {ny1 - 4:.1f}" fill="none" stroke="{col["accent"]}" stroke-width="1.4" stroke-dasharray="4,2"/>')
        parts.append(f'<polygon points="{rt - 4:.1f},{ny1 - 7:.1f} {rt:.1f},{ny1:.1f} {rt + 4:.1f},{ny1 - 7:.1f}" fill="{col["accent"]}"/>')
        parts.append(f'<text x="{(rf + rt) / 2.0:.1f}" y="{ry_arc - 4:.1f}" font-family="{col["font"]}" font-size="12.2" font-weight="700" fill="{col["accent"]}" text-anchor="middle">{_esc(rev_lbl)}</text>')

    # Down arrow Phase 1 -> Phase 2
    bridge_x = centers1[-1]
    parts.append(f'<line x1="{bridge_x:.1f}" y1="{ny1 + nh1:.1f}" x2="{bridge_x:.1f}" y2="{p2_y - 3:.1f}" stroke="{col["navy"]}" stroke-width="1.8"/>')
    parts.append(f'<polygon points="{bridge_x - 5:.1f},{p2_y - 7:.1f} {bridge_x:.1f},{p2_y:.1f} {bridge_x + 5:.1f},{p2_y - 7:.1f}" fill="{col["navy"]}"/>')

    # --- Phase 2 Container ---
    parts.append(f'<rect x="0" y="{p2_y:.1f}" width="{W:.1f}" height="{p2_h:.1f}" fill="{col["surface"]}" stroke="{col["navy"]}" stroke-width="1.2" stroke-dasharray="5,3"/>')
    p2_pill_w = min(W * 0.62, max(210.0, text_width(p2_title, 12.8) + 24.0))
    parts.append(f'<rect x="10" y="{p2_y + 8:.1f}" width="{p2_pill_w:.1f}" height="22" fill="{col["navy"]}"/>')
    parts.append(f'<text x="20" y="{p2_y + 23.5:.1f}" font-family="{col["font"]}" font-size="12.5" font-weight="700" fill="#FFFFFF">{_esc(p2_title)}</text>')

    top_n = (len(p2_steps) + 1) // 2
    top_row = p2_steps[:top_n]
    bot_row = list(reversed(p2_steps[top_n:]))  # Right-to-left cyclic flow
    cols2 = max(len(top_row), len(bot_row))
    left_m = 36.0
    gap2 = 24.0
    nw2 = (W - left_m - 14.0 - gap2 * (cols2 - 1)) / cols2
    ty2 = p2_y + 36.0
    th2 = 48.0
    by2 = p2_y + 112.0
    bh2 = 45.0

    # Top row L -> R
    for idx, st in enumerate(top_row):
        st_d = st if isinstance(st, dict) else {"title": str(st)}
        nx = left_m + idx * (nw2 + gap2)
        parts.append(f'<rect x="{nx:.1f}" y="{ty2:.1f}" width="{nw2:.1f}" height="{th2:.1f}" fill="#FFFFFF" stroke="{col["navy"]}" stroke-width="1.15"/>')
        parts.append(f'<rect x="{nx:.1f}" y="{ty2:.1f}" width="{nw2:.1f}" height="21" fill="{col["accent_soft"]}"/>')
        parts.append(_mini_icon_svg(str(st_d.get("icon") or "steps"), nx + 7.0, ty2 + 3.5, 14.0, col["navy"]))
        parts.append(f'<text x="{nx + 25.0:.1f}" y="{ty2 + 15.0:.1f}" font-family="{col["font"]}" font-size="12.5" font-weight="700" fill="{col["ink"]}">{_esc(st_d.get("title") or "")}</text>')
        parts.append(f'<text x="{nx + nw2 / 2.0:.1f}" y="{ty2 + 39.0:.1f}" font-family="{col["font"]}" font-size="12.2" fill="{col["muted"]}" text-anchor="middle">{_esc(st_d.get("note") or st_d.get("desc") or "")}</text>')
        if idx < len(top_row) - 1:
            ax = nx + nw2 + 3.0
            parts.append(f'<line x1="{ax:.1f}" y1="{ty2 + 24:.1f}" x2="{ax + gap2 - 9:.1f}" y2="{ty2 + 24:.1f}" stroke="{col["navy"]}" stroke-width="1.6"/>')
            parts.append(f'<polygon points="{ax + gap2 - 11:.1f},{ty2 + 20:.1f} {ax + gap2 - 4:.1f},{ty2 + 24:.1f} {ax + gap2 - 11:.1f},{ty2 + 28:.1f}" fill="{col["navy"]}"/>')

    # Red retry arc with opaque background mask behind label (top rightmost -> middle)
    if fail_lbl and len(top_row) >= 2:
        fx = left_m + (len(top_row) - 1) * (nw2 + gap2) + nw2 * 0.35
        tx = left_m + max(0, len(top_row) - 2) * (nw2 + gap2) + nw2 * 0.50
        my = ty2 + th2 + 14.0
        parts.append(f'<path d="M {fx:.1f} {ty2 + th2:.1f} L {fx:.1f} {my:.1f} L {tx:.1f} {my:.1f} L {tx:.1f} {ty2 + th2 + 4:.1f}" fill="none" stroke="{col["risk"]}" stroke-width="1.4" stroke-dasharray="4,2"/>')
        parts.append(f'<polygon points="{tx - 4:.1f},{ty2 + th2 + 7:.1f} {tx:.1f},{ty2 + th2:.1f} {tx + 4:.1f},{ty2 + th2 + 7:.1f}" fill="{col["risk"]}"/>')
        mw = text_width(fail_lbl, 12.2) + 16.0
        mx = (fx + tx) / 2.0
        parts.append(f'<rect x="{mx - mw / 2.0:.1f}" y="{my - 10:.1f}" width="{mw:.1f}" height="18" fill="{col["surface"]}"/>')
        parts.append(f'<text x="{mx:.1f}" y="{my + 3.5:.1f}" font-family="{col["font"]}" font-size="12.2" font-weight="700" fill="{col["risk"]}" text-anchor="middle">{_esc(fail_lbl)}</text>')

    # Down arrow rightmost top -> rightmost bottom
    dx_r = left_m + (len(top_row) - 1) * (nw2 + gap2) + nw2 * 0.80
    parts.append(f'<line x1="{dx_r:.1f}" y1="{ty2 + th2:.1f}" x2="{dx_r:.1f}" y2="{by2 - 4:.1f}" stroke="{col["navy"]}" stroke-width="1.6"/>')
    parts.append(f'<polygon points="{dx_r - 4:.1f},{by2 - 7:.1f} {dx_r:.1f},{by2:.1f} {dx_r + 4:.1f},{by2 - 7:.1f}" fill="{col["navy"]}"/>')

    # Bottom row R -> L
    for idx, st in enumerate(bot_row):
        st_d = st if isinstance(st, dict) else {"title": str(st)}
        nx = left_m + idx * (nw2 + gap2)
        is_hi = bool(st_d.get("highlight"))
        bar_c = col["accent"] if is_hi else col["navy"]
        parts.append(f'<rect x="{nx:.1f}" y="{by2:.1f}" width="{nw2:.1f}" height="{bh2:.1f}" fill="#FFFFFF" stroke="{col["navy"]}" stroke-width="1.15"/>')
        parts.append(f'<rect x="{nx:.1f}" y="{by2:.1f}" width="4" height="{bh2:.1f}" fill="{bar_c}"/>')
        parts.append(_mini_icon_svg(str(st_d.get("icon") or "check"), nx + 10.0, by2 + 6.0, 14.0, bar_c))
        parts.append(f'<text x="{nx + 28.0:.1f}" y="{by2 + 18.0:.1f}" font-family="{col["font"]}" font-size="12.5" font-weight="700" fill="{col["ink"]}">{_esc(st_d.get("title") or "")}</text>')
        parts.append(f'<text x="{nx + 12.0:.1f}" y="{by2 + 37.0:.1f}" font-family="{col["font"]}" font-size="12.2" fill="{col["muted"]}">{_esc(st_d.get("note") or st_d.get("desc") or "")}</text>')
        if idx > 0:
            ax = nx - 3.0
            parts.append(f'<line x1="{ax:.1f}" y1="{by2 + 22:.1f}" x2="{ax - gap2 + 9:.1f}" y2="{by2 + 22:.1f}" stroke="{col["navy"]}" stroke-width="1.6"/>')
            parts.append(f'<polygon points="{ax - gap2 + 11:.1f},{by2 + 18:.1f} {ax - gap2 + 4:.1f},{by2 + 22:.1f} {ax - gap2 + 11:.1f},{by2 + 26:.1f}" fill="{col["navy"]}"/>')

    # Left return arc closing Phase 2 loop
    parts.append(f'<path d="M {left_m:.1f} {by2 + 22:.1f} L 14.0 {by2 + 22:.1f} L 14.0 {ty2 + 24:.1f} L {left_m - 4:.1f} {ty2 + 24:.1f}" fill="none" stroke="{col["accent"]}" stroke-width="1.6"/>')
    parts.append(f'<polygon points="{left_m - 7:.1f},{ty2 + 20:.1f} {left_m:.1f},{ty2 + 24:.1f} {left_m - 7:.1f},{ty2 + 28:.1f}" fill="{col["accent"]}"/>')

    if has_footer:
        parts.append(f'<rect x="0" y="{foot_y:.1f}" width="{W:.1f}" height="{foot_h:.1f}" fill="{col["accent_soft"]}" stroke="{col["navy"]}" stroke-width="1.2"/>')
        parts.append(f'<rect x="0" y="{foot_y:.1f}" width="5" height="{foot_h:.1f}" fill="{col["navy"]}"/>')
        if footer_t:
            parts.append(f'<text x="14" y="{foot_y + 20:.1f}" font-family="{col["font"]}" font-size="13.2" font-weight="700" fill="{col["navy"]}">{_esc(footer_t)}</text>')
        if footer_n:
            parts.append(f'<text x="14" y="{foot_y + 40:.1f}" font-family="{col["font"]}" font-size="12.6" fill="{col["ink"]}">{_esc(footer_n)}</text>')

    parts.append("</svg>")
    return "\n".join(parts), W, H


PLAYBOOK_GENERATORS = {
    "chat_dialogue": render_chat_dialogue,
    "folder_anatomy": render_folder_anatomy,
    "two_phase_loop": render_two_phase_loop,
}
