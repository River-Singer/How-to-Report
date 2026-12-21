"""Optional saved-PPTX connector/third-party text-frame clearance check.

Work entirely in page pixels. Test the current centerline against the closed
frame first and then a conservative axis-aligned expansion. Neither observation
is a statement about glyph damage, z order, marker ink or movement in Office.
"""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

from presentation_curve_geometry import EMU, box_contact, padded
from presentation_curve_readback import native_paths, slide_problem
from presentation_curve_router import validate_routing

_MAX_CONNECTORS = 4096
_MAX_PAIRS = 32768
_MAX_FINDINGS = 512
_MAX_STROKE_EMU = 20_116_800  # ST_LineWidth, as in pptx_shapes.formula
_MESSAGES = {
    "frame_contact": ("DOC_ROUTE_TEXT_FRAME_CONTACT",
                      "The saved connector centerline touches a third-party text frame.",
                      "Reroute or move the node, then inspect the saved slide and its rendered text."),
    "clearance_conflict": ("DOC_ROUTE_TEXT_CLEARANCE",
                           "The saved connector enters the expanded text-frame exclusion zone.",
                           "Increase space around the label or recompute the route, then check this file again."),
    "unverified": ("DOC_ROUTE_TEXT_UNVERIFIED",
                   "The requested connector-to-text clearance could not be verified.",
                   "Check the reported reason, presentation order, object IDs, frames, stroke width and connector geometry."),
}


def _frames(root):
    """One canonical ID per nonempty text-bearing shape, including covered frames."""
    from pptx_visibility import A, drawing_layers, native_uint

    proof, paragraphs = drawing_layers(root, set(), strict_frames=True)
    frames = {}
    for paragraph in paragraphs:
        if paragraph.table or not any((t.text or "").strip() for t in paragraph.element.iter(A+"t")):
            continue
        native = native_uint(paragraph.native_id)
        key = str(native) if native is not None else paragraph.native_id
        raw = paragraph.box
        if key in frames:
            continue
        # Group mappings in drawing_layers are exact rational EMU (l,t,r,b).
        if raw is None or any(abs(x) > 10**9 * EMU for x in raw):
            frames[key] = None
            continue
        l, t, r, b = (x / EMU for x in raw)
        frames[key] = [l, t, r-l, b-t] if r > l and b > t else None
    return frames, proof["unsupported"]


def _stroke(node):
    from pptx_visibility import A, P, native_uint

    lines = node.findall(f"{P}spPr/{A}ln")
    if len(lines) != 1 or lines[0].find(A+"noFill") is not None:
        return None
    width = native_uint(lines[0].get("w"))
    return Fraction(width, EMU) if width and width <= _MAX_STROKE_EMU else None


def _contact(path, box):
    uncertain = False
    for segment in path:
        hit = box_contact(segment, box)
        if hit:
            return True
        uncertain |= hit is None
    return None if uncertain else False


def _compare(path, frame, padding):
    if frame is None:
        return "unverified", "unresolved_text_frame"
    for margin, status in ((0, "frame_contact"), (padding, "clearance_conflict")):
        hit = _contact(path, padded(frame, margin))
        if hit is None:
            return "unverified", "intersection_budget_exhausted"
        if hit:
            return status, None
    return "pass", None


def _issue(verify, required, row, detail):
    code, reason, hint = _MESSAGES[detail["status"]]
    actual = {k: v for k, v in row.items() if k != "findings"}
    return dict(code=code, severity="P0_BLOCKER", category="layout_geometry",
                page_id=row.get("page_id"), block_id=row.get("native_id"),
                actual={**actual, **detail}, expected={"text_clearance_px": required},
                root_cause=reason, fix_hint=hint, verify_cmd=verify)


class RouteTextCheck:
    """Bound pair work and retain every observed failure up to the receipt limit."""

    def __init__(self, required_px: float):
        self.required = validate_routing({"clearance": required_px})["clearance"]
        self._parts: list[str] = []
        self._rows: list[dict] = []
        self._attempts = 0
        self._findings = 0
        self._exhausted = False

    def observe(self, page: dict, data: bytes, root: ET.Element) -> None:
        if sha256(data).hexdigest() != page["slide_sha256"]:
            return
        self._parts.append(page["slide_part"])
        if self._exhausted:
            return
        frames = None
        unknown: list[str] = []
        for edge, path, node in native_paths(page, root, exact=True):
            if len(self._rows) >= _MAX_CONNECTORS:
                self._exhausted = True
                return
            if frames is None:
                frames, unknown = _frames(root)
            row = {k: edge[k] for k in ("page_id", "page_index", "slide_part", "connector_index",
                                         "native_id", "name", "preset", "both_contact")}
            # The referenced object alone is exempt, never its group or sibling.
            excluded = {end["target_id"] for end in (edge["start"], edge["end"])
                        if end and end["bound"] and end["contact"] is True}
            stroke = _stroke(node)
            row.update(excluded_endpoint_ids=sorted(excluded), stroke_px=float(stroke) if stroke else None,
                       checked_pairs=0, findings=[])
            self._rows.append(row)
            if unknown or path is None or stroke is None:
                reason = (",".join(unknown) or edge["reason"] or "missing_or_invalid_stroke")
                row["findings"].append(dict(status="unverified", reason=reason))
            else:
                # Compare the declared gap and half-width before any rounding for display.
                padding = Fraction(str(self.required)) + stroke/2
                row["padding_px"] = float(padding)
                for key, frame in frames.items():
                    if key in excluded:
                        continue
                    if self._attempts >= _MAX_PAIRS:
                        self._exhausted = True
                        return
                    self._attempts += 1
                    status, reason = _compare(path, frame, padding)
                    if status != "unverified":
                        row["checked_pairs"] += 1
                    if status != "pass":
                        row["findings"].append(dict(status=status, reason=reason, text_native_id=key,
                                                    text_frame_xywh_px=list(map(float, frame)) if frame else None))
                        if self._findings + len(row["findings"]) >= _MAX_FINDINGS:
                            self._exhausted = True
                            return
                if not row["checked_pairs"] and not row["findings"]:
                    row["findings"].append(dict(status="unverified", reason="no_third_party_text_frames"))
            self._findings += len(row["findings"])
            if self._findings >= _MAX_FINDINGS:
                self._exhausted = True
                return

    def finish(self, pptx: Path | None, facts: dict | None) -> tuple[dict, list[dict]]:
        problem = slide_problem(pptx, facts, self._parts)
        rows = [] if problem else self._rows
        if not problem:
            if self._exhausted:
                problem = "inspection_budget_exhausted"
            elif not rows:
                problem = "no_native_connectors"
        verify = f'report_engine.py doctor --pptx "{pptx or "report.pptx"}" --route-text-clearance {self.required}'
        failures = [(row, detail) for row in rows for detail in row["findings"]]
        if problem:
            failures.append(({}, dict(status="unverified", reason=problem)))
        counts = Counter(d["status"] for _, d in failures)
        status = ("failed" if counts["frame_contact"] or counts["clearance_conflict"] else
                  "unverified" if counts["unverified"] else "pass")
        summary = dict(status=status, reason=problem, stage="saved_pptx", required_px=self.required,
                       basis="closed_text_frame_plus_axis_aligned_clearance_and_half_declared_stroke",
                       checked_pairs=sum(r["checked_pairs"] for r in rows), frame_contacts=counts["frame_contact"],
                       clearance_conflicts=counts["clearance_conflict"], unverified=counts["unverified"],
                       limits=dict(connectors=_MAX_CONNECTORS, pairs=_MAX_PAIRS, findings=_MAX_FINDINGS),
                       connectors=rows, text_scope="nonempty_slide_shapes", arrowheads="not_measured", glyph_ink="not_measured",
                       future_movement="not_measured")
        return summary, [_issue(verify, self.required, r, d) for r, d in failures]
