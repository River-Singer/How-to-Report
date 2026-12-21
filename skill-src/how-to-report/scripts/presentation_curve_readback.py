"""Check the native connector curves actually stored after PowerPoint edits.

The static radius and physical endpoint contact answer different questions.
Use the current artifact's slide order and transformed endpoints. Never replay
author handles or infer a movement guarantee from a valid saved connector.
"""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from presentation_curve_geometry import EMU, native_commands, native_radius, segments
from presentation_curve_router import validate_routing

_CURVES = {f"curvedConnector{n}" for n in range(2, 6)}
_LINES = {"line", "straightConnector1"}
_BENT = {f"bentConnector{n}" for n in range(2, 6)}


def _adjustments(geom, preset, ns):
    """Accept native defaults or the complete ordered list. Partial lists may be repaired on open."""
    if not len(geom):
        return {}
    if len(geom) != 1 or geom[0].tag != ns + "avLst":
        raise ValueError("ambiguous_adjustments")
    guides = geom[0]
    if not len(guides):
        return {}
    if preset == "line" or len(guides) != int(preset[-1]) - 2:
        raise ValueError("incomplete_or_extra_adjustments")
    values = {}
    for i, guide in enumerate(guides, 1):
        key = f"adj{i}"
        match = re.fullmatch(r"val\s+([+-]?[0-9]{1,10})", guide.get("fmla", ""))
        if (guide.tag != ns + "gd" or len(guide) or guide.get("name") != key
                or not match or abs(int(match[1])) > 2147483647):
            raise ValueError("unsupported_adjustment")
        values[key] = int(match[1])
    return values


def _measure(row, edge, props, geom, ns, *, exact):
    endpoints = edge["start"], edge["end"]
    if any(x["point_emu"] is None for x in endpoints):
        raise ValueError("unresolved_world_endpoints")
    start, end = (x.get("point_emu_ratio", x["point_emu"]) for x in endpoints)
    if start is None or end is None:
        raise ValueError("unsupported_endpoint_precision")
    transforms = props.findall(ns + "xfrm")
    if len(transforms) != 1 or props.find(ns + "custGeom") is not None:
        raise ValueError("ambiguous_geometry")
    angle = transforms[0].get("rot", "0")
    if not re.fullmatch(r"[+-]?[0-9]{1,10}", angle) or int(angle) % 5400000:
        raise ValueError("unsupported_rotation")
    turns = int(angle) // 5400000
    preset = "line" if row["preset"] in _LINES else row["preset"]
    guides = _adjustments(geom, preset, ns)
    row.update(rotation_deg=90*(turns % 4), adjustments=guides)
    # Keep the common reader's EMU precision through the radius calculation.
    # Converting to binary pixels first can give 7.999999999999999 for 8 px.
    # World spans include flips, group scaling and the signs of all quarter turns.
    a, b = (tuple(Fraction(str(v))/EMU for v in pt) for pt in (start, end))
    if a == b:
        raise ValueError("coincident_endpoints")
    commands = native_commands(a, b, preset, guides, 90*(turns % 2))
    try:
        path = segments([[cmd[0], *map(float, cmd[1:])] for cmd in commands])
    except ValueError as exc:
        raise ValueError("unsupported_coordinate_range") from exc
    exact_path = [(tuple(prev[-2:]), *zip(cmd[1::2], cmd[2::2])) for prev, cmd in pairwise(commands)]
    if preset != "line":
        radii = [native_radius(part) for part in exact_path]
        if not all(radii):
            raise ValueError("nonregular_curve")
        row["min_radius_px"] = float(min(radii))
    return exact_path if exact else path


def native_paths(page: dict, root: ET.Element, *, exact: bool = False):
    """Yield (record, page-pixel segments or None, connector XML) on one verified slide.

    Keep unmeasured connectors in the stream so each check can report its
    domain. A line has a path and no radius. Bent connectors have no path.
    exact=True keeps rational controls at the common endpoint reader's precision.
    """
    # doctor loads the common package when extracting the matching PPTX facts.
    from pptx_visibility import A, P, native_uint, visible_elements

    lookup = defaultdict(list)
    for edge in page["connections"]["connectors"]:
        lookup[edge["native_id"]].append(edge)
    location = {k: page[k] for k in ("page_index", "page_id", "slide_part")}
    for ordinal, node in enumerate(visible_elements(root, P + "cxnSp"), 1):
        props = node.findall(P + "spPr")
        geoms = props[0].findall(A + "prstGeom") if len(props) == 1 else []
        preset = geoms[0].get("prst") if len(geoms) == 1 else None
        names = node.findall(f"{P}nvCxnSpPr/{P}cNvPr")
        key = native_uint(names[0].get("id")) if len(names) == 1 else None
        idx = str(key) if key is not None else None
        row = dict(**location, connector_index=ordinal, native_id=idx, preset=preset, name=None,
                   reason=None, min_radius_px=None, both_contact=None, bound_ends=None, start=None, end=None)
        path = None
        matches = lookup.get(idx, [])
        if idx is None or len(matches) != 1:
            row["reason"] = "missing_or_ambiguous_id"
        elif (preset not in _CURVES and preset not in _LINES) or matches[0]["preset"] != preset:
            row["reason"] = "unsupported_preset"
        else:
            edge = matches[0]
            row.update({k: edge[k] for k in ("name", "bound_ends", "both_contact", "start", "end")})
            try:
                path = _measure(row, edge, props[0], geoms[0], A, exact=exact)
            except ValueError as exc:
                row["reason"] = str(exc)
        yield row, path, node


def slide_problem(pptx: Path | None, facts: dict | None, parts: list[str]) -> str | None:
    """Require the complete sequence of shown slide parts verified against their bytes."""
    if not pptx:
        return "missing_pptx"
    if not facts or facts["mapping"] != "presentation_order":
        return "no_verified_presentation_order"
    if parts != [p["slide_part"] for p in facts["pages"] if not p["slide_hidden"]]:
        return "missing_or_changed_slide"
    return None


class RouteRadiusCheck:
    """One opt-in check, local to the current doctor invocation."""

    def __init__(self, required_px: float):
        self.required = validate_routing({"min_radius": required_px})["min_radius"]
        self._parts: list[str] = []
        self._rows: list[dict] = []

    def observe(self, page: dict, data: bytes, root: ET.Element) -> None:
        if sha256(data).hexdigest() != page["slide_sha256"]:
            return
        self._parts.append(page["slide_part"])
        limit = Fraction(str(self.required))
        for row, path, _ in native_paths(page, root, exact=True):
            if row["preset"] in _LINES or row["preset"] in _BENT:
                continue
            radius = row["min_radius_px"]
            if radius == self.required:
                # Two distinct values can round to the same display number.
                # Only ties need a second look at the unrounded control points.
                radius = min(native_radius(part) for part in path)
                if radius != limit:
                    row["rounded_to_limit"] = True
            row["status"] = ("unverified" if radius is None else
                             "pass" if radius >= limit else "below_limit")
            self._rows.append(row)

    def finish(self, pptx: Path | None, facts: dict | None) -> tuple[dict, list[dict]]:
        problem = slide_problem(pptx, facts, self._parts)
        if not problem and not self._rows:
            problem = "no_native_curves"
        rows = [] if problem else self._rows
        radii = [r["min_radius_px"] for r in rows if r["min_radius_px"] is not None]
        low = sum(r["status"] == "below_limit" for r in rows)
        unknown = len(rows)-len(radii)
        status = "failed" if low else "unverified" if problem or unknown else "pass"
        summary = dict(status=status, required_px=self.required, measured=len(radii),
                       below_limit=low, unverified=unknown, min_radius_px=min(radii, default=None),
                       reason=problem, curves=rows, stage="saved_pptx", clearance="not_measured",
                       future_movement="not_measured")
        verify = f'report_engine.py doctor --pptx "{pptx or "report.pptx"}" --route-min-radius {self.required}'
        issues = []
        for row in rows or [{"status": "unverified", "reason": problem}]:
            if row["status"] == "pass":
                continue
            failed = row["status"] == "below_limit"
            issues.append({
                "code": "DOC_ROUTE_RADIUS_BELOW_LIMIT" if failed else "DOC_ROUTE_RADIUS_UNVERIFIED",
                "severity": "P0_BLOCKER", "category": "layout_geometry",
                "page_id": row.get("page_id"), "block_id": row.get("native_id"),
                "actual": row, "expected": {"min_radius_px": self.required},
                "root_cause": ("The saved native connector bends more tightly than requested."
                               if failed else f"Radius could not be verified ({row['reason']})."),
                "fix_hint": ("Recompute the layout or adjust node spacing, save and check the edited file again."
                             if failed else "Check the saved PPTX, slide order, native curve, transform and guides."),
                "verify_cmd": verify,
            })
        return summary, issues
