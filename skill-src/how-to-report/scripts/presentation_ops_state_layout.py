"""Bounded joint search for measured labels, two native rectangles and an arrow."""
from __future__ import annotations

from bisect import insort
from dataclasses import dataclass
from itertools import product
import math
from typing import NoReturn

from presentation_curve_router import route_connection
from presentation_measurement import _FontSession
from presentation_ops_common import OpsError
from presentation_ops_state_contract import FACE, LIMITS, NODES


ROUTING = {"mode": "native", "min_radius": 8, "clearance": 6, "candidate_cap": 96}
STROKE = 3
EDGE = {"id": "edge", "from": "from", "to": "to", "arrow": True}


def stop(status, reason, *, stage="solve", **facts) -> NoReturn:
    code = "UNSUPPORTED" if status == "UNKNOWN" else "CONFLICT"
    raise OpsError(code, reason, stage=stage, state_pair={"status": status, **facts})


class Typography:
    """One request-local cache. Only measured glyphs can enter a candidate."""

    def __init__(self):
        from ppt_runtime import _engine_modules
        _engine_modules(include_export=False)
        self.font = _FontSession()
        self.cache = {}

    @staticmethod
    def _font_errors():
        # Keep the registry and plain text operations independent of fontTools.
        errors = (OSError, RuntimeError, ValueError)
        try:
            from fontTools.ttLib import TTLibError
        except ImportError:
            return errors
        return (*errors, TTLibError)

    def measure(self, line, pt, *, bold=True):
        from text_measure import measure_text
        key = line, pt, bold
        if key in self.cache:
            return self.cache[key]
        size = pt / .75
        try:
            result = self.font.shape(line, FACE, size, 700 if bold else 400)
        except self._font_errors() as exc:
            stop("UNKNOWN", "glyphs_unmeasured", stage="measure", font=FACE, cause=type(exc).__name__)
        if result["status"] != "measured" or not result["glyph_count"] or not result["fonts"]:
            stop("UNKNOWN", "glyphs_unmeasured", stage="measure", font=FACE,
                 cause=result.get("reason"), missing=result.get("missing_clusters", []))
        estimate = measure_text(line, size=size, family=FACE, include_headroom=False,
                                weight="bold" if bold else "normal")
        ink = result.get("ink_bounds_relative_to_baseline")
        if (not ink or len(ink) != 4
                or not all(math.isfinite(v) for v in (*ink, estimate, result["advance_px"],
                                                       result["advance_without_kerning_px"]))):
            stop("UNKNOWN", "invalid_ink_bounds", stage="measure")
        x, _, w, h = ink
        width = max(result["advance_px"], result["advance_without_kerning_px"], x+w, estimate) - min(x, 0)
        if not all(math.isfinite(v) and v > 0 for v in (width, h)):
            stop("UNKNOWN", "invalid_ink_bounds", stage="measure")
        record = {"family": FACE, "font_pt": pt, "bold": bold, "engine": result["engine"],
                  "advance_px": result["advance_px"], "without_kerning_px": result["advance_without_kerning_px"],
                  "text_measure_px": estimate, "width_px": width, "ink_height_px": h,
                  "faces": [{k: f[k] for k in ("sha256", "face_index", "weight")} for f in result["fonts"]]}
        self.cache[key] = record
        return record


def _breaks(text):
    """Preserve every character. Never split a Latin token or combining sequence."""
    yield (text,), 0
    for i in range(2, len(text)-1):
        a, b = text[i-1:i+1]
        if b in "，、：；。！？%）】》”’：,.!?)]}" or b.isspace():
            continue
        if a in "，、；：/" and ("\u3400" <= b <= "\u9fff" or b.isascii() and b.isalnum()):
            yield (text[:i], text[i:]), 0
        elif all("\u3400" <= c <= "\u9fff" for c in (a, b)):
            yield (text[:i], text[i:]), 1


@dataclass(frozen=True)
class Variant:
    lines: tuple[str, ...]
    width: int
    height: int
    penalty: int


def dimensions(records, pt):
    """Reserve one em on each side and accommodate measured ink on every line."""
    em = pt/.75
    width = max(7.25*em, max(r["width_px"] for r in records)+2*em)
    height = max(4*em, sum(max(1.45*em, r["ink_height_px"]) for r in records)+1.65*em)
    return 4*math.ceil(width/4), 4*math.ceil(height/4)


def _variants(text, pt, font, old):
    best = {}
    for lines, penalty in _breaks(text):
        measured = [font.measure(line, pt) for line in lines]
        width, height = dimensions(measured, pt)
        sizes = [(width, height)]
        if old and width <= old[2] and height <= old[3]:
            sizes.append((old[2], old[3]))
        rank = (len(lines), penalty, max(m["width_px"] for m in measured),
                abs(2*len(lines[0])-len(text)), lines)
        for size in sizes:
            if size not in best or rank < best[size][0]:
                best[size] = (rank, Variant(lines, *size, penalty))
    return [item[1] for item in best.values()]


def _apart(a, b, gap):
    x, y, w, h = a
    u, v, r, s = b
    return x+w+gap <= u or u+r+gap <= x or y+h+gap <= v or v+s+gap <= y


def _inside(box, slot):
    x, y, w, h = box
    u, v, r, s = slot
    return w > 0 and h > 0 and x >= u and y >= v and x+w <= u+r and y+h <= v+s


def layout_issue(frames, slot, obstacles, placement, pt):
    """Shared hard constraints for solver candidates and encoded readback."""
    a, b = (frames[key] for key in NODES)
    if not _inside(a, slot) or not _inside(b, slot):
        return "outside_slot"
    if b[0]-a[0]-a[2] < math.ceil(2.6*pt/.75):
        return "state_gap"
    delta = b[1]+b[3]/2-a[1]-a[3]/2
    offset = .75*min(a[3], b[3])
    if ((placement == "lower" and delta < offset) or (placement == "upper" and delta > -offset)
            or (placement == "row" and delta != 0)):
        return "placement"
    gap = math.ceil(.5*pt/.75)
    if any(not _apart(rect, other, gap) for rect in (a, b) for other in obstacles.values()):
        return "obstacle"
    return None


def _events(lo, hi, preferred, blocks, axis, size, margin):
    if lo > hi:
        return ()
    values = {lo, hi}
    for block in blocks:
        values.update((math.floor(block[axis]-size-margin), math.ceil(block[axis]+block[axis+2]+margin)))
    values.update(round(v) for v in preferred)
    return sorted({max(lo, min(hi, v)) for v in values})


def _pairs(slot, blocks, variants, previous, placement, pt):
    """Use interval endpoints, prior anchors and obstacle contact events in whole px."""
    l, t, width, height = slot
    r, bottom = l+width, t+height
    a, b = variants
    wa, ha, wb, hb = a.width, a.height, b.width, b.height
    gap, margin = math.ceil(2.6*pt/.75), math.ceil(.5*pt/.75)
    if wa+gap+wb > width or max(ha, hb) > height:
        return
    space = min(width-wa-wb, max(gap, round(width*.20)))
    ax0 = l+(width-wa-wb-space)/2
    ay0 = t+(height-ha)/2
    by0 = t+height*{"row": .5, "lower": .81, "upper": .19}[placement]-hb/2
    old_a, old_b = (previous.get(k) for k in NODES)
    xa, ya = [ax0], [ay0]
    if old_a:
        xa.extend((old_a[0], old_a[0]+(old_a[2]-wa)/2))
        ya.extend((old_a[1], old_a[1]+(old_a[3]-ha)/2))
    if placement == "row":
        ya.extend((t+(hb-ha)/2, bottom-(hb+ha)/2))
        for e in blocks:
            ya.extend((math.floor(e[1]-margin-(hb+ha)/2), math.ceil(e[1]+e[3]+margin+(hb-ha)/2)))
    ax = _events(l, r-wa-gap-wb, xa, blocks, 0, wa, margin)
    ay = _events(t, bottom-ha, ya, blocks, 1, ha, margin)
    for x, y in product(ax, ay):
        first = (x, y, wa, ha)
        bx = _events(x+wa+gap, r-wb, [x+wa+space, *([old_b[0]] if old_b else [])], blocks, 0, wb, margin)
        if placement == "row":
            by = (y+(ha-hb)//2,)
        else:
            shift = (.75 if placement == "lower" else -.75)*min(ha, hb)
            threshold = y+(ha-hb)/2+shift
            targets = [by0, math.floor(threshold), math.ceil(threshold)]
            if old_b:
                targets.append(old_b[1]+(old_b[3]-hb)/2)
            by = _events(t, bottom-hb, targets, blocks, 1, hb, margin)
        for u, v in product(bx, by):
            last = (u, v, wb, hb)
            change_a = int(bool(old_a) and tuple(old_a) != first)
            change_b = int(bool(old_b) and tuple(old_b) != last)
            distance = (x-ax0)**2+(y-ay0)**2
            if old_a:
                distance = (x+wa/2-old_a[0]-old_a[2]/2)**2 + (y+ha/2-old_a[1]-old_a[3]/2)**2
            distance += (v-by0)**2+(u-x-wa-space)**2
            if old_b and placement == "row":
                distance += (u-old_b[0])**2+(v-old_b[1])**2
            key = (change_a, change_b, len(a.lines)+len(b.lines)-2, a.penalty+b.penalty,
                   distance, abs(x+u+wb-2*l-width), first, last, a.lines, b.lines)
            yield key, first, last


def _select(options, slot, obstacles, previous, placement, pt, search):
    limits = search["limits"]
    shortlist = []
    active = [box for box in obstacles.values() if not _apart(slot, box, math.ceil(.5*pt/.75))]
    for variants in product(*options):
        for key, a, b in _pairs(slot, active, variants, previous, placement, pt):
            if search["layouts"] >= limits["layouts"]:
                stop("SEARCH_INCOMPLETE", "layout_budget", search=search)
            search["layouts"] += 1
            frames = {"from": list(a), "to": list(b)}
            issue = layout_issue(frames, slot, obstacles, placement, pt)
            if issue:
                rejected = search["rejected"]
                rejected[issue] = rejected.get(issue, 0)+1
                continue
            search["feasible_layouts"] += 1
            if len(shortlist) < limits["routes"]+1 or key < shortlist[-1][0]:
                insort(shortlist, (key, frames, variants), key=lambda item: item[0])
                if len(shortlist) > limits["routes"]+1:
                    shortlist.pop()
    best = None
    for key, frames, variants in shortlist:
        if best and key >= best[0]:
            break
        if search["routes"] >= limits["routes"]:
            search["route_limit_hit"] = True
            break
        route = route_connection(boxes={**frames, **obstacles}, edge=EDGE, area=slot, direction="right",
                                 routing=ROUTING, stroke_width=STROKE)
        search["routes"] += 1
        search["route_candidates"] += route["candidates"]
        if route["status"] != "ROUTED":
            search["rejected_routes"].append({"status": route["status"], "reason": route.get("reason")})
            continue
        a, b = frames["from"], frames["to"]
        direct = math.hypot(b[0]-a[0]-a[2], b[1]+b[3]/2-a[1]-a[3]/2)
        extra = max(0., route["length"]-direct)
        reversals = int(route["from_port"] == "left")+int(route["to_port"] == "right")
        rank = (*key[:4], key[4]+extra**2+reversals*(pt/.75)**2, *key[5:])
        if best is None or rank < best[0]:
            best = rank, frames, variants, route
    if best is None:
        reason = ("route_budget" if search["route_limit_hit"] else
                  "no_verified_route" if shortlist else "no_verified_layout_event")
        stop("SEARCH_INCOMPLETE", reason, search=search)
    return best


def solve(slot, obstacles, previous, op, font):
    pt, placement = op.get("font_pt", 18), op.get("placement", "row")
    search = {"limits": {**LIMITS, **op.get("budget", {})}, "layouts": 0, "feasible_layouts": 0,
              "routes": 0, "route_candidates": 0, "route_limit_hit": False,
              "rejected": {}, "rejected_routes": [], "scope": "bounded layout events and native routes"}
    for key, box in obstacles.items():
        if _inside(slot, box):
            stop("INFEASIBLE", "state_slot_covered", blocker=key, slot_px=slot, search=search)
    options = [_variants(label, pt, font, previous.get(key)) for key, label in zip(NODES, op["labels"])]
    # Width and height are coupled by the permitted line breaks. Separate minima
    # can both be in range while every real pair exceeds at least one dimension.
    envelopes = []
    for a, b in product(*options):
        span = a.width+b.width+math.ceil(2.6*pt/.75)
        height = max(a.height, b.height)
        if placement != "row":
            height = max(height, math.ceil((a.height+b.height)/2+.75*min(a.height, b.height)))
        envelopes.append((span, height))
    search.update(min_span_px=min(w for w, _ in envelopes), min_height_px=min(h for _, h in envelopes),
                  variants=[len(o) for o in options])
    if not any(w <= slot[2] and h <= slot[3] for w, h in envelopes):
        stop("INFEASIBLE", "state_slot_too_small", slot_px=slot, search=search,
             scope="one or two permitted lines per label, fixed type size and declared relative placement")
    rank, frames, variants, route = _select(options, slot, obstacles, previous, placement, pt, search)
    search.update(selected_rank=list(rank[:6]), preserved=[k for k in NODES if frames[k] == previous.get(k)])
    return {"status": "ROUTED", "frames_px": frames, "labels": list(op["labels"]), "placement": placement,
            "lines": {k: list(v.lines) for k, v in zip(NODES, variants)}, "font_pt": pt, "route": route,
            "slot_px": slot, "search": search, "post_edit": "not_measured"}
