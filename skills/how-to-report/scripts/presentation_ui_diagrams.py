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
import math
import re
from xml.sax.saxutils import escape

from report_ppt import TemplateInputError

FONT = "Microsoft YaHei"
DEFAULT_WIDTH = 1180
_HEX = re.compile(r"#[0-9A-Fa-f]{6}")
_LEADING_PUNCT = "，。、；：！？）》」』%”’】)"
_TRAILING_PUNCT = "（“「『《【(["


def joint_height(spec, where):
    """Read the solver's net SVG height in whole pixels for a measured stack retry."""
    height = spec.get("_joint_height")
    if height is not None and (type(height) is not int or height <= 0):
        raise TemplateInputError(f"{where}: invalid joint height")
    return height


def _frame_pack(natural, floors, room):
    """Recover the same fraction of flexible padding in each row or gap."""
    full, minimum = sum(natural), sum(floors)
    if room >= full:
        return natural
    if room <= minimum:
        return floors
    fraction = (full - room) / (full - minimum)
    return [h - fraction * (h - lo) for h, lo in zip(natural, floors)]


def _fit_bands(bands, room, where):
    """Allocate a retry's net space across (repeat count, preferred height, minimum).

    Repeated tracks keep a common pitch. A wrapped label can raise the floor
    above the usual preferred height, but never borrow from another row's text.
    """
    floor = [count * low for count, _, low in bands]
    if sum(floor) > room + 1e-8:
        raise TemplateInputError(f"{where}: joint height cannot fit {math.ceil(sum(floor))}px of rows "
                                 f"and connectors in {room:g}px")
    natural = [count * max(high, low) for count, high, low in bands]
    packed = _frame_pack(natural, floor, room)
    return [h / count if count else high for (count, high, _), h in zip(bands, packed)]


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
        if lines[i] and lines[i][0] in _LEADING_PUNCT:
            lead_n = 0
            while lead_n < len(lines[i]) and lines[i][lead_n] in _LEADING_PUNCT:
                lead_n += 1
            if text_width(lines[i - 1] + lines[i][:lead_n], size, bold) <= max_w + size * 0.5:
                lines[i - 1] += lines[i][:lead_n]
                lines[i] = lines[i][lead_n:]
            else:
                while len(lines[i - 1]) > 1 and lines[i][0] in _LEADING_PUNCT:
                    lines[i] = lines[i - 1][-1] + lines[i]
                    lines[i - 1] = lines[i - 1][:-1]
    for i in range(len(lines) - 1):
        while len(lines[i]) > 1 and lines[i][-1] in _TRAILING_PUNCT:
            lines[i + 1] = lines[i][-1] + lines[i + 1]
            lines[i] = lines[i][:-1]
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
    tokens = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿß0-9.,:%+\-/#]+|\s+|.", text)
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


def diagram_colors(dark=None, accent=None, risk=None, *, ink=None, muted=None, rule=None, surface=None, line=None, font=None, card_radius=None):
    ok = lambda v, d: v if isinstance(v, str) and _HEX.fullmatch(v) else d
    dark = ok(dark, "#333F48")
    risk = ok(risk, "#CB333B")
    cr = (int(round(float(card_radius))) if isinstance(card_radius, (int, float)) and not isinstance(card_radius, bool) and float(card_radius) >= 0 else None)
    return {
        "ink": ok(ink, "#000000"), "dark": dark, "muted": ok(muted, "#505050"), "soft": ok(muted, "#505050"),
        "line": ok(line, "#A6BBC8"), "rule": ok(rule, "#D9D9D9"), "surface": ok(surface, "#F2F2F2"), "white": "#FFFFFF",
        "risk": risk, "risk_soft": _tint(risk, 0.88), "accent": ok(accent, "#0077C8"),
        "font": str(font).strip() if isinstance(font, str) and font.strip() else FONT,
        "card_radius": cr,
        "ramp": [dark, "#6B7780", "#A3ABB1", "#D0D4D7", "#E8EAEC", "#F2F2F2"],
    }


class _Svg:
    def __init__(self, width, prefix, font=None, card_radius=None):
        self.w = width
        self.prefix = prefix
        self.font = str(font).strip() if isinstance(font, str) and font.strip() else FONT
        self.card_radius = (int(round(float(card_radius))) if isinstance(card_radius, (int, float)) and not isinstance(card_radius, bool) and float(card_radius) >= 0 else None)
        self.defs = []
        self.parts = []
        self.n = 0
        self.h = 0.0

    def linear_gradient(self, stops, *, x1=0.0, y1=0.0, x2=1.0, y2=1.0, tag="lg"):
        """Register a native-eligible objectBoundingBox <linearGradient> and return 'url(#id)'."""
        gid = self._id(tag)
        stop_xml = "".join(
            f'<stop offset="{off}" stop-color="{col}"/>'
            for off, col in stops
        )
        self.defs.append(
            f'<linearGradient id="{gid}" x1="{x1:.3f}" y1="{y1:.3f}" x2="{x2:.3f}" y2="{y2:.3f}">{stop_xml}</linearGradient>'
        )
        return f"url(#{gid})"

    def ridge_line(self, x1, y1, x2, y2, stroke="#E6F4FD", *, sw=0.85, opacity=0.58, tag="rdg"):
        """Emit a crisp translucent specular prism ridge edge line."""
        self.parts.append(
            f'<line id="{self._id(tag)}" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{stroke}" stroke-width="{sw}" stroke-opacity="{opacity:.2f}" stroke-linecap="round"/>'
        )
        self._grow(max(y1, y2))

    def _id(self, tag):
        self.n += 1
        return f"{self.prefix}-{tag}{self.n}"

    def _grow(self, y):
        self.h = max(self.h, y)

    def rect(self, x, y, w, h, fill, *, stroke=None, sw=1.5, rx=6, dash=None, tag="box"):
        eff_rx = min(rx, self.card_radius) if (self.card_radius is not None and isinstance(rx, (int, float)) and rx > 0) else rx
        rx_attr = f' rx="{eff_rx}"' if (isinstance(eff_rx, (int, float)) and eff_rx > 0) else ""
        attrs = f'x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}"{rx_attr} fill="{fill}"'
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
        self.parts.append(f'<text id="{self._id(tag)}" x="{x:.1f}" y="{y:.1f}" font-family="{escape(self.font)}" font-size="{size}"'
                          f'{weight} fill="{fill}" text-anchor="{anchor}" dominant-baseline="middle">'
                          f'{escape(str(value))}</text>')
        self._grow(y + size * 0.7)

    def markup(self, bottom_pad=6):
        height = int(round(self.h + bottom_pad))
        defs_block = f"\n  <defs>{''.join(self.defs)}</defs>" if self.defs else ""
        body = "\n  ".join(self.parts)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {height}">{defs_block}\n  {body}\n</svg>',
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


def _track_group_names(items, overrides):
    """Summarize only what the original aliases in this group establish."""
    aliases = {it["status"].lower() for it in items}
    risks = {key for key in aliases if _STATUS[key] == "risk"}
    risk = "风险"
    if risks == {"blocked"}:
        risk = "阻塞"
    elif risks and risks <= {"delayed", "lagging"}:
        risk = "滞后"
    return {"done": "已完成", "active": "推进中", "risk": risk, **overrides}


def _track_measure(font=None):
    # Use the same DrawingML estimator and headroom as the final canvas check.
    from presentation_canvas_svg import _engine_helpers
    measure = _engine_helpers()["measure_text"]
    fam = str(font).strip() if isinstance(font, str) and font.strip() else FONT

    def width(line, size, bold=False):
        return measure(str(line), size=size, family=fam, weight="700" if bold else "400")
    return width


def _track_group_centers(groups, xs, width, measure, where):
    """Keep each heading nearest its own run. Propagate earliest feasible
    centers forward, then place as close to the bracket as the next run permits.
    """
    intervals = []
    gap = 5.0  # allow for rounding SVG coordinates to tenths of a pixel
    for _, a, b, label in groups:
        half = max(measure(label, 18, True), text_width(label, 18, True)) / 2
        lo, hi = half + 1, width - half - 1
        if a:
            prev_lo, _, prev_half, _ = intervals[-1]
            lo = max(lo, (xs[a - 1] + xs[a]) / 2, prev_lo + prev_half + gap + half)
        if b + 1 < len(xs):
            hi = min(hi, (xs[b] + xs[b + 1]) / 2)
        if lo > hi:
            raise TemplateInputError(f"{where}.group_labels: cannot fit grouped counts within {width}px")
        intervals.append((lo, hi, half, (xs[a] + xs[b]) / 2))
    centers = []
    right = width
    for lo, hi, half, target in reversed(intervals):
        center = max(lo, min(hi, target, right - half))
        centers.append(center)
        right = center - half - gap
    return centers[::-1]


def _callout_fit(callout, title, body, width, measure, *, sizes, insets, rail):
    """Retain dense cards. In a sparse card try one row of whole fields,
    then hug the longest line. Never treat two wrapped lines as two actions.
    """
    from presentation_copy_budget import INTRA_CARD_MAX_SIDE_VOID
    left, right = insets
    ts, bs = sizes
    spans = [measure(s, ts, True) for s in title] + [measure(s, bs) for s in body]
    longest = max(spans, default=0.)
    if width - left - longest < width * INTRA_CARD_MAX_SIDE_VOID:
        return width, []
    if (len(title) == 1 and 1 <= len(body) <= 2
            and body == [str(s).strip() for s in callout.get("lines", [])]):
        # Minimax equal slack on each side of every field, bounded by the
        # type scale to prevent both collision and isolated fragments.
        pad = min(2 * ts, (width - rail - sum(spans)) / (2 * len(spans)))
        if pad >= bs:
            centers, x = [], rail
            for span in spans:
                centers.append(x + pad + span / 2)
                x += 2 * pad + span
            return min(width, x), centers
    return min(width, left + longest + right), []


def _inline_callout(svg, x, y, centers, title, body, sizes, colors):
    svg.text(x + centers[0], y, title[0], sizes[0], colors["risk"], bold=True, anchor="middle", tag="ct")
    for cx, line in zip(centers[1:], body):
        svg.text(x + cx, y, line, sizes[1], colors["dark"], anchor="middle", tag="cl")


def _status_track_vertical(spec, items, statuses, names, unit, colors, W, where):
    svg = _Svg(W, spec.get("_prefix", "st"), font=colors.get("font"))
    measure = _track_measure(colors.get("font"))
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
        header = ""
        for part in parts:
            line = header + " · " + part if header else part
            if max(measure(line, 15, True), text_width(line, 15, True)) > W - 8:
                if max(measure(part, 15, True), text_width(part, 15, True)) > W - 8:
                    raise TemplateInputError(f"{where}.group_labels: cannot fit grouped count within {W - 8}px")
                svg.text(4, y + 6, header, 15, colors["dark"], bold=True, tag="grp")
                y += 24.0
                line = part
            header = line
        svg.text(4, y + 6, header, 15, colors["dark"], bold=True, tag="grp")
        y += 28.0
    svg.line(0, y, W, y, colors["rule"], sw=1, tag="hr")
    y += 22.0

    rx = 22.0
    text_x = 52.0
    max_tw = max(140.0, W - text_x - 8)
    label_size, note_size = 15, 14
    row_floor = 42.
    callout = spec.get("callout")
    has_card = isinstance(callout, dict) and bool(callout.get("title"))
    if has_card:
        ct = wrap(callout["title"], 15, W - 28, 2, f"{where}.callout.title", bold=True)
        cb = [l for k, line in enumerate(callout.get("lines", [])) for l in wrap(line, 14, W - 28, 2, f"{where}.callout.lines[{k}]")]
        sizes = (label_size, note_size)
        box_w, card_centers = _callout_fit(callout, ct, cb, W, measure, sizes=sizes, insets=(16, 12), rail=5)
        bh = 16 + len(ct) * 21 + (6 if cb else 0) + len(cb) * 20 + 10
        if card_centers:
            # Spend released height on readable type and leading only if the
            # native single-line bounds fit. Keep the original total as a cap.
            large = (17, 16.5)
            larger_w, larger_centers = _callout_fit(callout, ct, cb, W, measure, sizes=large, insets=(16, 12), rail=5)
            if larger_centers:
                sizes, box_w, card_centers = large, larger_w, larger_centers
            inline_h = 16 + 1.4 * sizes[0] + 10
            if all("\n" not in it["label"] and measure(it["label"], large[0], statuses[i] == "risk")
                   + (measure(it["note"], large[1], True) + large[1] if it.get("note") else 0) <= max_tw
                   for i, it in enumerate(items)):
                label_size, note_size = large
                row_floor += min((bh - inline_h) / len(items), row_floor * (note_size / 14 - 1))
            bh = inline_h
    centers = []
    rows = []
    for i, it in enumerate(items):
        risk = statuses[i] == "risk"
        note_str = str(it["note"]).strip() if it.get("note") else ""
        if note_size > 14:
            lines = [it["label"].strip()]
        else:
            note_w = text_width(note_str, note_size, True) + note_size if note_str else 0.0
            lines = wrap(it["label"], label_size, max(100.0, max_tw - note_w), 2, f"{where}.items[{i}].label", bold=risk)
        rh = max(row_floor, len(lines) * 21 + 16)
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
            svg.text(text_x, ty, ln, label_size, colors["risk"] if st == "risk" else colors["dark"], bold=(st == "risk"), tag="lb")
            ty += 21.0
        if note_str:
            svg.text(W - 8, cy, note_str, note_size, colors["risk"] if st == "risk" else colors["muted"], bold=True, anchor="end", tag="nt")

    if has_card:
        y += 8.0
        x = (W - box_w) / 2
        svg.rect(x, y, box_w, bh, colors["white"], stroke=colors["risk"], sw=1.2, rx=4, tag="cb")
        svg.rect(x, y, 5, bh, colors["risk"], rx=0, tag="cbar")
        if card_centers:
            _inline_callout(svg, x, y + bh / 2, card_centers, ct, cb, sizes, colors)
            return svg.markup(bottom_pad=8)
        cy = y + 18
        for ln in ct:
            svg.text(x + 16, cy, ln, 15, colors["risk"], bold=True, tag="ct")
            cy += 21
        if cb:
            cy += 4
            for ln in cb:
                svg.text(x + 16, cy, ln, 14, colors["dark"], tag="cl")
                cy += 20
    return svg.markup(bottom_pad=8)


def status_track_svg(spec, colors, where="status_track"):
    items = _items(spec, "items", 3, 10, where)
    W = _width(spec)
    unit = spec.get("unit", "项")
    overrides = spec.get("group_labels") or {}
    if not isinstance(overrides, dict):
        raise TemplateInputError(f"{where}.group_labels must be an object")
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
        names = _track_group_names(items, overrides)
        return _status_track_vertical(spec, items, statuses, names, unit, colors, W, where)
    n = len(items)
    tone = {"done": colors["dark"], "active": colors["muted"], "risk": colors["risk"]}
    measure = _track_measure(colors.get("font"))

    def _edge_half(idx_k, block_pair):
        lines_k, note_k = block_pair
        is_risk = statuses[idx_k] == "risk"
        widths = [max(measure(l, 18, is_risk), text_width(l, 18, is_risk)) for l in lines_k]
        widths += [max(measure(l, 18, True), text_width(l, 18, True)) for l in note_k]
        return (max(widths) / 2.0) if widths else 22.0

    def layout(l_margin, r_margin):
        step = (W - l_margin - r_margin) / (n - 1)
        max_w = max(80.0, step - 14.0)
        blocks = []
        for i, it in enumerate(items):
            lines = wrap(it["label"], 18, max_w, 2, f"{where}.items[{i}].label", bold=statuses[i] == "risk")
            note = wrap(it["note"], 18, max_w, 1, f"{where}.items[{i}].note", bold=True) if it.get("note") else []
            blocks.append((lines, note))
        return step, blocks

    l_margin = r_margin = 60.0
    step, blocks = layout(l_margin, r_margin)
    for _ in range(4):
        new_l = max(40.0, _edge_half(0, blocks[0]) + 8.0)
        new_r = max(40.0, _edge_half(n - 1, blocks[n - 1]) + 8.0)
        if orient == "auto" and (W - new_l - new_r) / (n - 1) < 84.0:
            names = _track_group_names(items, overrides)
            return _status_track_vertical(spec, items, statuses, names, unit, colors, W, where)
        if new_l <= l_margin + 0.5 and new_r <= r_margin + 0.5:
            l_margin, r_margin = max(l_margin, new_l), max(r_margin, new_r)
            step = (W - l_margin - r_margin) / (n - 1)
            break
        l_margin, r_margin = max(l_margin, new_l), max(r_margin, new_r)
        try:
            step, blocks = layout(l_margin, r_margin)
        except TemplateInputError:
            if orient == "auto":
                names = _track_group_names(items, overrides)
                return _status_track_vertical(spec, items, statuses, names, unit, colors, W, where)
            raise
    # Final safety guard against any edge label protruding outside [2, W-2]
    l_margin = max(l_margin, _edge_half(0, blocks[0]) + 4.0)
    r_margin = max(r_margin, _edge_half(n - 1, blocks[n - 1]) + 4.0)
    step = (W - l_margin - r_margin) / (n - 1)
    if orient == "auto" and step < 80.0:
        names = _track_group_names(items, overrides)
        return _status_track_vertical(spec, items, statuses, names, unit, colors, W, where)
    xs = [l_margin + i * step for i in range(n)]
    svg = _Svg(W, spec.get("_prefix", "st"), font=colors.get("font"))

    runs, start = [], 0
    for i in range(1, n + 1):
        if i == n or statuses[i] != statuses[start]:
            st = statuses[start]
            names = _track_group_names(items[start:i], overrides)
            runs.append((st, start, i - 1, f"{names[st]} {i - start} {unit}"))
            start = i
    for (st, a, b, label), cx in zip(runs, _track_group_centers(runs, xs, W, measure, where)):
        half = min(34.0, max(12.0, step / 2 - 8))
        x0, x1 = max(2.0, xs[a] - half), min(W - 2.0, xs[b] + half)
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
        box_w, centers = _callout_fit(callout, title, body, box_w, measure,
                                      sizes=(20, 17), insets=(28, 20), rail=6)
        box_h = 26 + len(title) * 28 + (10 if body else 0) + len(body) * 30 + 14
        if centers:
            box_h = 26 + 28 + 14
        box_x = min(max(0.0, xs[target] - box_w + min(60, box_w / 2)), W - box_w)
        link_x = xs[target] if box_x + 20 <= xs[target] <= box_x + box_w - 20 else box_x + box_w / 2
        svg.line(link_x, label_bottom + 8, link_x, top, colors["risk"], sw=1.5, dash="4 4", tag="lk")
        svg.rect(box_x, top, box_w, box_h, colors["white"], stroke=colors["risk"], tag="cb")
        svg.rect(box_x, top, 6, box_h, colors["risk"], rx=0, tag="cbar")
        if centers:
            _inline_callout(svg, box_x, top + box_h / 2, centers, title, body, (20, 17), colors)
        else:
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


def _fork_source_number(source, width, compact, where):
    """Fit the number and unit together, with a second line for tight cards."""
    unit = source.get("unit", "")
    if not isinstance(unit, str):
        raise TemplateInputError(f"{where}.source.unit must be text")
    if "value" not in source:
        if unit:
            raise TemplateInputError(f"{where}.source.unit requires a value")
        return []
    value = source["value"]
    if type(value) not in (int, float, str) or (isinstance(value, str) and not value.strip()):
        raise TemplateInputError(f"{where}.source requires a nonempty value and a text unit")
    if isinstance(value, float):
        from math import isfinite
        if not isfinite(value):
            raise TemplateInputError(f"{where}.source.value must be finite")
    # Keep fractional precision. The general diagram formatter rounds to 2 places.
    try:
        # Format integers directly. Converting an arbitrarily long integer to a
        # float first can overflow before the card gets a chance to reject it.
        label = _fmt(value) if isinstance(value, float) and value.is_integer() else (
            value if isinstance(value, str) else f"{value:,}"
        )
    except (ValueError, OverflowError) as exc:
        raise TemplateInputError(f"{where}.source.value cannot fit the supported numeric range") from exc
    measure = _track_measure()
    room = width - 20.0
    unit_size = 16 if compact else 20
    unit_w = max(measure(unit, unit_size), text_width(unit, unit_size)) if unit else 0.0
    fallback = None
    for size in ((38, 30) if compact else (52, 40)):
        value_w = max(measure(label, size, True), text_width(label, size, True))
        if max(value_w, unit_w) > room:
            continue
        if not unit:
            return [(label, size, width / 2, 0.0)]
        # Native text boxes can extend past the nominal glyph edges on both
        # sides. Reserve half an em between numeric and unit advances.
        gap = size / 2
        if value_w + unit_w + gap <= room:
            return [(label, size, (width - unit_w - gap) / 2, 0.0),
                    (unit, unit_size, (width + value_w + gap) / 2, 0.0)]
        if fallback is None:
            fallback = [(label, size, width / 2, 0.0),
                        (unit, unit_size, width / 2, .7 * (size + unit_size) + 8)]
    if fallback:
        return fallback
    raise TemplateInputError(f"{where}.source: value or unit cannot fit within {room:.1f}px")


_FORK_QUANTITY = re.compile(
    r"(?<![\dA-Za-z_#,.:/+\-−])"
    r"[+\-−±]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?[^\S\r\n]*"
    r"(?:[%％‰]|个百分点|个?(?:工作日|自然日|星期|季度|月|小时)|分钟|秒钟|"
    r"[万亿]?(?:人次|公里|千米|公斤|点(?![\d零〇一二三四五六七八九十])|"
    r"[元人名次件台辆份项条笔家个例户套批箱单张吨倍天日周年月时分秒])|[万亿]|"
    r"(?:ms|min|h|s|kg|km|GB|MB)(?![\dA-Za-z_]))"
)
_FORK_CALENDAR = re.compile(
    r"(?:上上|下下|[本这上下])?(?:星期|周|礼拜)[一二三四五六日天]|"
    r"(?:\d{2,4}年)?\d{1,2}月\d{1,2}(?:日|号)|"
    r"(?<!\d)(?:\d{2,4}[-/])?\d{1,2}[-/]\d{1,2}(?!\d)"
)


def _fork_quantity_lines(text, lines, size, available, bold, measure, *, calendar=False):
    """Move a broken quantity together only if the same rows fit the measured slot."""
    if len(lines) < 2:
        return lines
    raw = str(text).strip()
    spans = [m.span() for m in _FORK_QUANTITY.finditer(raw)]
    if calendar:
        spans.extend(m.span() for m in _FORK_CALENDAR.finditer(raw))
    if not spans:
        return lines
    from itertools import accumulate, combinations
    from text_measure import _protected_units

    # Align breaks by visible characters. Either wrapper may discard spaces
    # at a break, so take the replacement lines from the original string.
    offsets = [i for i, ch in enumerate(raw) if not ch.isspace()] + [len(raw)]
    total = len(offsets) - 1

    def visible(s):
        return len("".join(s.split()))

    def splits_quantity(k):
        return any(start < offsets[k] < end for start, end in spans)

    old = tuple(accumulate(visible(line) for line in lines[:-1]))
    if not any(map(splits_quantity, old)):
        return lines
    cuts, hard = [], set()
    pos = 0
    for paragraph in raw.splitlines():
        if not paragraph.strip():
            continue
        if pos:
            hard.add(pos)
        for unit in _protected_units(paragraph):
            pos += visible(unit)
            if pos < total and not splits_quantity(pos):
                cuts.append(pos)

    # Fork fields have at most three rows. Avoid creating a one-character
    # orphan, then disturb as few existing breaks as possible.
    def cost(candidate):
        ends = (0, *candidate, total)
        orphans = sum(b - a == 1 for a, b in zip(ends, ends[1:]))
        delta = [abs(a - b) for a, b in zip(candidate, old)]
        return orphans, sum(bool(d) for d in delta), sum(delta)

    for candidate in sorted(combinations(cuts, len(old)), key=cost):
        if not hard.issubset(candidate):
            continue
        ends = (0, *candidate, total)
        trial = [raw[offsets[a]:offsets[b]].rstrip() for a, b in zip(ends, ends[1:])]
        if all(measure(line, size, bold) <= available for line in trial):
            return trial
    return lines


def _fork_tracks(plans, sizes, gap, room, where, *, recoverable=0, column_min=0):
    """Pack branch/outcome pairs. Each arrow joins the centers of a shared track."""
    title_size, point_size, outcome_size = sizes
    point_pitch = math.ceil(1.4 * point_size)
    outcome_pitch = math.ceil(1.4 * outcome_size)
    limits = []
    bands = []
    for _, tag, _, title, points, outcome, h, out_h, _, _ in plans:
        # Allow three pixels on either side of the tallest item (including
        # the 24px badge or 18px icon). The first bullet also clears the
        # badge bottom by at least nine pixels, even on a one-line title.
        title_pitch = math.ceil(1.4 * title_size)
        head = max(24 if tag else 18, len(title) * title_pitch) + 6
        inset = max(4, 12 + 9 - head / 2) if tag else 4
        body = sum(len(lines) for lines in points) * point_pitch
        path_min = head + (inset + body + 3 if points else 0)
        result_min = max(1, len(outcome)) * outcome_pitch + 12
        limits.append((head, path_min, result_min, inset))
        bands.append((1, max(h, out_h), max(path_min, result_min)))
    bands.append((len(plans) - 1, gap, 8))
    # Source, cause and branch/outcome tracks occupy parallel columns.
    # Any one of them can determine the required shared height.
    minimum = max(column_min, sum(count * low for count, _, low in bands))
    recovered = min(recoverable, max(0, math.ceil(minimum - room)))
    heights = _fit_bands(bands, room + recovered, where)
    y_tracks = []
    for (head, path_min, result_min, inset), track, plan in zip(limits, heights[:-1], plans, strict=True):
        h = min(track, max(path_min, plan[6]))
        out_h = min(track, max(result_min, plan[7]))
        # Distribute residual whitespace over both ends and between bullets,
        # keeping a wrapped continuation closer to its own bullet.
        space = (h - path_min) / (len(plan[4]) + 1)
        y_tracks.append((h, out_h, head, inset + point_pitch / 2 + space, space))
    return y_tracks, heights[-1], point_pitch, outcome_pitch, recovered


def fork_paths_svg(spec, colors, where="fork_paths"):
    W = _width(spec, min_w=640)
    target = joint_height(spec, where)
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
    measure = _track_measure(colors.get("font") if target else None)
    if target:
        # A short result can miss one line by a fraction of a pixel. Only
        # reclaim enough arrow shaft to fit a complete field, retaining the
        # same minimum horizontal connector as a narrow layout.
        room = out_w - 24
        needed = 0.
        for path in paths:
            for line in str(path.get("outcome", "")).splitlines():
                width = max(text_width(line, o_sz, True), measure(line, o_sz, True))
                if 0 < width - room <= out_gap - 34:
                    needed = max(needed, math.ceil(width - room))
        out_w += needed
        out_x -= needed

    def fitted(text, size, available, limit, field, bold=False):
        # wrap() allows punctuation to overhang by one em. In a fork this
        # space can be occupied by another card, icon or a later-painted tag.
        if available <= 0:
            raise TemplateInputError(f"{field}: cannot fit in the remaining header width")
        lines = wrap(text, size, available, limit, field, bold=bold)
        if any(measure(line, size, bold) > available for line in lines):
            from text_measure import wrap_text
            lines = []
            for paragraph in str(text).splitlines():
                if not paragraph.strip():
                    continue
                part, _, oversized = wrap_text(paragraph, size=size, max_width=available,
                                              family=(colors.get("font") or FONT) if target else FONT,
                                              weight="700" if bold else "400")
                if oversized or len(lines) + len(part) > limit:
                    raise TemplateInputError(f"{field}: cannot fit {limit} line(s) within {available:.1f}px")
                lines.extend(part)
        return _fork_quantity_lines(text, lines, size, available, bold, measure, calendar=bool(target))

    svg = _Svg(W, spec.get("_prefix", "fk"), font=colors.get("font"))
    top = 10.0
    header_size = 15 if compact else 16
    header_y, rule_gap, bottom_pad = 16, 6, 6
    half_header = math.ceil(.7 * header_size)
    rule = header_y + half_header + 2 if target else 34
    cols = []
    if headers:
        cols = [(0, src_w)] + ([(cause_x, cause_w)] if cause else []) + [(branch_x, path_w), (out_x, out_w)]
        if not isinstance(headers, list) or len(headers) != len(cols):
            raise TemplateInputError(f"{where}: headers needs {len(cols)} entries")
        for k, ((_, w), h) in enumerate(zip(cols, headers)):
            fitted(h, header_size, w - 8, 1, f"{where}.headers[{k}]")
        top = rule + rule_gap if target else (50.0 if compact else 54.0)

    plans = []
    for i, p in enumerate(paths):
        tone = p.get("tone", "neutral")
        if tone not in _TONES:
            raise TemplateInputError(f"{where}: paths[{i}].tone must be risk / recommend / neutral")
        tag = p.get("tag")
        tag_w = max(text_width(tag, 14, True), measure(tag, 14, True)) + 18 if tag else 0
        tx_offset = 42 if p.get("icon") else 16
        # The icon ends at x=33. Use the actual title origin and reserve the
        # same clear space on its far side before any opaque badge.
        title_w = path_w - tx_offset - (12 + tag_w + (12 if target else 9) if tag else 16)
        title = fitted(p.get("title", ""), t_sz, title_w, 2, f"{where}.paths[{i}].title", bold=True)
        points = [fitted(pt, p_sz, path_w - 42, 2, f"{where}.paths[{i}].points[{k}]") for k, pt in enumerate(p.get("points", []))]
        if target and not all(points):
            raise TemplateInputError(f"{where}.paths[{i}]: a branch point cannot be empty")
        outcome = fitted(p.get("outcome", ""), o_sz, out_w - 24, 3, f"{where}.paths[{i}].outcome", bold=True)
        lh = 21 if compact else 24
        header_h = 42 + max(0, len(title) - 1) * (24 if compact else 28)
        h = header_h + 16 + sum(len(pl) * lh + 10 for pl in points) + 6
        h = max(h, 110.0 if compact else 120.0)
        out_h = max(92.0 if compact else 100.0, len(outcome) * (26 if compact else 32) + 34)
        plans.append((tone, tag, tag_w, title, points, outcome, h, out_h, tx_offset, header_h))

    s_label = fitted(src["label"], sl_sz, src_w - 20, 2, f"{where}.source.label")
    details = src.get("detail") or []
    details = [details] if isinstance(details, str) else details
    s_detail = [l for k, d in enumerate(details) for l in fitted(d, sd_sz, src_w - 20, 2, f"{where}.source.detail[{k}]")]
    number = _fork_source_number(src, src_w, compact, where)
    number_h = top_half = 0.0
    if number:
        top_half = .7 * number[0][1]
        number_h = top_half + max(dy + .7 * size for _, size, _, dy in number)
    has_src_icon = bool(src.get("icon"))
    detail_step = 22 if compact else 26
    label_step = 22 if compact else 24
    c_h = 0
    if cause:
        cz_sz = 16 if compact else 19
        c_title = fitted(cause["title"], cz_sz, cause_w - 18, 3, f"{where}.cause.title", bold=True)
        c_note = fitted(cause["note"], 14 if compact else 16, cause_w - 18, 2, f"{where}.cause.note") if cause.get("note") else []
        c_h = 26 + len(c_title) * (24 if compact else 28) + len(c_note) * (22 if compact else 26) + 14

    gap = 28.0 if compact else 40.0
    lh = 21 if compact else 24
    step_o = 26 if compact else 32
    title_pitch = 24 if compact else 28
    tracks = [(p[6], p[7], p[9], 26., 10.) for p in plans]
    if target:
        source_fixed = (32 if has_src_icon else 0) + number_h
        source_bands = [
            (1, 30, math.ceil(.7 * sl_sz) + 8 + (14 if has_src_icon else 0)),
            (len(s_label), label_step, math.ceil(1.4 * sl_sz)),
            (int(bool(number)), 18, 6), (len(s_detail), detail_step, math.ceil(1.4 * sd_sz)),
            (1, 10, 2),
        ]
        source_min = source_fixed + sum(count * low for count, _, low in source_bands)
        # Only a headed retry has three flexible insets. Leave at least 2px
        # above the text, 4px either side of the tracks and the same rule gap
        # below the title. Share only the actual row deficit in whole pixels.
        flex = max(0, min(header_y - half_header - 2, rule_gap - 4, bottom_pad - 4))
        tracks, gap, lh, step_o, recovered = _fork_tracks(
            plans, (t_sz, p_sz, o_sz), gap, target - top - bottom_pad, where,
            recoverable=3 * flex if headers else 0, column_min=max(source_min, c_h))
        if recovered:
            trim, remainder = divmod(recovered, 3)
            header_y -= trim
            rule -= trim
            top = rule + rule_gap - trim - (remainder > 1)
            bottom_pad -= trim + (remainder > 0)
        title_pitch = math.ceil(1.4 * t_sz)
        room = target - top - bottom_pad - source_fixed
        head_space, label_step, value_gap, detail_step, foot_space = _fit_bands(source_bands, room, f"{where}.source")
        src_h = (32 if has_src_icon else 0) + head_space + len(s_label) * label_step + foot_space
        src_h += (number_h + value_gap if number else 0) + len(s_detail) * detail_step
        if c_h > target - top - bottom_pad:
            raise TemplateInputError(f"{where}.cause: joint height cannot fit title and note")
    else:
        head_space, value_gap = 30, 18
        src_h = max(145.0 if compact else 160.0, (32 if has_src_icon else 0) + 30 + len(s_label) * label_step
                    + (number_h + 18 if number else 0) + len(s_detail) * detail_step + 10)
    if headers:
        for (x, w), h in zip(cols, headers):
            svg.text(x + w / 2, header_y, h, header_size, colors["soft"], anchor="middle", tag="hd")
        svg.line(0, rule, W, rule, colors["rule"], sw=1, tag="hr")
    branch_h = sum(max(row[:2]) for row in tracks) + gap * (len(tracks) - 1)
    mid = top + max(branch_h, src_h, c_h) / 2
    cursor = mid - branch_h / 2
    centers = []
    for row in tracks:
        block = max(row[:2])
        centers.append(cursor + block / 2)
        cursor += block + gap
    src_y = max(top, mid - src_h / 2)
    svg.rect(0, src_y, src_w, src_h, colors["surface"], tag="src")
    y = src_y + head_space
    if has_src_icon:
        svg.icon(src["icon"], src_w / 2, src_y + 28, 22, colors["accent"], badge_fill=colors["white"], badge_stroke=colors["rule"], badge_pad=6)
        y += 32
    for line in s_label:
        svg.text(src_w / 2, y, line, sl_sz, colors["muted"], anchor="middle", tag="sl")
        y += label_step
    if number:
        for k, (text, size, x, dy) in enumerate(number):
            svg.text(x, y + top_half + dy, text, size, colors["dark" if k else "ink"],
                     bold=not k, anchor="middle", tag="su" if k else "sv")
        # This offset ends at the centre of the first detail line. Under
        # compression draw on the unused half-line below the final detail
        # before allowing that first line to touch the value or its unit.
        y += number_h + (max(value_gap, .7 * sd_sz + 2) if s_detail else value_gap)
    for line in s_detail:
        svg.text(src_w / 2, y, line, sd_sz, colors["muted"], anchor="middle", tag="sd")
        y += detail_step

    if cause:
        svg.line(src_w, mid, cause_x - 12, mid, colors["dark"], sw=2.5, tag="a0")
        svg.arrow_head(cause_x, mid, colors["dark"])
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
    for i, (tone, tag, tag_w, title, points, outcome, _, _, tx_offset, _) in enumerate(plans):
        h, out_h, header_h, first_center, bullet_gap = tracks[i]
        cy = centers[i]
        stroke = colors["risk"] if tone == "risk" else colors["dark"]
        svg.path(f"M{fork_x:.1f} {mid:.1f} H{elbow:.1f} V{cy:.1f} H{branch_x - 12:.1f}", stroke, tag="fk")
        svg.arrow_head(branch_x, cy, stroke)
        py = cy - h / 2
        if tone == "recommend":
            svg.rect(branch_x, py, path_w, h, colors["white"], stroke=colors["dark"], tag="pb")
            svg.rect(branch_x, py, path_w, header_h, colors["dark"], tag="ph")
            svg.rect(branch_x, py + header_h - 12, path_w, 12, colors["dark"], rx=0, tag="phs")
            title_color = colors["white"]
        else:
            svg.rect(branch_x, py, path_w, h, colors["white"], stroke=stroke, tag="pb")
            title_color = colors["risk"] if tone == "risk" else colors["dark"]
        p_icon = paths[i].get("icon")
        header_mid = py + header_h / 2
        if p_icon:
            ic_col = colors["white"] if tone == "recommend" else (colors["risk"] if tone == "risk" else colors["accent"])
            svg.icon(p_icon, branch_x + 24, header_mid, 18, ic_col)
        for row, line in enumerate(title):
            svg.text(branch_x + tx_offset, header_mid + (row - (len(title) - 1) / 2) * title_pitch,
                     line, t_sz, title_color, bold=True, tag="pt")
        if tag:
            tx = branch_x + path_w - 12 - tag_w
            svg.rect(tx, header_mid - 12, tag_w, 24, colors["accent"], rx=4, tag="tg")
            svg.text(tx + tag_w / 2, header_mid, tag, 14, _ink(colors["accent"]), bold=True, anchor="middle", tag="tgt")
        y = py + header_h + first_center
        for pl in points:
            svg.rect(branch_x + 16, y - 4, 6, 6, colors["dark"], rx=0, tag="bu")
            for line in pl:
                svg.text(branch_x + 32, y, line, p_sz, colors["dark"], tag="pp")
                y += lh
            y += bullet_gap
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
        y = cy - (len(outcome) - 1) * (step_o / 2)
        for line in outcome:
            svg.text(out_x + out_w / 2, y, line, o_sz, ink, bold=True, anchor="middle", tag="ot")
            y += step_o
    return svg.markup(bottom_pad=bottom_pad)


# ---------------------------------------------------------------------------
# interval_timeline
# ---------------------------------------------------------------------------

def _interval_timeline_vertical(spec, events, ts, colors, W, where):
    svg = _Svg(W, spec.get("_prefix", "tl"), font=colors.get("font"))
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


def _interval_timeline_horizontal(spec, events, ts, colors, W, where, *, strict_bounds=False):
    x0, x1 = 60.0, W - 90.0
    if x1 <= x0:
        raise TemplateInputError(f"{where}: horizontal timeline width {W:.1f}px is too narrow")
    xs = [x0 + (t - ts[0]) / (ts[-1] - ts[0]) * (x1 - x0) for t in ts]
    right_lim = W - 6.0 if strict_bounds else W - 4.0
    blocks = []
    for i, e in enumerate(events):
        if not e.get("label"):
            raise TemplateInputError(f"{where}: events[{i}].label (display time) is required")
        lines = [("label", l) for l in wrap(e["label"], 18, 300, 1, f"{where}.events[{i}].label", bold=True)]
        lines += [("action", l) for l in wrap(e.get("action", ""), 16, 300, 2, f"{where}.events[{i}].action")]
        lines += [("owner", l) for l in wrap(e.get("owner", ""), 15, 300, 1, f"{where}.events[{i}].owner")]
        width = max(text_width(t, 18 if k == "label" else 16, k == "label") for k, t in lines)
        if xs[i] - 12 + width <= right_lim:
            left, anchor = xs[i] - 12, "start"
        else:
            left, anchor = xs[i] + 12 - width, "end"
        if strict_bounds and (left < 4.0 or left + width > right_lim):
            raise TemplateInputError(f"{where}: events[{i}] label exceeds horizontal slot bounds")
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
    svg = _Svg(W, spec.get("_prefix", "tl"), font=colors.get("font"))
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


def interval_timeline_svg(spec, colors, where="interval_timeline"):
    events = _items(spec, "events", 2, 8, where)
    W = _width(spec)
    spacing = str(spec.get("spacing") or "auto").strip().lower()
    if spacing not in {"auto", "proportional", "equal"}:
        raise TemplateInputError(f"{where}: spacing must be auto / proportional / equal")
    kinds = {("date" in e, "offset" in e) for e in events}
    if spacing == "equal" or kinds == {(False, False)}:
        # Evenly spaced historical/milestone timeline (handles skewed multi-year dates or label-only milestones)
        ts = [float(i) for i in range(len(events))]
    elif kinds == {(True, False)}:
        try:
            ts = [date.fromisoformat(str(e["date"])).toordinal() for e in events]
        except ValueError as exc:
            raise TemplateInputError(f"{where}: event date must be YYYY-MM-DD") from exc
    elif kinds == {(False, True)}:
        if not all(isinstance(e["offset"], (int, float)) for e in events):
            raise TemplateInputError(f"{where}: event offset must be a number of days")
        ts = [float(e["offset"]) for e in events]
    else:
        raise TemplateInputError(f"{where}: every event needs either date (YYYY-MM-DD), offset (days), or spacing='equal' with labels")
    if any(b < a for a, b in zip(ts, ts[1:])) or ts[-1] == ts[0]:
        raise TemplateInputError(f"{where}: events must be in time order and span a nonzero interval")
    orient = spec.get("orientation", "auto")
    if orient not in {"auto", "horizontal", "vertical"}:
        raise TemplateInputError(f"{where}: orientation must be auto / horizontal / vertical")
    if orient == "vertical":
        return _interval_timeline_vertical(spec, events, ts, colors, W, where)
    if orient == "auto" and W <= 560:
        max_h = spec.get("_max_height")
        # Try proportional horizontal layout when the timeline itself keeps a clean horizontal
        # aspect ratio (W >= 1.8 * mh) and fits within bounds and _max_height without shrinking.
        try:
            markup, mw, mh = _interval_timeline_horizontal(spec, events, ts, colors, W, where, strict_bounds=True)
            fits_h = (not isinstance(max_h, (int, float))) or (mh <= float(max_h) + 0.5)
            if fits_h and W >= mh * 1.8:
                return markup, mw, mh
        except TemplateInputError:
            pass
        return _interval_timeline_vertical(spec, events, ts, colors, W, where)
    return _interval_timeline_horizontal(spec, events, ts, colors, W, where)


# ---------------------------------------------------------------------------
# composition_bar
# ---------------------------------------------------------------------------

def _composition_bar_vertical(spec, parts, values, total, unit, colors, W, where):
    svg = _Svg(W, spec.get("_prefix", "cp"), font=colors.get("font"))
    top_y = 0.0
    if spec.get("show_total", True):
        tot_txt = f"{spec.get('total_label', '合计')} {_fmt(total if not total.is_integer() else int(total))}{unit}"
        # Keep start-anchored title inside slot left edge after native PowerPoint side-bearing shift.
        tot_x = 2.0 if 2.0 + text_width(tot_txt, 17, True) <= W - 2.0 else 0.0
        svg.text(tot_x, 16, tot_txt, 17, colors["dark"], bold=True, tag="tot")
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
        sub = pct_txt if val_txt.replace(" ", "") == pct_txt else f"{val_txt} · {pct_txt}"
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
    svg = _Svg(W, spec.get("_prefix", "cp"), font=colors.get("font"))
    bar_y, bar_h = 54.0, 64.0
    if spec.get("show_total", True):
        tot_txt = f"{spec.get('total_label', '合计')} {_fmt(total if not total.is_integer() else int(total))}{unit}"
        tot_x = 2.0 if 2.0 + text_width(tot_txt, 18, True) <= W - 2.0 else 0.0
        svg.text(tot_x, 20, tot_txt, 18, colors["dark"], bold=True, tag="tot")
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
        sub_h = pct_txt if value_txt.replace(" ", "") == pct_txt else f"{value_txt} · {pct_txt}"
        segs.append((x + w / 2, p["label"], sub_h))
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
