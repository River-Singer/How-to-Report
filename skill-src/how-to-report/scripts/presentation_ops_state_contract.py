"""Declarative request contract for one managed, native state transition."""
from __future__ import annotations

import unicodedata

from presentation_ops_common import OpsError


KINDS = ("state_pair.insert", "state_pair.reflow")
ROLES = ("heading", "divider", "data", "footer")
OBJECTS = ("edge", "from", "to")
NODES = OBJECTS[1:]
FACE = "Microsoft YaHei"
ADAPTER = "native-state-pair.v1"
LIMITS = {"layouts": 100_000, "routes": 24}
_REQUIRED = ("op", "page_id", "slot", "labels")
_OPTIONAL = ("placement", "font_pt", "budget")


def _invalid(reason, field, **details):
    raise OpsError("INVALID_INPUT", reason, stage="request", field=field, **details)


def _keys(item, path, required, optional=()):
    if type(item) is not dict or set(item) - set(required) - set(optional) or set(required) - set(item):
        _invalid("invalid_state_fields", path, required=list(required), optional=list(optional))


def _has_controls(text):
    return any(unicodedata.category(c).startswith("C") or c in "\u2028\u2029" for c in text)


def _string(text, field):
    if type(text) is not str or not text.strip() or _has_controls(text):
        _invalid("invalid_string", field)


def supported_line(text):
    """Shaping a single LTR line cannot certify a line break, tab or bidi run."""
    return not _has_controls(text) and not any(unicodedata.bidirectional(c) in ("R", "AL") for c in text)


def _bindings(items, names, path):
    _keys(items, path, names)
    seen = set()
    for role in names:
        field = f"{path}.{role}"
        ref = items[role]
        _keys(ref, field, ("object_id", "binding"))
        _string(ref["object_id"], field + ".object_id")
        if ref["object_id"] in seen:
            _invalid("duplicate_target", field + ".object_id", object_id=ref["object_id"])
        seen.add(ref["object_id"])
        path_value = ref["binding"]
        if (type(path_value) is not list or not path_value or
                any(type(index) is not int or index < 0 for index in path_value)):
            _invalid("invalid_binding", field + ".binding", object_id=ref["object_id"])


def _required(kind):
    return (*_REQUIRED, "target") if kind == KINDS[1] else _REQUIRED


def validate_state(op, path):
    _keys(op, path, _required(op["op"]), _OPTIONAL)
    _string(op["page_id"], path + ".page_id")
    _bindings(op["slot"], ROLES, path + ".slot")
    labels = op["labels"]
    if type(labels) is not list or len(labels) != 2:
        _invalid("state_pair_required", path + ".labels")
    for i, text in enumerate(labels):
        field = f"{path}.labels[{i}]"
        _string(text, field)
        if len(text) > 40 or text != text.strip() or not supported_line(text):
            _invalid("unsupported_label", field, expected="1..40 characters, single trimmed LTR or CJK label")
    if labels[0] == labels[1]:
        _invalid("indistinguishable_states", path + ".labels")
    if op.get("placement", "row") not in ("row", "lower", "upper"):
        _invalid("invalid_placement", path + ".placement")
    pt = op.get("font_pt", 18)
    if type(pt) not in (float, int) or not 12 <= pt <= 30 or round(pt, 2) != pt:
        _invalid("invalid_font_pt", path + ".font_pt", expected="12..30 pt, at most two decimals")
    budget = op.get("budget", {})
    _keys(budget, path + ".budget", (), LIMITS)
    for key, value in budget.items():
        if type(value) is not int or not 0 <= value <= LIMITS[key]:
            _invalid("invalid_integer", f"{path}.budget.{key}", expected=f"integer 0..{LIMITS[key]}")
    if "target" in op:
        target = op["target"]
        _keys(target, path + ".target", ("pair_id", "revision", "objects"))
        _string(target["pair_id"], path + ".target.pair_id")
        if type(target["revision"]) is not int or not 1 <= target["revision"] < 2**63:
            _invalid("invalid_integer", path + ".target.revision")
        _bindings(target["objects"], OBJECTS, path + ".target.objects")


def describe_state(kind, available):
    reflow = kind == KINDS[1]
    def bindings(roles, offset):
        return {name: {"object_id": f"obj-{name}", "binding": [0, 0, 0, offset+i]}
                for i, name in enumerate(roles)}

    example = {"op": kind, "page_id": "page-A", "slot": bindings(ROLES, 2),
               "labels": ["待处理", "已关闭，等待归档" if reflow else "已关闭"],
               "placement": "lower" if reflow else "row", "font_pt": 18}
    parameters = {"op": kind, "page_id": "nonempty_string",
                  "slot": {role: "{object_id,binding}" for role in ROLES},
                  "labels": "two distinct trimmed labels of 1..40 characters each",
                  "placement": ["row", "upper", "lower"], "font_pt": "12..30 pt, default 18",
                  "budget": {k: {"min": 0, "max": v, "default": v} for k, v in LIMITS.items()}}
    if reflow:
        example["target"] = {"pair_id": "state-example", "revision": 2, "objects": bindings(OBJECTS, 6)}
        parameters["target"] = "checks.state_pair.target from the last effective state-pair commit"
        parameters["font_pt"] = "12..30 pt, default previous font_pt"
    return {
        "within": ["plan", "apply"], "required": list(_required(kind)), "optional": list(_OPTIONAL),
        "parameters": parameters, "available": available, "editable_as": "native_shapes",
        "max_batch_size": 1, "apply_requires": ["plan_hash"], "downgrade": "reject",
        "scope": ("One native arrow and two text rectangles. Slot is left of an existing chart on a measured, "
                  "plain slide. Reflow requires the same slot and current managed target. Omitted placement "
                  "and font_pt retain previous values on reflow."),
        "requires": [FACE, "local HarfBuzz/fontTools measurement", "verified slide geometry"],
        "statuses": ["ROUTED", "INFEASIBLE", "SEARCH_INCOMPLETE", "UNKNOWN"],
        "evidence": {"positive": "test_presentation_ops_state.StateTests.test_insert_reflow_and_undo",
                     "negative": "test_presentation_ops_state.StateTests.test_reflow_ownership",
                     "visibility": "not_measured", "post_edit": "not_measured"},
        "example": example,
    }
