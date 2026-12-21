"""Revision-local native bindings and stable IDs for managed PPTX operations.

Each slide has its own view of inherited layers. A group is a single sibling
in its parent. An AlternateContent occupies one slot, with separate physical
bindings inside its branches. No render or placeholder substitution is inferred.
"""
from __future__ import annotations

from collections import defaultdict

import presentation_native as native
from presentation_native import A, MC, P, R
from presentation_ops_common import OpsError, digest

P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
_IDENTITY_PARENT = {
    "sp": "nvSpPr", "grpSp": "nvGrpSpPr", "pic": "nvPicPr",
    "cxnSp": "nvCxnSpPr", "graphicFrame": "nvGraphicFramePr",
}


def root(tree):
    return next(n for n in tree["nodes"] if n["kind"] == "element")


def children(node, ns, local):
    return [n for n in node["children"] if native._is(n, ns, local)]


def rel_attrs(node):
    return {key.split(":")[-1]: node["attrs"][key]
            for key, uri in node.get("attr_ns", {}).items() if uri == R}


def unsigned(value):
    """Require canonical unsigned IDs, so aliases such as 02 cannot bypass uniqueness."""
    return (isinstance(value, str) and 0 < len(value) <= 10 and value.isascii()
            and value.isdecimal() and (value == "0" or value[0] != "0") and int(value) < 2**32)


def _boolean(node, key, default=True):
    value = node["attrs"].get(key)
    if value is None:
        return default
    if value not in {"true", "1", "false", "0"}:
        raise OpsError("VALIDATION_FAILED", "invalid_boolean", stage="objects", field=key, actual=value)
    return value in {"true", "1"}


def _locate(tree, record, by_path):
    """Resolve a physical parent, never a native ID shared by two branches."""
    path = record["binding"]
    parent = None
    nodes = [native._node(tree, path[:length]) for length in range(1, len(path))]
    if (len(nodes) < 3 or not native._is(nodes[1], P, "cSld")
            or not native._is(nodes[2], P, "spTree")):
        raise OpsError("VALIDATION_FAILED", "invalid_shape_location", stage="objects", binding=path)
    identity = record["identity_binding"]
    wrapper = _IDENTITY_PARENT.get(record["type"])
    if (len(identity) != len(path) + 2
            or wrapper and not native._is(native._node(tree, identity[:-1]), P, wrapper)):
        raise OpsError("VALIDATION_FAILED", "invalid_shape_identity", stage="objects", binding=identity)
    for length, node in enumerate(nodes[3:], 4):
        if native._is(node, P, "grpSp"):
            parent = by_path[tuple(path[:length])]
        elif not (node["ns"] == MC and native._local(node) in {"AlternateContent", "Choice", "Fallback"}):
            raise OpsError("VALIDATION_FAILED", "invalid_shape_container", stage="objects", binding=path)
    parent_depth = len(parent["binding"]) if parent else 3
    return parent, tuple(path[:parent_depth + 1])


def _locks(owned, owner):
    result = []
    for _, node in owned:
        if node.get("ns") == A and native._local(node).endswith("Locks"):
            for key in node["attrs"]:
                if key.startswith("no") and _boolean(node, key):
                    result.append({"source": owner, "attribute": key})
    return result


def _root_flags(tree, canvas):
    """The slide tree itself is a group, but is not a selectable sibling."""
    groups = children(canvas, P, "nvGrpSpPr")
    if not groups:
        return [], []
    identities = children(groups[0], P, "cNvPr")
    if len(groups) != 1 or len(identities) != 1:
        raise OpsError("VALIDATION_FAILED", "invalid_shape_identity", stage="objects", part=tree["part"])
    hidden = [tree["part"]] if _boolean(identities[0], "hidden", False) else []
    return hidden, _locks(native._owned(groups[0], []), tree["part"])


def _reason(tree, record, binding):
    """An a:t found anywhere else (field, table, diagram, extension) is read-only."""
    shape = record["binding"]
    path = binding[len(shape):]
    expected = ((P, "txBody"), (A, "p"), (A, "r"), (A, "t"))
    if len(path) != len(expected):
        return "not_plain_text"
    node = native._node(tree, shape)
    for index, (ns, local) in zip(path, expected):
        if local in {"txBody", "t"} and len(children(node, ns, local)) != 1:
            return "ambiguous_text_binding"
        node = node["children"][index]
        if not native._is(node, ns, local):
            return "not_plain_text"
    if any(n["kind"] != "text" for n in node["children"]):
        return "complex_text_content"
    return None


def _runs(tree, record, object_id, reason):
    runs = []
    for run in record["text_runs"]:
        binding = run["binding"]
        blocked = reason or _reason(tree, record, binding)
        # Bind the style/link and exact node, excluding only the editable text.
        container = native._node(tree, binding[:-1])
        style = digest([n for n in container["children"] if not native._is(n, A, "t")])
        runs.append({"run_id": "run-" + digest([object_id, binding, style]),
                     "text": run["text"], "binding": binding, "style_hash": style,
                     "editable": not blocked, "edit_reason": blocked})
    return runs


def _resolves(tree, reference, targets):
    """A reference outside AlternateContent must resolve on *every* alternative."""
    context = {tuple(b["container_binding"]): b["branch_binding"] for b in native._branches(tree, reference)}
    paths = []
    for target in targets:
        branches = native._branches(tree, target)
        if all(context.get(tuple(b["container_binding"]), b["branch_binding"]) == b["branch_binding"]
               for b in branches):
            paths.append([b for b in branches if tuple(b["container_binding"]) not in context])

    def covered(options):
        if not options:
            return False
        if any(not option for option in options):
            return True
        # Repeated native IDs have already been checked for mutual exclusivity.
        container = options[0][0]["container_binding"]
        arms = native._node(tree, container)["children"]
        if not any(native._is(n, MC, "Fallback") for n in arms):
            return False
        remaining = defaultdict(list)
        for option in options:
            if option[0]["container_binding"] != container:
                return False
            remaining[option[0]["branch_binding"][-1]].append(option[1:])
        return all(covered(remaining[i]) for i, arm in enumerate(arms) if arm["kind"] == "element")

    return covered(paths)


def _targets(tree, records):
    """Validate shape and timing references in this part and compatible branch."""
    shapes, times = defaultdict(list), defaultdict(list)
    for record in records:
        shapes[record["id"]].append(record["binding"])
    targets, time_refs, text_ranges = [], [], set()
    for path, node in native._walk(tree):
        if node.get("ns") != P:
            continue
        name, attrs = native._local(node), node["attrs"]
        if name == "cTn":
            key = attrs.get("id")
            if not unsigned(key) or any(
                    not native._exclusive(tree, path, prior) for prior in times[key]):
                raise OpsError("VALIDATION_FAILED", "invalid_timing_id", stage="objects",
                               part=tree["part"], native_id=key)
            times[key].append(path)
        if name == "tn":
            time_refs.append((path, attrs.get("val")))
        if name in {"spTgt", "subSp", "bldP", "bldDgm", "bldOleChart", "bldGraphic"}:
            key = attrs.get("spid")
            candidates = shapes.get(key, [])
            if name == "spTgt" and len(path) >= 4 and native._is(native._node(tree, path[:-2]), P, "cMediaNode"):
                parent = native._node(tree, path[:-3])
                if native._is(parent, P, "audio") or native._is(parent, P, "video"):
                    kind = native._local(parent)
                    candidates = [target for target in candidates if _media_target(tree, target, kind)]
            if not _resolves(tree, path, candidates):
                raise OpsError("VALIDATION_FAILED", "invalid_animation_target", stage="objects",
                               part=tree["part"], native_id=key, binding=path)
            targets.append(key)
            if children(node, P, "txEl") or name == "bldP":
                text_ranges.add(key)
    for path, key in time_refs:
        if not _resolves(tree, path, times.get(key, [])):
            raise OpsError("VALIDATION_FAILED", "invalid_timing_reference", stage="objects",
                           part=tree["part"], native_id=key, binding=path)
    return targets, text_ranges


def _media_target(tree, path, kind):
    for _, node in native._owned(native._node(tree, path), path):
        if (native._is(node, A, kind + "File") or (kind == "audio" and native._is(node, A, "wavAudioFile"))
                or native._is(node, P14, "media")):
            return True
    return False


def _site_count(tree, record):
    """Only known presets and explicit custom geometry give a provable site bound."""
    props = record["properties"]
    presets = props.get("prstGeom", [])
    custom = props.get("custGeom", [])
    if len(presets) == 1 and not custom and native._node(tree, presets[0])["attrs"].get("prst") == "rect":
        return 4
    if len(custom) == 1 and not presets:
        sites = children(native._node(tree, custom[0]), A, "cxnLst")
        # Legacy custom shapes may contain an empty list and use host-derived sites.
        if len(sites) == 1:
            return len(children(sites[0], A, "cxn")) or None
    return None


def _layer(page, tree, records, scope, suppressed_by, project_locks, range_ids):
    by_path, by_native, sites = {}, defaultdict(list), {}
    slots, branch_slots = defaultdict(dict), defaultdict(dict)
    for record in records:
        path, key = record["binding"], record["id"]
        parent, slot = _locate(tree, record, by_path)
        parent_id = parent["object_id"] if parent else None
        ancestors = parent["ancestor_ids"] + [parent_id] if parent else []
        branches = [dict(b) for b in record["conditional_branches"]]
        # This identity never depends on text, name, or a traversal-wide layer rank.
        obj_id = "obj-" + digest([page["page_id"], tree["part"], parent_id, key, record["type"], branches])
        siblings = slots[parent_id]
        sibling = siblings.setdefault(slot, len(siblings))
        # The parent slot is shared by alternatives. A branch may itself have
        # multiple direct shapes, so retain their order within that slot too.
        for branch in branches:
            arm = tuple(branch["branch_binding"])
            positions = branch_slots[arm]
            branch["sibling_index"] = positions.setdefault(path[len(arm)], len(positions))
        owned = list(native._owned(native._node(tree, path), path))
        flags = [n["attrs"] for _, n in owned if native._is(n, P, "ph")]
        locks = (parent["locks"] if parent else project_locks) + _locks(owned, obj_id)
        locked = any(lock["attribute"] in {"noTextEdit", "noSelect", "modifyVerifier", "signature"}
                     for lock in locks)
        hidden_by = list(parent["hidden_by"] if parent else suppressed_by)
        if record["hidden"]:
            hidden_by.append(obj_id)
        inherited = scope != "slide"
        reason = next((code for condition, code in (
            (inherited, "inherited_layer"), (locked, "native_lock"), (branches, "conditional_branch"),
            (record["type"] != "sp", "not_text_shape"), (flags, "unresolved_placeholder"),
            (key in range_ids, "animated_text_range"),
        ) if condition), None)
        runs = _runs(tree, record, obj_id, reason)
        editable = any(run["editable"] for run in runs)
        obj = {
            "page_id": page["page_id"], "page": page["page"], "object_id": obj_id,
            "part": tree["part"], "scope": scope, "inherited": inherited,
            "native_id": key, "name": record["name"], "type": record["type"],
            "parent_id": parent_id, "ancestor_ids": ancestors, "sibling_index": sibling,
            "conditional_branches": branches, "binding": path, "placeholder": flags[0] if flags else None,
            "hidden": record["hidden"], "hidden_by": hidden_by, "effective_hidden": bool(hidden_by),
            "visibility": "not_measured", "locked": locked, "locks": locks, "runs": runs,
            "connections": [dict(link) for link in record["connections"]],
            "relationship_ids": sorted({rid for _, node in owned for rid in rel_attrs(node).values() if rid}),
            "editable": editable, "edit_reason": None if editable else reason or "no_plain_text",
        }
        by_path[tuple(path)] = obj
        by_native[key].append(obj)
        sites[obj_id] = _site_count(tree, record)
    for obj in by_path.values():
        for link in obj["connections"]:
            targets = [other["object_id"] for other in by_native[link["id"]]
                       if not native._exclusive(tree, link["binding"], other["binding"])]
            bound = _resolves(tree, link["binding"], [other["binding"] for other in by_native[link["id"]]])
            if not bound or not unsigned(link.get("idx")):
                raise OpsError("VALIDATION_FAILED", "invalid_connection", stage="objects",
                               part=tree["part"], binding=link["binding"])
            for target in targets:
                count = sites[target]
                if count is not None and int(link["idx"]) >= count:
                    raise OpsError("VALIDATION_FAILED", "invalid_connection_site", stage="objects",
                                   part=tree["part"], binding=link["binding"], native_id=link["id"],
                                   actual=link["idx"], site_count=count)
            link["object_ids"] = targets
            link["site_check"] = "pass" if all(sites[t] is not None for t in targets) else "unknown"
    return list(by_path.values())


def project_objects(trees, relationships, presentation, slides, project_id, signed):
    """Use slide-list order, then only that slide's actual layout and master."""
    main = root(trees[presentation])
    lists = children(main, P, "sldIdLst")
    ids = children(lists[0], P, "sldId") if len(lists) == 1 else []
    if not native._is(main, P, "presentation") or len(ids) != len(slides):
        raise OpsError("VALIDATION_FAILED", "invalid_slide_list", stage="objects")
    locks = []
    if any(native._is(node, P, "modifyVerifier") for _, node in native._walk(trees[presentation])):
        locks.append({"source": presentation, "attribute": "modifyVerifier"})
    if signed:
        locks.append({"source": presentation, "attribute": "signature"})
    objects, pages, layers = [], [], {}
    for page, (part, identity) in enumerate(zip(slides, ids), 1):
        native_id = identity["attrs"]["id"]
        chain = native._inheritance(part, relationships)
        slide = root(trees[part])
        show_shapes = _boolean(slide, "showMasterSp")
        item = {"page_id": "page-" + digest([project_id, native_id]), "page": page, "part": part,
                "native_id": native_id, "relationship_id": rel_attrs(identity)["id"],
                "hidden": not _boolean(slide, "show"), "inheritance": chain,
                "show_master_shapes": show_shapes}
        pages.append(item)
        suppressed = []
        for source in [{"kind": "slide", "part": part}] + chain["chain"]:
            scope, name = source["kind"], source["part"]
            tree = trees.get(name)
            if scope == "theme":
                if not tree or not native._is(root(tree), A, "theme"):
                    raise OpsError("VALIDATION_FAILED", "invalid_theme", stage="objects", part=name)
                continue
            tag = {"slide": "sld", "slideLayout": "sldLayout", "slideMaster": "sldMaster"}[scope]
            if not tree or not native._is(root(tree), P, tag):
                raise OpsError("VALIDATION_FAILED", "invalid_layer", stage="objects", part=name)
            if name not in layers:
                canvases = children(root(tree), P, "cSld")
                shape_trees = children(canvases[0], P, "spTree") if len(canvases) == 1 else []
                if len(canvases) != 1 or len(shape_trees) > 1 or (scope == "slide" and not shape_trees):
                    raise OpsError("VALIDATION_FAILED", "invalid_shape_tree", stage="objects", part=name)
                records = native._slide_objects(tree)
                hidden, root_locks = _root_flags(tree, shape_trees[0]) if shape_trees else ([], [])
                layers[name] = records, *_targets(tree, records), hidden, locks + root_locks
            records, targets, ranges, hidden, layer_locks = layers[name]
            if scope == "slide":
                item["animation_targets"] = targets
            objects.extend(_layer(item, tree, records, scope, suppressed + hidden, layer_locks, ranges))
            if not _boolean(root(tree), "showMasterSp"):
                suppressed.append(name)
    return pages, objects
