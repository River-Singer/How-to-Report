"""One operation registry, request validator and dispatcher for Python and CLI."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import re

from presentation_ops_common import (
    INSPECT_FIELDS, OBJECT_FIELDS, RETURN_FIELDS, SCHEMA, OpsError,
)
from presentation_ops_layers_order import MAX_MEMBERS, MAX_STATES
from presentation_ops_state_contract import KINDS as STATE_OPS, describe_state, validate_state


_VERSION = ("project_id", "base_revision", "manifest_hash")
_BASE = ("project", *_VERSION)
_EDIT_OPTIONS = ("protect", "requirements", "return")
_RECEIPT = ("project_kind", "project_id", "current_revision", "manifest_hash", "read_only",
            "source_sha256", "artifact_sha256", "fidelity_baseline")
_EDIT_RESULT = ("operation_id", "base_revision", "request_hash", "result_revision",
                "result_manifest_hash", "result_artifact_sha256", "result_available",
                "replayed", "recovery")
_RUN = ("op", "object_id", "run_id", "expected_text", "text")
_LAYER = ("op", "page_id", "members")
_PAIRS = ("must_below", "groups", "can_flip", "requestable", "allow_overlap", "allow_group")
_EDITABLE_AS = {"text.run": "native_text", "layer.compose": "native_shapes",
                **dict.fromkeys(STATE_OPS, "native_shapes")}
_ERRORS = ("INVALID_INPUT", "UNSUPPORTED", "CONFLICT", "VALIDATION_FAILED", "IO_ERROR")
_TEST_MODULE = "test_presentation_ops_api.OperationTests."
_RUN_EXAMPLE = {"op": "text.run", "object_id": "obj-B2", "run_id": "run-B2a",
                "expected_text": "待处理", "text": "已关闭"}
_EXAMPLES = {
    "project": "deck.htrops", "input": "original.pptx", "output": "export.pptx",
    "project_id": "deck-A", "base_revision": 1, "manifest_hash": "0" * 64,
    "operation_id": "edit-001", "operations": [_RUN_EXAMPLE],
}


def _operation(mode, required, optional, returns, scope, evidence, *,
               backend="local_native",
               positive="test_two_entry_points_edit_export_and_undo",
               negative="test_failure_paths_preserve_revision", **example):
    return {
        "mode": mode, "required": ("schema", "action", *required), "optional": optional,
        "returns": returns, "scope": scope, "example": example, "backend": backend,
        "evidence": {"level": evidence, "positive": _TEST_MODULE + positive,
                     "negative": _TEST_MODULE + negative, "powerpoint": "not_run",
                     "visibility": "not_measured", "business": "not_run"},
    }


# Only top-level actions are dispatchable. Batch members depend on bindings,
# permissions and the protected set at a specific revision.
_OPERATIONS = {
    "capabilities": _operation(
        "read", (), ("operation",), ("operations", "primitives", "assets"),
        "Inspect the protocol or one action without opening a project.", "registry",
        backend="registry", positive="test_registry_and_live_catalogs",
        negative="test_registry_distinguishes_unavailable_unknown_and_missing", operation="apply"),
    "native-import": _operation(
        "create", ("project", "input"), (), (*_RECEIPT, "pages", "opaque_parts", "checks"),
        "Archive a local PPTX in a new managed project. Never overwrite the source.", "archive_readback"),
    "native-inspect": _operation(
        "read", ("project",), (*_VERSION, "fields"),
        (*_RECEIPT, "page_count", "part_count", "object_count", "checks"),
        "Read the current package inventory. Legacy XML directories are read-only.", "package_structure",
        fields=["pages", "relationships"]),
    "object.list": _operation(
        "read", ("project",),
        (*_VERSION, "page_id", "page", "object_id", "name", "type", "fields"),
        (*_RECEIPT, "objects", "count", "ambiguous"),
        "Exact filters return all matching candidates. Sibling order is local to the parent.", "object_index",
        page=2, name="同名", fields=["native_id", "parent_id", "sibling_index", "runs"]),
    "plan": _operation(
        "read", (*_BASE, "operations"), _EDIT_OPTIONS,
        (*_RECEIPT, "base_revision", "request_hash", "plan_hash", "candidate_sha256", *RETURN_FIELDS),
        "Validate a batch and read back the candidate without publishing it.", "candidate_readback",
        protect=[{"page_id": "page-A"}, {"object_id": "obj-B4", "include_dependencies": True}],
        requirements={"editable_as": "native_text", "allow_loss": False}),
    "apply": _operation(
        "write", (*_BASE, "operations", "operation_id"), (*_EDIT_OPTIONS, "plan_hash"),
        (*_RECEIPT, *_EDIT_RESULT, "plan_hash", "candidate_sha256", *RETURN_FIELDS),
        "Recheck bindings and commit once. Structural batches require their plan_hash.", "native_readback"),
    "undo": _operation(
        "write", (*_BASE, "operation_id"), (),
        (*_RECEIPT, *_EDIT_RESULT, "restored_revision", "undone_operation_id",
         "changed_ids", "changed_parts", "part_delta", "checks"),
        "Restore the latest effective change as a new revision.", "restored_archive", operation_id="undo-001",
        base_revision=2),
    "native-build": _operation(
        "export", (*_BASE, "output"), (), (*_RECEIPT, "output", "checks"),
        "Export the checked revision to a new local PPTX without editing the project.", "export_sha256"),
}

_FIELD_KINDS = {
    "project": "path", "input": "path", "output": "path",
    "page": "positive_integer", "base_revision": "positive_integer",
    "manifest_hash": "sha256", "plan_hash": "sha256",
    "name": "text", "expected_text": "text", "text": "text",
    "operations": "array", "protect": "array", "requirements": "object",
    "return": "array", "fields": "array",
    "allow_loss": "boolean", "include_dependencies": "boolean",
}
_PROJECTIONS = {"native-inspect": INSPECT_FIELDS, "object.list": OBJECT_FIELDS}


def asset_counts(template_root=None):
    """Keep the older capabilities and discover commands on the live catalogs."""
    from presentation_chart_assets import chart_assets
    from presentation_executive_templates import EXECUTIVE_PAGE_TEMPLATES
    from presentation_icons import SEMANTIC_ICONS
    from presentation_template_designs import template_design_catalog
    from presentation_ui_blocks import DIAGRAM_BLOCKS, UI_BLOCKS
    from presentation_ui_styles import style_variants_catalog
    from report_ppt import DEFAULT_TEMPLATE
    prototypes = len(template_design_catalog(template_root=template_root or DEFAULT_TEMPLATE))
    executive = len(EXECUTIVE_PAGE_TEMPLATES)
    charts = len(chart_assets())
    styles = style_variants_catalog()
    return {
        "ui_blocks_count": len(UI_BLOCKS), "diagram_blocks_count": len(DIAGRAM_BLOCKS),
        "ft_charts_count": charts, "semantic_icons_count": len(SEMANTIC_ICONS),
        "active_templates_count": prototypes + executive, "prototype_templates_count": prototypes,
        "executive_templates_count": executive,
        "style_skins_count": sum(styles[f"{key}_styles_count"]
                                 for key in ("table", "card", "flow", "chart")),
        "total_registered_assets": len(UI_BLOCKS) + prototypes + executive + charts,
    }


def _backend():
    try:
        from presentation_ops_store import dispatch
        from presentation_ops_native import edit_bytes, inspect_bytes, legacy_snapshot
        from presentation_ops_layers import compose_bytes
        from presentation_ops_state import state_bytes
        from presentation_ops_legacy import read_legacy
    except ImportError as exc:
        raise OpsError("UNSUPPORTED", "backend_unavailable", stage="backend",
                       dependency=exc.name) from exc
    if not all(callable(fn) for fn in (dispatch, edit_bytes, compose_bytes, state_bytes, inspect_bytes,
                                       legacy_snapshot, read_legacy)):
        raise OpsError("UNSUPPORTED", "backend_unavailable", stage="backend")
    return dispatch


def _describe(action, spec, available):
    names = (*spec["required"], *spec["optional"])
    example = {key: deepcopy(_EXAMPLES[key]) for key in spec["required"] if key in _EXAMPLES}
    result = {
        "schema": SCHEMA, "implemented": True, "aliases": [],
        "mode": spec["mode"], "scope": spec["scope"], "available": available,
        "backend": spec["backend"],
        "writes_project": spec["mode"] in {"create", "write"},
        "writes_output": spec["mode"] == "export", "evidence": dict(spec["evidence"]),
        "required": list(spec["required"]), "optional": list(spec["optional"]),
        "parameters": {key: _FIELD_KINDS.get(key, "nonempty_string") for key in names},
        "returns": list(spec["returns"]),
        "example": {"schema": SCHEMA, "action": action, **example, **deepcopy(spec["example"])},
    }
    if action in _PROJECTIONS:
        result.update(fields=list(_PROJECTIONS[action]), legacy="read_only")
    if "operations" in names:
        result.update(
            primitives=list(_EDITABLE_AS), return_fields=list(RETURN_FIELDS),
            max_target_objects=MAX_MEMBERS, mixed_batch=False, downgrade="reject",
            requirements={"editable_as": dict(_EDITABLE_AS), "allow_loss": False},
            protect={"exactly_one": ["object_id", "page_id"], "optional": {"include_dependencies": "boolean"}},
        )
    return result


def _capabilities(request):
    selected = request.get("operation")
    if selected is not None and selected not in _OPERATIONS and selected not in _EDITABLE_AS:
        raise OpsError("UNSUPPORTED", "unknown_operation", stage="registry",
                       field="operation", actual=selected)
    try:
        _backend()
        missing = None
    except OpsError as exc:
        missing = {"reason": exc.reason, **exc.details}
    operations = {
        action: _describe(action, spec, spec["backend"] == "registry" or missing is None)
        for action, spec in _OPERATIONS.items() if selected is None or selected == action
    }
    primitives = {}
    if selected in (None, "text.run", "plan", "apply"):
        primitives["text.run"] = {
            "within": ["plan", "apply"], "required": list(_RUN),
            "parameters": {key: _FIELD_KINDS.get(key, "nonempty_string") for key in _RUN},
            "editable_as": "native_text", "available": missing is None,
            "max_target_objects": 1, "distinct_runs": True, "downgrade": "reject",
            "scope": "Existing editable plain-text run only. Check object.list and plan first.",
            "example": dict(_RUN_EXAMPLE),
        }
    if selected in (None, "layer.compose", "plan", "apply"):
        primitives["layer.compose"] = {
            "within": ["plan", "apply"], "required": list(_LAYER), "optional": [*_PAIRS, "budget"],
            "parameters": {"op": "layer.compose", "page_id": "nonempty_string",
                           "members": "array of {object_id, binding} from object.list",
                           "budget": {"type": "integer", "min": 0, "max": MAX_STATES, "default": MAX_STATES},
                           **{key: ("ordered" if key in {"must_below", "groups"} else "unordered")
                              + " object_id pairs" for key in _PAIRS}},
            "available": missing is None, "editable_as": _EDITABLE_AS["layer.compose"],
            "min_target_objects": 2, "max_target_objects": MAX_MEMBERS, "max_batch_size": 1,
            "apply_requires": ["plan_hash"], "downgrade": "reject",
            "scope": ("Contiguous visible top-level rectangles on one slide. Require must_below or groups. "
                      "Order back to front. Groups are matching plate and text rectangles. "
                      "Allow overlap, grouping and pair reversals independently. requestable is advisory."),
            "statuses": ["OPTIMAL", "INFEASIBLE", "PROTECTED_CONFLICT", "NEEDS_PERMISSION", "SEARCH_INCOMPLETE"],
            "evidence": {"positive": "test_presentation_ops_layers.LayerTests.test_apply_export_undo",
                         "negative": "test_presentation_ops_layers.LayerTests.test_permissions",
                         "visibility": "not_measured", "post_edit": "not_measured"},
            "example": {"op": "layer.compose", "page_id": "page-A",
                        "members": [{"object_id": "label", "binding": [0, 0, 0, 2]},
                                    {"object_id": "plate", "binding": [0, 0, 0, 3]}],
                        "groups": [["plate", "label"]], "allow_group": [["plate", "label"]],
                        "allow_overlap": [["plate", "label"]], "can_flip": [["label", "plate"]]},
        }
    for kind in STATE_OPS:
        if selected in (None, kind, "plan", "apply"):
            primitives[kind] = describe_state(kind, missing is None)
    return {
        "reason": "capabilities", "committed": False, "count": len(operations),
        "operations": operations, "primitives": primitives, "backend_error": missing,
        "primitive_count": len(primitives),
        "assets": asset_counts(),
        "errors": list(_ERRORS),
        "verification": {"scope": "package_and_binding", "visual": "not_run",
                         "powerpoint": "not_run", "business": "not_run"},
    }


def _invalid(reason, field, **details):
    raise OpsError("INVALID_INPUT", reason, stage="request", field=field, **details)


def _object(value, field):
    if type(value) is not dict:
        _invalid("invalid_type", field, expected="object", actual=type(value).__name__)
    if any(type(key) is not str or not _valid_unicode(key) for key in value):
        _invalid("invalid_key", field, expected="Unicode string")


def _valid_unicode(value):
    return not re.search(r"[\ud800-\udfff]", value)


def _string(value, path, kind="nonempty_string"):
    if type(value) is not str:
        _invalid("invalid_type", path, expected="string", actual=type(value).__name__)
    if not _valid_unicode(value) or "\0" in value:
        _invalid("invalid_string", path)
    if kind != "text" and not value.strip():
        _invalid("empty_string", path)
    if kind == "sha256" and not re.fullmatch("[0-9a-f]{64}", value):
        _invalid("invalid_hash", path, expected="64 lowercase hex digits")


def _fields(value, required, optional=(), prefix=""):
    for key in required:
        if key not in value:
            _invalid("missing_field", prefix + key)
    for key, item in value.items():
        path = prefix + key
        if key not in required and key not in optional:
            _invalid("unknown_field", path, supported=[*required, *optional])
        kind = _FIELD_KINDS.get(key, "nonempty_string")
        if kind == "positive_integer":
            if type(item) is not int or not 1 <= item <= 2**63 - 1:
                _invalid("invalid_integer", path, expected=kind, actual=type(item).__name__)
        elif kind == "boolean":
            if type(item) is not bool:
                _invalid("invalid_type", path, expected=kind, actual=type(item).__name__)
        elif kind == "object":
            _requirements(item)
        elif kind == "array":
            if type(item) is not list:
                _invalid("invalid_type", path, expected="array", actual=type(item).__name__)
            if key == "operations":
                _operations(item)
            elif key == "protect":
                _protect(item)
            else:
                choices = RETURN_FIELDS if key == "return" else _PROJECTIONS[value["action"]]
                _projection(item, path, choices)
        else:
            _string(item, path, kind)


def _projection(items, path, choices):
    seen = set()
    for i, key in enumerate(items):
        field = f"{path}[{i}]"
        _string(key, field)
        if key not in choices:
            _invalid("unknown_field", field, actual=key, supported=list(choices))
        if key in seen:
            _invalid("duplicate_field", field, actual=key)
        seen.add(key)


def _layer_fields(item, path):
    for key in _LAYER:
        if key not in item:
            _invalid("missing_field", f"{path}.{key}")
    for key in item:
        if key not in (*_LAYER, *_PAIRS, "budget"):
            _invalid("unknown_field", f"{path}.{key}")
    _string(item["page_id"], path + ".page_id")
    budget = item.get("budget", MAX_STATES)
    if type(budget) is not int or not 0 <= budget <= MAX_STATES:
        _invalid("invalid_integer", path + ".budget", expected=f"integer 0..{MAX_STATES}")
    members = item["members"]
    if type(members) is not list or not 2 <= len(members) <= MAX_MEMBERS:
        _invalid("invalid_layer_selection", path + ".members", expected=f"array of 2..{MAX_MEMBERS}")
    ids = set()
    for i, member in enumerate(members):
        field = f"{path}.members[{i}]"
        _object(member, field)
        if set(member) != {"object_id", "binding"}:
            _invalid("invalid_layer_member", field, expected=["object_id", "binding"])
        key, binding = member["object_id"], member["binding"]
        _string(key, field + ".object_id")
        if key in ids:
            _invalid("duplicate_target", field + ".object_id", object_id=key)
        if (type(binding) is not list or not binding
                or any(type(v) is not int or v < 0 for v in binding)):
            _invalid("invalid_binding", field + ".binding", object_id=key)
        ids.add(key)
    grouped = set()
    for kind in _PAIRS:
        pairs = item.get(kind, [])
        if type(pairs) is not list:
            _invalid("invalid_type", f"{path}.{kind}", expected="array")
        seen = set()
        for i, pair in enumerate(pairs):
            field = f"{path}.{kind}[{i}]"
            if (type(pair) is not list or len(pair) != 2 or pair[0] == pair[1]
                    or any(type(key) is not str or key not in ids for key in pair)):
                _invalid("invalid_layer_pair", field, expected="two distinct selected object IDs")
            edge = tuple(pair) if kind == "must_below" else frozenset(pair)
            if edge in seen:
                _invalid("duplicate_layer_pair", field)
            seen.add(edge)
            if kind == "groups":
                if grouped.intersection(pair):
                    _invalid("overlapping_groups", field)
                grouped.update(pair)
    if not item.get("groups") and not item.get("must_below"):
        _invalid("missing_layer_intent", path, expected="must_below or groups")
    if set(map(frozenset, item.get("allow_group", []))) - set(map(frozenset, item.get("groups", []))):
        _invalid("unrequested_group", path + ".allow_group")


def _operations(items):
    if not items:
        _invalid("empty_batch", "operations")
    targets = set()
    for i, item in enumerate(items):
        path = f"operations[{i}]"
        try:
            _object(item, path)
            if "op" in item:
                _string(item["op"], path + ".op")
                if item["op"] in STATE_OPS:
                    if len(items) != 1:
                        raise OpsError("UNSUPPORTED", "single_state_operation_required", stage="request",
                                       field=path + ".op")
                    validate_state(item, path)
                    continue
                if item["op"] == "layer.compose":
                    if len(items) != 1:
                        raise OpsError("UNSUPPORTED", "single_layer_operation_required", stage="request",
                                       field=path + ".op")
                    _layer_fields(item, path)
                    continue
                if item["op"] != "text.run":
                    raise OpsError("UNSUPPORTED", "unsupported_primitive", stage="request",
                                   field=path + ".op", actual=item["op"], supported=list(_EDITABLE_AS))
            _fields(item, _RUN, prefix=path + ".")
            target = (item["object_id"], item["run_id"])
            if target in targets:
                _invalid("duplicate_target", path, run_id=item["run_id"])
            targets.add(target)
        except OpsError as exc:
            object_id = item.get("object_id") if type(item) is dict else None
            if type(object_id) is not str or not _valid_unicode(object_id):
                object_id = None
            exc.details["index"] = i
            exc.details.setdefault("object_id", object_id)
            raise


def _protect(items):
    for i, item in enumerate(items):
        path = f"protect[{i}]"
        _object(item, path)
        _fields(item, (), ("object_id", "page_id", "include_dependencies"), path + ".")
        if ("object_id" in item) == ("page_id" in item):
            _invalid("invalid_protection_target", path, expected="one object_id or page_id")


def _requirements(item):
    _object(item, "requirements")
    _fields(item, (), ("editable_as", "allow_loss"), "requirements.")


def _validate(request):
    _object(request, "request")
    for key in ("schema", "action"):
        if key not in request:
            _invalid("missing_field", key)
        _string(request[key], key)
    if request["schema"] != SCHEMA:
        _invalid("unsupported_schema", "schema", expected=SCHEMA, actual=request["schema"])
    action = request["action"]
    if action not in _OPERATIONS:
        raise OpsError("UNSUPPORTED", "unknown_action", stage="registry", field="action",
                       actual=action, supported=list(_OPERATIONS))
    spec = _OPERATIONS[action]
    _fields(request, spec["required"], spec["optional"])
    if action in {"plan", "apply"}:
        primitive = request["operations"][0]["op"]
        if primitive != "text.run" and action == "apply" and "plan_hash" not in request:
            _invalid("missing_field", "plan_hash", index=0)
        requirements = request.get("requirements", {})
        for key, supported in (("editable_as", _EDITABLE_AS[primitive]), ("allow_loss", False)):
            if key in requirements and requirements[key] != supported:
                raise OpsError("UNSUPPORTED", "unsupported_requirement", stage="request",
                               field=f"requirements.{key}", expected=supported, actual=requirements[key])


def failure(exc: OpsError, action=None):
    return {"committed": False, "retryable": False, "stage": "dispatch", **exc.details,
            "schema": SCHEMA, "action": action, "status": exc.status, "reason": exc.reason}


def execute_operation(request) -> dict:
    """Execute a finite JSON request and return a machine-readable receipt."""
    action = request.get("action") if type(request) is dict else None
    if type(action) is not str or not _valid_unicode(action):
        action = None
    try:
        _validate(request)
        # From here on the store and its hashes only see this call's own copy.
        request = deepcopy(request)
        action = request["action"]
        handler = _capabilities if _OPERATIONS[action]["backend"] == "registry" else _backend()
        result = handler(request)
        return {"status": "OK", "retryable": False, "committed": False, **result,
                "schema": SCHEMA, "action": action}
    except OpsError as exc:
        return failure(exc, action)
    except OSError as exc:
        return failure(OpsError("IO_ERROR", "io_error", stage="dispatch", errno=exc.errno), action)
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
        return failure(OpsError("VALIDATION_FAILED", "invalid_project_data", stage="dispatch",
                                error=type(exc).__name__), action)


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            _invalid("duplicate_key", key if _valid_unicode(key) else "request")
        value[key] = item
    return value


def execute_file(path: Path) -> dict:
    """Decode strictly before dispatch. No malformed request can start a write."""
    try:
        request = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_object)
    except OpsError as exc:
        return failure(exc)
    except OSError as exc:
        return failure(OpsError("IO_ERROR", "request_read_failed", stage="request", errno=exc.errno))
    except (ValueError, RecursionError) as exc:
        return failure(OpsError("INVALID_INPUT", "invalid_json", stage="request",
                                line=getattr(exc, "lineno", None), column=getattr(exc, "colno", None)))
    return execute_operation(request)
