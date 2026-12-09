"""Parameterized argument diagrams compiled to native-editable canvas_svg.

Four reusable diagram blocks carry the argument of a page so authors do not hand-write SVG
or stack text cards:

- status_track: ordered items with done / active / risk states, grouped counts, optional
  risk callout and summary figure.
- fork_paths: situation -> cause -> 2-3 alternative paths -> outcomes.
- interval_timeline: events placed by real date or day-offset intervals.
- composition_bar: parts of one whole with values and shares (sum must match total).

Each generator returns (svg_markup, width, height). Text is laid out with conservative width
estimates; a label that cannot fit its slot raises TemplateInputError instead of shrinking
below the readable size or silently truncating facts. The engine then converts the SVG to
native PowerPoint shapes and re-checks >=9pt and slot bounds.
"""
from __future__ import annotations

from datetime import date
import re
from xml.sax.saxutils import escape

from report_ppt import TemplateInputError

FONT = "Microsoft YaHei"
DEFAULT_WIDTH = 1180
_HEX = re.compile(r"#[0-9A-Fa-f]{6}")
_LEADING_PUNCT = "，。、；：！？）》」』%"


# ---------------------------------------------------------------------------
# Text measurement and wrapping
# ---------------------------------------------------------------------------

_TW_NARROW = frozenset(" .,:;|!'()[]{}iljI")
_TW_SLIM = frozenset("frt-/\\")
_TW_WIDE = frozenset("mwMW@%")
_TW_SYM_MED = frozenset("€×±≤≥–—")


def text_width(text, size, bold=False):
    """Empirical ZH/EN/DE/JA proportional text-width estimator calibrated against Windows TTF
    and Microsoft PowerPoint 16.0 COM metrics (see multilingual-text-width-calibration.md)."""
    total = 0.0
    for ch in str(text):
        cp = ord(ch)
        if cp < 128 or (0x00C0 <= cp <= 0x024F) or ch in _TW_SYM_MED:
            if ch in _TW_NARROW:
                total += 0.31
            elif ch in _TW_SLIM:
                total += 0.42
            elif ch in _TW_WIDE:
                total += 0.86
            elif ch.isupper() or ch.isdigit() or ch in _TW_SYM_MED:
                total += 0.62
            else:
                total += 0.54
        elif 0xFF61 <= cp <= 0xFF9F:
            # Half-width Japanese Katakana
            total += 0.54
        else:
            total += 1.0
    return total * size * (1.05 if bold else 1.0)


def _greedy(tokens, size, max_w, bold):
    lines, cur = [], ""
    for tok in tokens:
        if not cur.strip() or text_width(cur + tok, size, bold) <= max_w:
            cur += tok
        else:
            lines.append(cur.rstrip())
            cur = tok.lstrip()
    if cur.strip():
        lines.append(cur.rstrip())
    for i in range(1, len(lines)):
        while lines[i] and lines[i][0] in _LEADING_PUNCT:
            lines[i - 1] += lines[i][0]
            lines[i] = lines[i][1:]
    return [line for line in lines if line]


def wrap(text, size, max_w, max_lines, where, bold=False):
    """Wrap into at most max_lines balanced lines; honors explicit newlines and never truncates facts."""
    text = str(text).strip()
    if not text:
        return []
    if "\n" in text:
        out = []
        for seg in text.split("\n"):
            seg = seg.strip()
            if not seg:
                continue
            rem = max_lines - len(out)
            if rem <= 0:
                raise TemplateInputError(
                    f"{where}: {text!r} needs more than {max_lines} line(s) at {size}px within {int(max_w)}px; "
                    "diagram labels must be short phrases - shorten the text or move detail into speaker notes"
                )
            out.extend(wrap(seg, size, max_w, rem, where, bold=bold))
        return out
    tokens = re.findall(r"[A-Za-z0-9.,:%+\-/#]+|\s+|.", text)
    lines = _greedy(tokens, size, max_w, bold)
    if len(lines) > 1:
        # Balance line lengths so the last line is not a one-character orphan.
        target = text_width(text, size, bold) / len(lines)
        trial = target
        while trial < max_w:
            balanced = _greedy(tokens, size, trial, bold)
            if len(balanced) == len(lines):
                lines = balanced
                break
            trial += size / 2
    if len(lines) > max_lines or any(text_width(l, size, bold) > max_w + size for l in lines):
        raise TemplateInputError(
            f"{where}: {text!r} needs more than {max_lines} line(s) at {size}px within {int(max_w)}px; "
            "diagram labels must be short phrases - shorten the text or move detail into speaker notes")
    return lines


# ---------------------------------------------------------------------------
# Colors and SVG writer
# ---------------------------------------------------------------------------

def _tint(hex_color, ratio):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    mix = lambda c: round(c + (255 - c) * ratio)
    return f"#{mix(r):02X}{mix(g):02X}{mix(b):02X}"


def _ink(hex_color):
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lum = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    y = 0.2126 * lum(r) + 0.7152 * lum(g) + 0.0722 * lum(b)
    return "#FFFFFF" if (1.05 / (y + 0.05)) >= ((y + 0.05) / 0.05) else "#000000"


def diagram_colors(dark=None, accent=None, risk=None):
    ok = lambda v, d: v if isinstance(v, str) and _HEX.fullmatch(v) else d
    dark = ok(dark, "#333F48")
    risk = ok(risk, "#CB333B")
    return {
        "ink": "#000000", "dark": dark, "muted": "#505050", "soft": "#7F7F7F",
        "line": "#BFBFBF", "rule": "#D9D9D9", "surface": "#F2F2F2", "white": "#FFFFFF",
        "risk": risk, "risk_soft": _tint(risk, 0.88), "accent": ok(accent, "#0077C8"),
        "ramp": [dark, "#6B7780", "#A3ABB1", "#D0D4D7", "#E8EAEC", "#F4F5F6"],
    }


class _Svg:
    def __init__(self, width, prefix):
        self.w = width
        self.prefix = prefix
        self.parts = []
        self.n = 0
        self.h = 0.0

    def _id(self, tag):
        self.n += 1
        return f"{self.prefix}-{tag}{self.n}"

    def _grow(self, y):
        self.h = max(self.h, y)

    def rect(self, x, y, w, h, fill, *, stroke=None, sw=1.5, rx=6, dash=None, tag="box"):
        attrs = f'x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}"'
        if stroke:
            attrs += f' stroke="{stroke}" stroke-width="{sw}"'
        if dash:
            attrs += f' stroke-dasharray="{dash}"'
        self.parts.append(f'<rect id="{self._id(tag)}" {attrs}/>')
        self._grow(y + h)

    def line(self, x1, y1, x2, y2, stroke, *, sw=2, dash=None, tag="ln"):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(f'<line id="{self._id(tag)}" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                          f'stroke="{stroke}" stroke-width="{sw}"{extra}/>')
        self._grow(max(y1, y2))

    def path(self, d, stroke, *, sw=2.5, tag="pa"):
        self.parts.append(f'<path id="{self._id(tag)}" d="{d}" fill="none" stroke="{stroke}" stroke-width="{sw}"/>')

    def arrow_head(self, x, y, color, *, tag="ah"):
        self.parts.append(f'<polygon id="{self._id(tag)}" points="{x - 13:.1f},{y - 7:.1f} {x:.1f},{y:.1f} '
                          f'{x - 13:.1f},{y + 7:.1f}" fill="{color}"/>')

    def circle(self, cx, cy, r, fill, *, stroke=None, sw=3, tag="c"):
        extra = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        self.parts.append(f'<circle id="{self._id(tag)}" cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{fill}"{extra}/>')
        self._grow(cy + r)

    def icon(self, name, cx, cy, size, color, *, badge_fill=None, badge_stroke=None, badge_rx=None, badge_pad=5):
        attrs = f'name="{escape(str(name))}" cx="{cx:.1f}" cy="{cy:.1f}" size="{size:.1f}" color="{escape(str(color))}"'
        if badge_fill:
            attrs += f' badge-fill="{escape(str(badge_fill))}" badge-pad="{badge_pad:.1f}"'
        if badge_stroke:
            attrs += f' badge-stroke="{escape(str(badge_stroke))}"'
        if badge_rx is not None:
            attrs += f' badge-rx="{badge_rx:.1f}"'
        self.parts.append(f'<icon id="{self._id("ic")}" {attrs}/>')
        self._grow(cy + size / 2.0 + (badge_pad if badge_fill else 0))

    def text(self, x, y, value, size, fill, *, bold=False, anchor="start", tag="t"):
        weight = ' font-weight="700"' if bold else ""
        self.parts.append(f'<text id="{self._id(tag)}" x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}"'
                          f'{weight} fill="{fill}" text-anchor="{anchor}" dominant-baseline="middle">'
                          f'{escape(str(value))}</text>')
        self._grow(y + size * 0.7)

    def markup(self, bottom_pad=6):
        height = int(round(self.h + bottom_pad))
        body = "\n  ".join(self.parts)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {height}">\n  {body}\n</svg>',
                self.w, height)


def _width(spec, min_w=300):
    w = spec.get("canvas_width", DEFAULT_WIDTH)
    if not isinstance(w, (int, float)) or not min_w <= w <= 1600:
        raise TemplateInputError(f"canvas_width must be a number between {min_w} and 1600 (slot width in px)")
    return int(w)


def _items(spec, key, lo, hi, where):
    value = spec.get(key)
    if not isinstance(value, list) or not lo <= len(value) <= hi:
        raise TemplateInputError(f"{where}: {key} requires {lo}..{hi} items")
    for i, item in enumerate(value):
        if not isinstance(item, dict):
            raise TemplateInputError(f"{where}: {key}[{i}] must be an object")
    return value


def _fmt(value):
    if isinstance(value, (int, float)) and float(value).is_integer():
        return f"{int(value):,}"
    return f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)


# ---------------------------------------------------------------------------
# status_track
# ---------------------------------------------------------------------------

_STATUS = {"done": "done", "completed": "done", "active": "active", "in_progress": "active",
           "on_track": "active", "risk": "risk", "delayed": "risk", "blocked": "risk", "lagging": "risk"}


def _status_track_vertical(spec, items, statuses, names, unit, colors, W, where):
    svg = _Svg(W, spec.get("_prefix", "st"))
    tone = {"done": colors["dark"], "active": colors["muted"], "risk": colors["risk"]}
    counts = {k: sum(1 for s in statuses if s == k) for k in ("done", "active", "risk")}
    y = 14.0
    summary = spec.get("summary")
    if summary and isinstance(summary, dict) and summary.get("value"):
        val_txt = str(summary["value"])
        lbl_txt = str(summary.get("label", ""))
        svg.text(4, y + 10, val_txt, 24, colors["ink"], bold=True, tag="sv")
        if lbl_txt:
            vx = 14 + text_width(val_txt, 24, True)
            lbl_lines = wrap(lbl_txt, 14, max(80.0, W - vx - 4), 2, f"{where}.summary.label")
            for k, ln in enumerate(lbl_lines):
                svg.text(vx, y + 8 + k * 18, ln, 14, colors["muted"], tag="sl")
        y += 38.0
    else:
        parts = [f"{names[k]} {counts[k]}{unit}" for k in ("done", "active", "risk") if counts[k] > 0]
        hdr = " · ".join(parts)
        svg.text(4, y + 6, hdr, 15, colors["dark"], bold=True, tag="grp")
        y += 28.0
    svg.line(0, y, W, y, colors["rule"], sw=1, tag="hr")
    y += 22.0

    rx = 22.0
    text_x = 52.0
    max_tw = max(140.0, W - text_x - 8)
    centers = []
    rows = []
    for i, it in enumerate(items):
        risk = statuses[i] == "risk"
        note_str = str(it["note"]).strip() if it.get("note") else ""
        note_w = text_width(note_str, 14, True) + 14 if note_str else 0.0
        lines = wrap(it["label"], 15, max(100.0, max_tw - note_w), 2, f"{where}.items[{i}].label", bold=risk)
        rh = max(42.0, len(lines) * 21 + 16)
        cy = y + rh / 2
        centers.append(cy)
        rows.append((i, statuses[i], lines, note_str, y, rh, cy))
        y += rh + 6.0

    for i in range(1, len(centers)):
        st = statuses[i]
        if st == "risk":
            svg.line(rx, centers[i - 1], rx, centers[i], colors["risk"], sw=3, dash="6 4", tag="trk")
        else:
            svg.line(rx, centers[i - 1], rx, centers[i], colors["dark"] if st == "done" else "#B0B7BF", sw=4, tag="trk")

    for i, st, lines, note_str, y0, rh, cy in rows:
        if st == "risk":
            svg.rect(42, y0, W - 42, rh, colors["risk_soft"], stroke=colors["risk"], sw=1, rx=4, tag="rbg")
            svg.circle(rx, cy, 14, colors["risk"], tag="nd")
            svg.text(rx, cy + 0.5, "!", 18, colors["white"], bold=True, anchor="middle", tag="mk")
        elif st == "done":
            svg.circle(rx, cy, 13, colors["dark"], tag="nd")
            svg.path(f"M{rx - 6:.1f} {cy} L{rx - 2:.1f} {cy + 4.5} L{rx + 6.5:.1f} {cy - 4.5}", colors["white"], sw=2.4, tag="ck")
        else:
            svg.circle(rx, cy, 13, colors["white"], stroke=colors["muted"], sw=2.5, tag="nd")
            svg.circle(rx, cy, 4.5, colors["muted"], tag="dot")
        ty = cy - (len(lines) - 1) * 10.5
        for ln in lines:
            svg.text(text_x, ty, ln, 15, colors["risk"] if st == "risk" else colors["dark"], bold=(st == "risk"), tag="lb")
            ty += 21.0
        if note_str:
            svg.text(W - 8, cy, note_str, 14, colors["risk"] if st == "risk" else colors["muted"], bold=True, anchor="end", tag="nt")

    callout = spec.get("callout")
    if callout and isinstance(callout, dict) and callout.get("title"):
        y += 8.0
        ct = wrap(callout["title"], 15, W - 28, 2, f"{where}.callout.title", bold=True)
        cb = [l for k, line in enumerate(callout.get("lines", [])) for l in wrap(line, 14, W - 28, 2, f"{where}.callout.lines[{k}]")]
        bh = 16 + len(ct) * 21 + (6 if cb else 0) + len(cb) * 20 + 10
        svg.rect(0, y, W, bh, colors["white"], stroke=colors["risk"], sw=1.2, rx=4, tag="cb")
        svg.rect(0, y, 5, bh, colors["risk"], rx=0, tag="cbar")
        cy = y + 18
        for ln in ct:
            svg.text(16, cy, ln, 15, colors["risk"], bold=True, tag="ct")
            cy += 21
        if cb:
            cy += 4
            for ln in cb:
                svg.text(16, cy, ln, 14, colors["dark"], tag="cl")
                cy += 20
    return svg.markup(bottom_pad=8)


def status_track_svg(spec, colors, where="status_track"):
    items = _items(spec, "items", 3, 10, where)
    W = _width(spec)
    unit = spec.get("unit", "项")
    names = {"done": "已完成", "active": "推进中", "risk": "滞后", **(spec.get("group_labels") or {})}
    statuses = []
    for i, it in enumerate(items):
        st = _STATUS.get(str(it.get("status", "")).lower())
        if st is None:
            raise TemplateInputError(f"{where}: items[{i}].status must be done / active / risk")
        if not isinstance(it.get("label"), str) or not it["label"].strip():
            raise TemplateInputError(f"{where}: items[{i}].label is required")
        statuses.append(st)
    orient = spec.get("orientation", "auto")
    if orient not in {"auto", "horizontal", "vertical"}:
        raise TemplateInputError(f"{where}: orientation must be auto / horizontal / vertical")
    if orient == "vertical" or (orient == "auto" and W <= 560):
        return _status_track_vertical(spec, items, statuses, names, unit, colors, W, where)
    n = len(items)
    tone = {"done": colors["dark"], "active": colors["muted"], "risk": colors["risk"]}

    def layout(margin):
        step = (W - 2 * margin) / (n - 1)
        max_w = max(80.0, step - 14)
        blocks = []
        for i, it in enumerate(items):
            lines = wrap(it["label"], 18, max_w, 2, f"{where}.items[{i}].label", bold=statuses[i] == "risk")
            note = wrap(it["note"], 18, max_w, 1, f"{where}.items[{i}].note", bold=True) if it.get("note") else []
            blocks.append((lines, note))
        return step, blocks

    step, blocks = layout(60)
    edge = max(max(text_width(l, 18, True) for l in blocks[k][0] + blocks[k][1]) / 2 for k in (0, n - 1))
    margin = max(40.0, edge + 6)
    step, blocks = layout(margin)
    xs = [margin + i * step for i in range(n)]
    svg = _Svg(W, spec.get("_prefix", "st"))

    runs, start = [], 0
    for i in range(1, n + 1):
        if i == n or statuses[i] != statuses[start]:
            runs.append((statuses[start], start, i - 1))
            start = i
    for st, a, b in runs:
        half = min(34.0, step / 2 - 8)
        x0, x1 = xs[a] - half, xs[b] + half
        label = f"{names[st]} {b - a + 1} {unit}"
        cx = min(max((x0 + x1) / 2, text_width(label, 18, True) / 2), W - text_width(label, 18, True) / 2)
        svg.text(cx, 34, label, 18, tone[st], bold=True, anchor="middle", tag="grp")
        svg.line(x0, 64, x1, 64, tone[st], sw=1.5, tag="br")
        svg.line(x0, 64, x0, 76, tone[st], sw=1.5, tag="br")
        svg.line(x1, 64, x1, 76, tone[st], sw=1.5, tag="br")

    ty = 130
    for i in range(1, n):
        st = statuses[i]
        if st == "risk":
            svg.line(xs[i - 1], ty, xs[i], ty, colors["risk"], sw=4, dash="8 6", tag="trk")
        else:
            svg.line(xs[i - 1], ty, xs[i], ty, colors["dark"] if st == "done" else "#A6A6A6", sw=6, tag="trk")
    for i, x in enumerate(xs):
        st = statuses[i]
        if st == "done":
            svg.circle(x, ty, 20, colors["dark"], tag="nd")
            svg.path(f"M{x - 9:.1f} {ty} L{x - 3:.1f} {ty + 7} L{x + 10:.1f} {ty - 7}", colors["white"], sw=3, tag="ck")
        elif st == "active":
            svg.circle(x, ty, 20, colors["white"], stroke=colors["muted"], tag="nd")
            svg.circle(x, ty, 7, colors["muted"], tag="dot")
        else:
            svg.circle(x, ty, 22, colors["risk"], tag="nd")
            svg.text(x, ty + 1, "!", 24, colors["white"], bold=True, anchor="middle", tag="mk")

    label_bottom = 0.0
    for i, (lines, note) in enumerate(blocks):
        y = 182
        risk = statuses[i] == "risk"
        for line in lines:
            svg.text(xs[i], y, line, 18, colors["risk"] if risk else colors["dark"], bold=risk, anchor="middle", tag="lb")
            y += 26
        for line in note:
            svg.text(xs[i], y, line, 18, colors["ink"], bold=True, anchor="middle", tag="nt")
            y += 26
        label_bottom = max(label_bottom, y - 13)

    top = label_bottom + 40
    callout = spec.get("callout")
    summary = spec.get("summary")
    box_x = W
    if callout:
        if not isinstance(callout, dict) or not callout.get("title"):
            raise TemplateInputError(f"{where}: callout requires title")
        target = callout.get("target")
        if target is None:
            target = next((i for i, s in enumerate(statuses) if s == "risk"), n - 1)
        if not isinstance(target, int) or not 0 <= target < n:
            raise TemplateInputError(f"{where}: callout.target must be an item index")
        box_w = min(460.0, W * 0.42)
        title = wrap(callout["title"], 20, box_w - 48, 2, f"{where}.callout.title", bold=True)
        body = []
        for k, line in enumerate(callout.get("lines", [])):
            body.extend(wrap(line, 17, box_w - 48, 2, f"{where}.callout.lines[{k}]"))
        box_h = 26 + len(title) * 28 + (10 if body else 0) + len(body) * 30 + 14
        box_x = min(max(0.0, xs[target] - box_w + 60), W - box_w)
        link_x = xs[target] if box_x + 20 <= xs[target] <= box_x + box_w - 20 else box_x + box_w / 2
        svg.line(link_x, label_bottom + 8, link_x, top, colors["risk"], sw=1.5, dash="4 4", tag="lk")
        svg.rect(box_x, top, box_w, box_h, colors["white"], stroke=colors["risk"], tag="cb")
        svg.rect(box_x, top, 6, box_h, colors["risk"], rx=0, tag="cbar")
        y = top + 30
        for line in title:
            svg.text(box_x + 28, y, line, 20, colors["risk"], bold=True, tag="ct")
            y += 28
        y += 10 if body else 0
        for line in body:
            svg.text(box_x + 28, y, line, 17, colors["dark"], tag="cl")
            y += 30
    if summary:
        if not isinstance(summary, dict) or "value" not in summary:
            raise TemplateInputError(f"{where}: summary requires value")
        value = str(summary["value"])
        label = summary.get("label", "")
        sw_ = max(text_width(value, 60, True), text_width(label, 18))
        sx = max(0.0, xs[0] - 20)
        if sx + sw_ + 40 > box_x:
            raise TemplateInputError(f"{where}: summary overlaps the callout; drop one or shorten them")
        svg.text(sx, top + 44, value, 60, colors["ink"], bold=True, tag="sv")
        if label:
            svg.text(sx, top + 100, label, 18, colors["muted"], tag="sl")
    return svg.markup()


# ---------------------------------------------------------------------------
# fork_paths
# ---------------------------------------------------------------------------

_TONES = {"risk", "recommend", "neutral"}


def fork_paths_svg(spec, colors, where="fork_paths"):
    W = _width(spec, min_w=640)
    src = spec.get("source")
    if not isinstance(src, dict) or not src.get("label"):
        raise TemplateInputError(f"{where}: source requires label")
    cause = spec.get("cause")
    paths = _items(spec, "paths", 2, 3, where)
    headers = spec.get("headers")
    compact = W < 1050
    if not compact:
        src_w = 240.0
        cause_gap, branch_gap, out_gap = 54.0, 80.0, 54.0
        if cause:
            if not isinstance(cause, dict) or not cause.get("title"):
                raise TemplateInputError(f"{where}: cause requires title")
            cause_x, cause_w = src_w + cause_gap, 186.0
            fork_x = cause_x + cause_w
        else:
            fork_x = src_w
        branch_x = fork_x + branch_gap
        path_w = 300.0 if cause else 340.0
        out_x = branch_x + path_w + out_gap
        out_w = W - out_x
    else:
        if cause:
            if not isinstance(cause, dict) or not cause.get("title"):
                raise TemplateInputError(f"{where}: cause requires title")
            cause_gap, branch_gap, out_gap = 34.0, 48.0, 34.0
            avail = W - cause_gap - branch_gap - out_gap
            src_w, cause_w, path_w = avail * 0.21, avail * 0.17, avail * 0.36
            cause_x = src_w + cause_gap
            fork_x = cause_x + cause_w
        else:
            branch_gap, out_gap = 48.0, 36.0
            avail = W - branch_gap - out_gap
            src_w, path_w = avail * 0.24, avail * 0.45
            fork_x = src_w
        branch_x = fork_x + branch_gap
        out_x = branch_x + path_w + out_gap
        out_w = W - out_x
    if out_w < 130:
        raise TemplateInputError(f"{where}: canvas too narrow for fork_paths; widen split ratio or use full slide width")
    t_sz = 16 if compact else 18
    p_sz = 14 if compact else 16
    o_sz = 16 if compact else 19
    sl_sz = 15 if compact else 17
    sd_sz = 14 if compact else 15
    svg = _Svg(W, spec.get("_prefix", "fk"))
    top = 10.0
    if headers:
        cols = [src_w / 2] + ([cause_x + cause_w / 2] if cause else []) + [branch_x + path_w / 2, out_x + out_w / 2]
        if not isinstance(headers, list) or len(headers) != len(cols):
            raise TemplateInputError(f"{where}: headers needs {len(cols)} entries")
        for k, (cx, h) in enumerate(zip(cols, headers)):
            wrap(h, 15 if compact else 16, 220, 1, f"{where}.headers[{k}]")
            svg.text(cx, 16, h, 15 if compact else 16, colors["soft"], anchor="middle", tag="hd")
        svg.line(0, 34, W, 34, colors["rule"], sw=1, tag="hr")
        top = 50.0 if compact else 54.0

    plans = []
    for i, p in enumerate(paths):
        tone = p.get("tone", "neutral")
        if tone not in _TONES:
            raise TemplateInputError(f"{where}: paths[{i}].tone must be risk / recommend / neutral")
        tag = p.get("tag")
        tag_w = text_width(tag, 14, True) + 18 if tag else 0
        title = wrap(p.get("title", ""), t_sz, path_w - 32 - tag_w, 1, f"{where}.paths[{i}].title", bold=True)
        points = [wrap(pt, p_sz, path_w - 42, 2, f"{where}.paths[{i}].points[{k}]") for k, pt in enumerate(p.get("points", []))]
        outcome = wrap(p.get("outcome", ""), o_sz, out_w - 24, 3, f"{where}.paths[{i}].outcome", bold=True)
        lh = 21 if compact else 24
        h = 42 + 16 + sum(len(pl) * lh + 10 for pl in points) + 6
        h = max(h, 110.0 if compact else 120.0)
        out_h = max(92.0 if compact else 100.0, len(outcome) * (26 if compact else 32) + 34)
        plans.append((tone, tag, tag_w, title, points, outcome, h, out_h))

    gap = 28.0 if compact else 40.0
    cursor = top
    centers = []
    for plan in plans:
        h, out_h = plan[6], plan[7]
        block = max(h, out_h)
        centers.append(cursor + block / 2)
        cursor += block + gap
    mid = (top + cursor - gap) / 2

    s_label = wrap(src["label"], sl_sz, src_w - 20, 2, f"{where}.source.label")
    details = src.get("detail") or []
    details = [details] if isinstance(details, str) else details
    s_detail = [l for k, d in enumerate(details) for l in wrap(d, sd_sz, src_w - 20, 2, f"{where}.source.detail[{k}]")]
    has_value = "value" in src
    value_size = 38 if compact else 52
    if has_value:
        vw = text_width(_fmt(src["value"]), value_size, True) + (text_width(src.get("unit", ""), 18 if compact else 20) + 8 if src.get("unit") else 0)
        if vw > src_w - 20:
            value_size = 30 if compact else 40
    has_src_icon = bool(src.get("icon"))
    src_h = max(145.0 if compact else 160.0, (36 if has_src_icon else 0) + 30 + len(s_label) * 22 + (62 if has_value else 0) + len(s_detail) * 23 + 16)
    src_y = max(top, mid - src_h / 2)
    svg.rect(0, src_y, src_w, src_h, colors["surface"], tag="src")
    y = src_y + 30
    if has_src_icon:
        svg.icon(src["icon"], src_w / 2, src_y + 28, 22, colors["accent"], badge_fill=colors["white"], badge_stroke=colors["rule"], badge_pad=6)
        y = src_y + 62
    for line in s_label:
        svg.text(src_w / 2, y, line, sl_sz, colors["muted"], anchor="middle", tag="sl")
        y += 22
    if has_value:
        y += 26 if compact else 30
        value = _fmt(src["value"])
        unit = src.get("unit", "")
        u_sz = 16 if compact else 20
        vw = text_width(value, value_size, True)
        uw = text_width(unit, u_sz) + 6 if unit else 0
        vx = (src_w - vw - uw) / 2 + vw
        svg.text(vx, y, value, value_size, colors["ink"], bold=True, anchor="end", tag="sv")
        if unit:
            svg.text(vx + 6, y + 6, unit, u_sz, colors["dark"], tag="su")
        y += 36 if compact else 42
    for line in s_detail:
        svg.text(src_w / 2, y, line, sd_sz, colors["muted"], anchor="middle", tag="sd")
        y += 22 if compact else 26

    if cause:
        svg.line(src_w, mid, cause_x - 12, mid, colors["dark"], sw=2.5, tag="a0")
        svg.arrow_head(cause_x, mid, colors["dark"])
        cz_sz = 16 if compact else 19
        c_title = wrap(cause["title"], cz_sz, cause_w - 18, 3, f"{where}.cause.title", bold=True)
        c_note = wrap(cause["note"], 14 if compact else 16, cause_w - 18, 2, f"{where}.cause.note") if cause.get("note") else []
        c_h = 26 + len(c_title) * (24 if compact else 28) + len(c_note) * (22 if compact else 26) + 14
        c_y = mid - c_h / 2
        svg.rect(cause_x, c_y, cause_w, c_h, colors["white"], stroke=colors["muted"], dash="6 4", tag="cz")
        y = c_y + 28
        for line in c_title:
            svg.text(cause_x + cause_w / 2, y, line, cz_sz, colors["ink"], bold=True, anchor="middle", tag="ct")
            y += 24 if compact else 28
        for line in c_note:
            svg.text(cause_x + cause_w / 2, y + 3, line, 14 if compact else 16, colors["risk"], anchor="middle", tag="cn")
            y += 22 if compact else 26

    elbow = fork_x + (22 if compact else 36)
    for i, (tone, tag, tag_w, title, points, outcome, h, out_h) in enumerate(plans):
        cy = centers[i]
        stroke = colors["risk"] if tone == "risk" else colors["dark"]
        svg.path(f"M{fork_x:.1f} {mid:.1f} H{elbow:.1f} V{cy:.1f} H{branch_x - 12:.1f}", stroke, tag="fk")
        svg.arrow_head(branch_x, cy, stroke)
        py = cy - h / 2
        if tone == "recommend":
            svg.rect(branch_x, py, path_w, h, colors["white"], stroke=colors["dark"], tag="pb")
            svg.rect(branch_x, py, path_w, 42, colors["dark"], tag="ph")
            svg.rect(branch_x, py + 30, path_w, 12, colors["dark"], rx=0, tag="phs")
            title_color = colors["white"]
        else:
            svg.rect(branch_x, py, path_w, h, colors["white"], stroke=stroke, tag="pb")
            title_color = colors["risk"] if tone == "risk" else colors["dark"]
        p_icon = paths[i].get("icon")
        tx_offset = 42 if p_icon else 16
        if p_icon:
            ic_col = colors["white"] if tone == "recommend" else (colors["risk"] if tone == "risk" else colors["accent"])
            svg.icon(p_icon, branch_x + 24, py + 22, 18, ic_col)
        for line in title:
            svg.text(branch_x + tx_offset, py + 22, line, t_sz, title_color, bold=True, tag="pt")
        if tag:
            tx = branch_x + path_w - 12 - tag_w
            svg.rect(tx, py + 9, tag_w, 24, colors["accent"], rx=4, tag="tg")
            svg.text(tx + tag_w / 2, py + 21, tag, 14, _ink(colors["accent"]), bold=True, anchor="middle", tag="tgt")
        y = py + 42 + 26
        lh = 21 if compact else 24
        for pl in points:
            svg.rect(branch_x + 16, y - 4, 6, 6, colors["dark"], rx=0, tag="bu")
            for line in pl:
                svg.text(branch_x + 32, y, line, p_sz, colors["dark"], tag="pp")
                y += lh
            y += 10
        svg.line(branch_x + path_w, cy, out_x - 12, cy, stroke, sw=2.5, tag="ao")
        svg.arrow_head(out_x, cy, stroke)
        oy = cy - out_h / 2
        if tone == "risk":
            fill, ink = colors["risk_soft"], colors["risk"]
        elif tone == "recommend":
            fill, ink = colors["dark"], colors["white"]
        else:
            fill, ink = colors["surface"], colors["dark"]
        svg.rect(out_x, oy, out_w, out_h, fill, tag="ob")
        step_o = 26 if compact else 32
        y = cy - (len(outcome) - 1) * (step_o / 2)
        for line in outcome:
            svg.text(out_x + out_w / 2, y, line, o_sz, ink, bold=True, anchor="middle", tag="ot")
            y += step_o
    return svg.markup()


# ---------------------------------------------------------------------------
# interval_timeline
# ---------------------------------------------------------------------------

def _interval_timeline_vertical(spec, events, ts, colors, W, where):
    svg = _Svg(W, spec.get("_prefix", "tl"))
    tx = 46.0
    max_tw = max(140.0, W - tx - 8)
    max_h = spec.get("_max_height")
    compact = isinstance(max_h, (int, float)) and float(max_h) < 340.0
    line_step = 19.0 if compact else 22.0
    ev_gap = 10.0 if compact else 16.0
    blocks = []
    for i, e in enumerate(events):
        if not e.get("label"):
            raise TemplateInputError(f"{where}: events[{i}].label (display time) is required")
        lines = [("label", l) for l in wrap(e["label"], 15 if compact else 16, max_tw, 1, f"{where}.events[{i}].label", bold=True)]
        action_txt = e.get("action", "")
        owner_txt = e.get("owner", "")
        if compact and action_txt and owner_txt:
            lines += [("action", l) for l in wrap(f"{action_txt} · {owner_txt}", 14, max_tw, 2, f"{where}.events[{i}].action")]
        else:
            lines += [("action", l) for l in wrap(action_txt, 15, max_tw, 2, f"{where}.events[{i}].action")]
            lines += [("owner", l) for l in wrap(owner_txt, 14, max_tw, 1, f"{where}.events[{i}].owner")]
        bh = len(lines) * line_step + (8 if compact else 12)
        blocks.append((e, lines, bh))
    span = ts[-1] - ts[0]
    min_total = min(320.0, max(160.0, float(max_h) - 18.0)) if compact else 320.0
    gap_pad = 16.0 if compact else 36.0
    total_h = max(min_total, sum(b[2] for b in blocks) + gap_pad * (len(blocks) - 1))
    y0 = 18.0 if compact else 26.0
    raw_ys = [y0 + (t - ts[0]) / span * max(40.0, total_h - (46.0 if compact else 64.0)) for t in ts]
    ys = []
    for i, ry in enumerate(raw_ys):
        if i == 0:
            ys.append(ry)
        else:
            prev_h = blocks[i - 1][2]
            ys.append(max(ry, ys[-1] + prev_h + ev_gap))
    spine_x = 18.0
    end_y = ys[-1] + blocks[-1][2] + 6.0
    svg.line(spine_x, 12, spine_x, end_y - 10, colors["line"], sw=3, tag="ax")
    svg.parts.append(f'<polygon id="{svg._id("axh")}" points="{spine_x - 6:.1f},{end_y - 12:.1f} '
                     f'{spine_x + 6:.1f},{end_y - 12:.1f} {spine_x:.1f},{end_y:.1f}" fill="{colors["line"]}"/>')
    for (e, lines, bh), y in zip(blocks, ys):
        emph = bool(e.get("emphasis"))
        node = colors["accent"] if emph else colors["dark"]
        cy = y + 8
        svg.circle(spine_x, cy, 8 if compact else 9, node, tag="nd")
        svg.line(spine_x + (8 if compact else 9), cy, tx - 8, cy, node, sw=1.5, tag="stem")
        cur_y = y + 8
        for kind, text in lines:
            if kind == "label":
                svg.text(tx, cur_y, text, 15 if compact else 16, colors["accent"] if emph else colors["ink"], bold=True, tag="tl")
            elif kind == "action":
                svg.text(tx, cur_y, text, 14 if compact else 15, colors["dark"], tag="ta")
            else:
                svg.text(tx, cur_y, text, 14, colors["muted"], tag="to")
            cur_y += line_step
    return svg.markup(bottom_pad=8)


def interval_timeline_svg(spec, colors, where="interval_timeline"):
    events = _items(spec, "events", 2, 8, where)
    W = _width(spec)
    kinds = {("date" in e, "offset" in e) for e in events}
    if kinds == {(True, False)}:
        try:
            ts = [date.fromisoformat(str(e["date"])).toordinal() for e in events]
        except ValueError as exc:
            raise TemplateInputError(f"{where}: event date must be YYYY-MM-DD") from exc
    elif kinds == {(False, True)}:
        if not all(isinstance(e["offset"], (int, float)) for e in events):
            raise TemplateInputError(f"{where}: event offset must be a number of days")
        ts = [float(e["offset"]) for e in events]
    else:
        raise TemplateInputError(f"{where}: every event needs either date (YYYY-MM-DD) or offset (days), not a mix")
    if any(b < a for a, b in zip(ts, ts[1:])) or ts[-1] == ts[0]:
        raise TemplateInputError(f"{where}: events must be in time order and span a nonzero interval")
    orient = spec.get("orientation", "auto")
    if orient not in {"auto", "horizontal", "vertical"}:
        raise TemplateInputError(f"{where}: orientation must be auto / horizontal / vertical")
    if orient == "vertical" or (orient == "auto" and W <= 560):
        return _interval_timeline_vertical(spec, events, ts, colors, W, where)
    x0, x1 = 60.0, W - 90.0
    xs = [x0 + (t - ts[0]) / (ts[-1] - ts[0]) * (x1 - x0) for t in ts]
    blocks = []
    for i, e in enumerate(events):
        if not e.get("label"):
            raise TemplateInputError(f"{where}: events[{i}].label (display time) is required")
        lines = [("label", l) for l in wrap(e["label"], 18, 300, 1, f"{where}.events[{i}].label", bold=True)]
        lines += [("action", l) for l in wrap(e.get("action", ""), 16, 300, 2, f"{where}.events[{i}].action")]
        lines += [("owner", l) for l in wrap(e.get("owner", ""), 15, 300, 1, f"{where}.events[{i}].owner")]
        width = max(text_width(t, 18 if k == "label" else 16, k == "label") for k, t in lines)
        if xs[i] - 12 + width <= W - 4:
            left, anchor = xs[i] - 12, "start"
        else:
            left, anchor = xs[i] + 12 - width, "end"
        blocks.append({"lines": lines, "left": left, "right": left + width, "anchor": anchor})
    last = {"above": -1e9, "below": -1e9}
    for i, b in enumerate(blocks):
        for side in ("above", "below"):
            if b["left"] >= last[side] + 16:
                b["side"] = side
                last[side] = b["right"]
                break
        else:
            raise TemplateInputError(f"{where}: events[{i}] label collides with neighbours; shorten labels or merge close events")
    line_h = 26
    above_h = max([len(b["lines"]) * line_h for b in blocks if b["side"] == "above"] or [0])
    axis_y = 20 + above_h + 30
    svg = _Svg(W, spec.get("_prefix", "tl"))
    svg.line(30, axis_y, W - 40, axis_y, colors["line"], sw=3, tag="ax")
    svg.parts.append(f'<polygon id="{svg._id("axh")}" points="{W - 42:.1f},{axis_y - 7:.1f} {W - 28:.1f},{axis_y:.1f} '
                     f'{W - 42:.1f},{axis_y + 7:.1f}" fill="{colors["line"]}"/>')
    for i, (e, b) in enumerate(zip(events, blocks)):
        x = xs[i]
        emph = bool(e.get("emphasis"))
        node = colors["accent"] if emph else colors["dark"]
        svg.circle(x, axis_y, 12, node, tag="nd")
        tx = b["left"] if b["anchor"] == "start" else b["right"]
        if b["side"] == "above":
            y = axis_y - 30 - (len(b["lines"]) - 1) * line_h - 8
            svg.line(x, y + (len(b["lines"]) - 1) * line_h + 14, x, axis_y - 12, node, sw=1.5, tag="stem")
        else:
            y = axis_y + 44
            svg.line(x, axis_y + 12, x, y - 14, node, sw=1.5, tag="stem")
        for kind, text in b["lines"]:
            if kind == "label":
                svg.text(tx, y, text, 18, colors["accent"] if emph else colors["ink"], bold=True, anchor=b["anchor"], tag="tl")
            elif kind == "action":
                svg.text(tx, y, text, 16, colors["dark"], anchor=b["anchor"], tag="ta")
            else:
                svg.text(tx, y, text, 15, colors["muted"], anchor=b["anchor"], tag="to")
            y += line_h
    return svg.markup()


# ---------------------------------------------------------------------------
# composition_bar
# ---------------------------------------------------------------------------

def _composition_bar_vertical(spec, parts, values, total, unit, colors, W, where):
    svg = _Svg(W, spec.get("_prefix", "cp"))
    top_y = 0.0
    if spec.get("show_total", True):
        tot_txt = f"{spec.get('total_label', '合计')} {_fmt(total if not total.is_integer() else int(total))}{unit}"
        svg.text(0, 16, tot_txt, 17, colors["dark"], bold=True, tag="tot")
        svg.line(0, 30, W, 30, colors["rule"], sw=1.0, tag="trule")
        top_y = 40.0

    # Scale bar width with container width and span right-hand callout rows across full card width
    bar_x = 0.0
    bar_w = round(min(92.0, max(58.0, W * 0.24)), 1)
    gap_leader = 20.0 if W >= 340 else 16.0
    lbl_x = bar_x + bar_w + gap_leader
    callout_w = max(140.0, W - lbl_x - 2.0)

    bar_h = max(250.0, len(parts) * 62.0)
    max_h = spec.get("_max_height")
    max_bar_h = None
    if isinstance(max_h, (int, float)):
        max_bar_h = max(160.0, float(max_h) - top_y - 16.0)
        bar_h = min(bar_h, max_bar_h)

    ramp = iter(colors["ramp"])
    metas = []
    # Pre-plan callout content & heights so small slices never push labels below the bar bottom
    for i, (p, v) in enumerate(zip(parts, values)):
        tone = p.get("tone", "neutral")
        fill = colors["accent"] if tone == "focus" else colors["risk"] if tone == "risk" else next(ramp, colors["surface"])
        pct = round(v / total * 100, 1)
        pct_txt = f"{pct:g}%"
        val_txt = f"{_fmt(int(v) if v.is_integer() else v)}{unit}"
        sub = f"{val_txt} · {pct_txt}"
        detail = str(p.get("detail") or p.get("note") or "").strip()

        val_w = text_width(sub, 13.5, True) + 12.0
        inline_w = callout_w - val_w - 24.0
        use_inline = False
        lbl_lines = None
        det_lines = []
        if not detail and inline_w >= 86.0:
            try:
                cand = wrap(p["label"], 15, inline_w, 2, f"{where}.parts[{i}].label", bold=True)
                if len(cand) == 1:
                    lbl_lines = cand
                    use_inline = True
            except TemplateInputError:
                pass
        if lbl_lines is None:
            lbl_lines = wrap(p["label"], 15, max(100.0, callout_w - 24.0), 2, f"{where}.parts[{i}].label", bold=True)
        if detail:
            det_lines = wrap(detail, 13.5, max(100.0, callout_w - 24.0), 1, f"{where}.parts[{i}].detail")

        if use_inline:
            card_h = 38.0
        else:
            card_h = max(44.0, len(lbl_lines) * 19.0 + (18.0 if det_lines else 0.0) + 22.0)
        metas.append({
            "v": v, "tone": tone, "fill": fill, "pct_txt": pct_txt,
            "lbl_lines": lbl_lines, "sub": sub, "det_lines": det_lines,
            "use_inline": use_inline, "card_h": card_h,
        })

    row_gap = 6.0
    min_stack_h = sum(m["card_h"] for m in metas) + row_gap * max(0, len(metas) - 1)
    if min_stack_h > bar_h:
        if max_bar_h is not None:
            bar_h = min(max_bar_h, min_stack_h)
        else:
            bar_h = min_stack_h
        if min_stack_h > bar_h and len(metas) > 1:
            row_gap = max(3.5, (bar_h - sum(m["card_h"] for m in metas)) / (len(metas) - 1))

    # Draw stacked vertical bar segments
    cy = top_y
    for m in metas:
        sh = bar_h * m["v"] / total
        m["mid_y"] = cy + sh / 2.0
        svg.rect(bar_x, cy, bar_w, max(sh, 3.0), m["fill"], stroke=colors["white"], sw=1.5, rx=0, tag="seg")
        if sh >= 22.0:
            svg.text(bar_x + bar_w / 2.0, cy + sh / 2.0, m["pct_txt"], 14, _ink(m["fill"]), bold=True, anchor="middle", tag="sv")
        cy += sh

    # Two-pass non-overlapping placement clamped strictly within [top_y, top_y + bar_h]
    n = len(metas)
    ys = []
    for i, m in enumerate(metas):
        hh = m["card_h"] / 2.0
        ly = max(m["mid_y"], top_y + hh)
        if i > 0:
            ly = max(ly, ys[-1] + metas[i - 1]["card_h"] / 2.0 + hh + row_gap)
        ys.append(ly)

    max_bot = top_y + bar_h
    if n > 0 and ys[-1] + metas[-1]["card_h"] / 2.0 > max_bot:
        ys[-1] = max_bot - metas[-1]["card_h"] / 2.0
        for i in range(n - 2, -1, -1):
            lim = ys[i + 1] - (metas[i]["card_h"] + metas[i + 1]["card_h"]) / 2.0 - row_gap
            ys[i] = min(ys[i], lim)
        top_deficit = (top_y + metas[0]["card_h"] / 2.0) - ys[0]
        if top_deficit > 0:
            ys = [y + top_deficit for y in ys]

    # Draw leader elbows and full-width right-hand callout rows
    for m, ly in zip(metas, ys):
        tone = m["tone"]
        fill = m["fill"]
        ch = m["card_h"]
        cy0 = ly - ch / 2.0
        ink = colors["accent"] if tone == "focus" else (colors["risk"] if tone == "risk" else colors["dark"])
        line_c = ink if tone in {"focus", "risk"} else colors["line"]
        card_bg = _tint(colors["accent"], 0.92) if tone == "focus" else (colors["risk_soft"] if tone == "risk" else colors["white"])
        card_bd = ink if tone in {"focus", "risk"} else colors["rule"]

        elbow_x = bar_x + bar_w + gap_leader * 0.48
        if abs(ly - m["mid_y"]) <= 1.5:
            svg.line(bar_x + bar_w, m["mid_y"], lbl_x - 2.0, m["mid_y"], line_c, sw=1.5, tag="ld")
        else:
            svg.path(f"M{bar_x + bar_w:.1f} {m['mid_y']:.1f} H{elbow_x:.1f} V{ly:.1f} H{lbl_x - 2.0:.1f}", line_c, sw=1.5, tag="ld")
        svg.circle(lbl_x - 2.0, ly, 2.8, ink, tag="dot")

        svg.rect(lbl_x, cy0, callout_w, ch, card_bg, stroke=card_bd, sw=1.2 if tone in {"focus", "risk"} else 0.9, rx=4, tag="pc")
        svg.rect(lbl_x, cy0, 4.0, ch, fill, rx=0, tag="pb")

        if m["use_inline"]:
            svg.text(lbl_x + 12.0, ly, m["lbl_lines"][0], 15, ink, bold=True, tag="pl")
            svg.text(lbl_x + callout_w - 10.0, ly, m["sub"], 14, ink if tone in {"focus", "risk"} else colors["muted"], bold=(tone in {"focus", "risk"}), anchor="end", tag="ps")
        else:
            total_lines = len(m["lbl_lines"]) + 1 + len(m["det_lines"])
            step = 18.0
            ty = ly - (total_lines - 1) * (step / 2.0)
            for ln in m["lbl_lines"]:
                svg.text(lbl_x + 12.0, ty, ln, 15, ink, bold=True, tag="pl")
                ty += step
            svg.text(lbl_x + 12.0, ty, m["sub"], 13.5, ink if tone in {"focus", "risk"} else colors["muted"], bold=(tone in {"focus", "risk"}), tag="ps")
            ty += step
            for ln in m["det_lines"]:
                svg.text(lbl_x + 12.0, ty, ln, 13.5, colors["muted"], tag="pd")
                ty += 16.0
    return svg.markup(bottom_pad=8)


def composition_bar_svg(spec, colors, where="composition_bar"):
    parts = _items(spec, "parts", 2, 6, where)
    W = _width(spec)
    unit = spec.get("unit", "")
    values = []
    for i, p in enumerate(parts):
        v = p.get("value")
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v < 0:
            raise TemplateInputError(f"{where}: parts[{i}].value must be a nonnegative number")
        if not p.get("label"):
            raise TemplateInputError(f"{where}: parts[{i}].label is required")
        values.append(float(v))
    total = spec.get("total")
    s = sum(values)
    if total is not None:
        if not isinstance(total, (int, float)) or abs(s - float(total)) > 1e-6 * max(1.0, abs(float(total))):
            raise TemplateInputError(f"{where}: parts sum to {_fmt(s)} but total is {total}; add an explicit remainder part instead of inventing a share")
    total = float(total) if total is not None else s
    if total <= 0:
        raise TemplateInputError(f"{where}: total must be positive")
    orient = spec.get("orientation", "auto")
    if orient not in {"auto", "horizontal", "vertical"}:
        raise TemplateInputError(f"{where}: orientation must be auto / horizontal / vertical")
    if orient == "vertical" or (orient == "auto" and W <= 560):
        return _composition_bar_vertical(spec, parts, values, total, unit, colors, W, where)
    svg = _Svg(W, spec.get("_prefix", "cp"))
    bar_y, bar_h = 54.0, 64.0
    if spec.get("show_total", True):
        svg.text(0, 20, f"{spec.get('total_label', '合计')} {_fmt(total if not total.is_integer() else int(total))}{unit}",
                 18, colors["dark"], bold=True, tag="tot")
    ramp = iter(colors["ramp"])
    x = 0.0
    segs = []
    for i, (p, v) in enumerate(zip(parts, values)):
        w = W * v / total
        tone = p.get("tone", "neutral")
        fill = colors["accent"] if tone == "focus" else colors["risk"] if tone == "risk" else next(ramp, colors["surface"])
        svg.rect(x, bar_y, max(w, 2.0), bar_h, fill, rx=0, tag="seg")
        value_txt = f"{_fmt(int(v) if v.is_integer() else v)}{unit}"
        if w >= text_width(value_txt, 18, True) + 16:
            svg.text(x + w / 2, bar_y + bar_h / 2, value_txt, 18, _ink(fill), bold=True, anchor="middle", tag="sv")
        pct = round(v / total * 100, 1)
        pct_txt = f"{pct:g}%"
        segs.append((x + w / 2, p["label"], f"{value_txt} · {pct_txt}"))
        x += w
    rows_last = [-1e9, -1e9]
    row_used = 1
    for i, (cx, label, sub) in enumerate(segs):
        wrap(label, 17, 260, 1, f"{where}.parts[{i}].label")
        width = max(text_width(label, 17, True), text_width(sub, 16))
        left = min(max(0.0, cx - width / 2), W - width)
        for row in (0, 1):
            if left >= rows_last[row] + 18:
                rows_last[row] = left + width
                row_used = max(row_used, row + 1)
                break
        else:
            raise TemplateInputError(f"{where}: part labels collide; merge small parts or shorten labels")
        ly = bar_y + bar_h + 34 + row * 60
        svg.line(cx, bar_y + bar_h, cx, ly - 16, colors["line"], sw=1, tag="ld")
        svg.text(left + width / 2, ly, label, 17, colors["dark"], bold=True, anchor="middle", tag="pl")
        svg.text(left + width / 2, ly + 26, sub, 16, colors["muted"], anchor="middle", tag="ps")
    return svg.markup()


GENERATORS = {
    "status_track": status_track_svg,
    "fork_paths": fork_paths_svg,
    "interval_timeline": interval_timeline_svg,
    "composition_bar": composition_bar_svg,
}
